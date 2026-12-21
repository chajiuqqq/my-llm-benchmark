from pathlib import Path
import json,datetime as dt,subprocess,concurrent.futures,gzip
def epoch(s):return int(dt.datetime.fromisoformat(s).timestamp())
runs={}
for f in Path('../../logging').glob('gb10*/*/deployment.json'):
 d=json.loads(f.read_text())
 if f.parent.name not in "full-20261206 peak-20261207 full-20261207 baseline-nomtp-20261214 full-20261214 peak-20261215 smoke-quick-20261215c smoke-baseline-20261215 batched-tokens-32768-20261216".split() or not f.with_suffix('.md').exists() or not list(f.parent.rglob('samples.csv')) or 'failed' in str(f):continue
 w=d['test_window']
 for node in ['spark-189a','spark-b4fd']:
  if node in str(d):runs[f.parent.name,node]=(f.parent,w,epoch(w['script_start']),epoch(w['test_end']))
charts='nvidia_smi.gpu0_temperature nvidia_smi.gpu0_clocks nvidia_smi.gpu0_gpu_utilization gpu_power.gpu0_power gpu_clock_events.gpu0_active gpu_clock_events.gpu0_duration gpu_clock_events.gpu0_temperature_limit'.split()
def fetch(job):
 raw,node,c,a,b=job
 raw.mkdir(exist_ok=True)
 target=raw/f'{node}__{c}__{a}__{b}.json.gz'
 if target.exists():return
 url=f'http://10.10.20.79:19999/host/{node}/api/v1/data?chart={c}&after={a}&before={b}&format=json'
 data=subprocess.check_output(['curl','--max-time','20','--retry','2','-sS',url])
 target.write_bytes(gzip.compress(data))
if __name__=='__main__':
 jobs=[(p/'netdata',n,c,i,min(i+1800,b+300)) for (_,n),(p,w,a,b) in runs.items() for c in charts for i in range(a-300,b+300,1800) if not ('clock_events' in c and b<1797350400 or 'gpu_power' in c and b<1796637600)]
 print(len(jobs))
 with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(fetch,jobs))
