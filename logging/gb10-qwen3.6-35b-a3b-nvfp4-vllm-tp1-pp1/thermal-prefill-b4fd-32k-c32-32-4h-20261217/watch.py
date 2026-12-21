"""Mirror only this run, archive unaggregated Netdata until 30 min after cleanup."""
import time,datetime as dt,subprocess as sp,json,pathlib,os
P=pathlib.Path
os.chdir(P(__file__).resolve().parent)
folder=P.cwd().name
host='spark-b4fd'
dest=P('netdata')
dest.mkdir(exist_ok=True)
epoch=lambda s:int(dt.datetime.fromisoformat(s).timestamp())
charts=['nvidia_smi.gpu0_'+s for s in ['temperature','clocks','gpu_utilization']]+['gpu_power.gpu0_power']+['gpu_clock_events.gpu0_'+s for s in ['active','duration','temperature_limit']]
charts+=[f'sensors.acpitz_{i}-acpi-0_temperature' for i in range(7)]
def mirror():
 sp.run(['rsync','-rt','--timeout=90','-e','ssh -o BatchMode=yes -o ConnectTimeout=10','--exclude=deploy.sh','--exclude=llm_decode_bench.py','--exclude=run.sh','--exclude=PLAN.md',host+':'+folder+'/','./'],check=True,timeout=120)
def fetch(a,b):
 urls=['http://127.0.0.1:19999/host/spark-b4fd/api/v1/data?chart='+c+f'&after={a}&before={b}&format=json' for c in charts]
 cmd=' && '.join("curl -fsS --max-time 15 '"+u+"' && echo ENDDATA" for u in urls)
 raw=sp.check_output(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10',host,cmd],timeout=140,text=True)
 for c,s in zip(charts,raw.split('ENDDATA'),strict=False):
  p=json.loads(s)
  if not p['data']: print('no samples',a,b,c,flush=True)
  (dest/f'spark-b4fd__{c}__{a}__{b}.json').write_text(s)
  if c.endswith('active'):
   print(a,b,'active maxima',dict(zip(p['labels'][1:], [max([n for n in v if n is not None],default=None) for v in list(zip(*p['data']))[1:]])),flush=True)
deadline=time.time()+7*3600
cursor=None
while time.time()<deadline:
 try:
  mirror()
  if cursor is None:cursor=epoch(P('maintenance.log').read_text().split()[0])-900
  finish=int(P('finished').stat().st_mtime)+1800 if P('finished').exists() else None
  latest=int(time.time())-10
  while cursor<min(latest,finish or latest):
   end=min(cursor+1800,latest,finish or latest)
   fetch(cursor,end)
   cursor=end
  if finish and cursor>=finish:
   P('monitor.done').write_text(str(cursor))
   break
 except Exception as exc:print(dt.datetime.now(),str(exc),flush=True)
 time.sleep(120)
else:raise RuntimeError('monitor timeout')
