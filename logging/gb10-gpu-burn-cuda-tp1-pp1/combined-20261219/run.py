import os, signal, subprocess as sp, time, json, datetime, re, statistics, urllib.request
from pathlib import Path
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def call(*args): return sp.check_output(args,text=True,timeout=3).strip()
def log(file,txt):
    with open(file,'a') as f: print(txt,file=f)
def snap(stage):
    log('gpu-memory.log','### '+now()+' '+stage+'\n'+call('nvidia-smi','--query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw','--format=csv')+'\n'+call('nvidia-smi'))
def stop(*args): raise RuntimeError('interrupted')
signal.signal(signal.SIGTERM,stop)
signal.signal(signal.SIGHUP,stop)
meta=dict(start=now(),source='wilicc/gpu-burn 0d19c94dcb2e9b6858b7586a4c327674cd67113b',deployment='native CUDA 13.0 make COMPUTE=121; no container, port, weights, model, TP/PP, KV or inference server parameters',maintenance='No changes to ComfyUI, LWS, clocks or fan settings. No restore required.',runs=[],status='aborted')
p=None
def sample(stage,t):
    start=now()
    g,m,sm,w,u=map(float,call('nvidia-smi','--query-gpu=temperature.gpu,temperature.gpu.tlimit,clocks.sm,power.draw,utilization.gpu','--format=csv,noheader,nounits').split(','))
    z=[int(Path('/sys/class/thermal/thermal_zone%d/temp'%i).read_text())/1000 for i in range(7)]
    raw=call('nvidia-smi','-q','-d','PERFORMANCE')
    log('events.log',start+'\n'+raw)
    active=re.findall(r'^\s*(.*?)\s*:\s*Active\s*$',raw,re.M)
    counts={k:int(v) for k,v in re.findall(r'^\s*(.*?)\s*:\s*(\d+) us',raw,re.M)}
    row=dict(time=start,stage=stage,s=round(time.monotonic()-t,2),gpu=g,margin=m,sm=sm,w=w,util=u,z=z,active=active,us=counts)
    row.update(cpu_ticks=Path("/proc/stat").read_text().splitlines()[0],gflops=rate,ops=ops)
    log('data.jsonl',json.dumps(row))
    if len(counts)<5 or min(z)<=0 or (stage!="cooldown" and ( max(z)>=98 or g>=94 or m<=0 or any('Thermal' in a or 'Brake' in a for a in active) or any(('Thermal' in k or 'Braking' in k) and v>base.get(k,v) for k,v in counts.items()))): raise RuntimeError('monitor safety stop '+str(row))
    return row
def queue():
    if any(json.load(urllib.request.urlopen('http://127.0.0.1:8188/queue',timeout=2)).values()): raise RuntimeError('queue busy')
import threading
base={}
rate=ops=0
bad=False
gpu=cpu=None
env=dict(os.environ,LD_LIBRARY_PATH=str(Path('tools/usr/lib/aarch64-linux-gnu').resolve())+':'+str(Path('tools/lib/aarch64-linux-gnu').resolve()))
stress='tools/usr/bin/stress-ng'
def save():
    record=json.dumps(meta,indent=2)
    for name,data in [('deployment.json',record),('deployment.md','# GB10 · GPU Burn + stress-ng\n\n原生单卡，无容器和推理参数。时间为 UTC。显存见 gpu-memory.log，GB10 统一内存部分字段为 N/A。\n\n```json\n'+record+'\n```\n')]:
        Path(name+'.tmp').write_text(data)
        os.replace(name+'.tmp',name)
def read_gpu(proc):
    global rate,ops,bad
    with open('gpu.log','w',buffering=1) as f:
        for line in proc.stdout:
            m=re.search(r"proc'd: (\d+) \((\d+) Gflop/s\).*?errors:\s*(\d+)",line)
            if m:
                ops,rate,errors=map(int,m.groups())
                if errors: bad=True
            if 'FAULTY' in line or 'DIED!' in line: bad=True
            if line.strip(): print(now(),line.strip(),file=f)
def cleanup():
    global cpu,gpu
    for proc in [cpu,gpu]:
        if proc is None: continue
        if proc.poll() is None:
            try: os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        log('maintenance.log',f'{now()} pid={proc.pid} rc={proc.wait()}')
    gpu=cpu=None
def phase(name,duration,n=0):
    global cpu,gpu,reader
    if name!='cooldown': queue()
    item=dict(stage=name,start=now(),seconds=duration,workers=n)
    meta['runs'].append(item)
    if name=='gpu':
        item['cmd']=['stdbuf','-oL','../gpu_burn','-m','4096','-i','0','-stts','3','6300']
        gpu=sp.Popen(item['cmd'],start_new_session=True,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,errors='replace')
        reader=threading.Thread(target=read_gpu,args=(gpu,),daemon=True)
        reader.start()
    if n:
        item['cmd']=[stress,'--cpu',str(n),'--cpu-method','matrixprod','--metrics-brief','--timeout',str(duration)+'s']
        with open(name+'.log','w') as out:
            cpu=sp.Popen(item['cmd'],start_new_session=True,env=env,stdout=out,stderr=sp.STDOUT)
    log('maintenance.log',json.dumps(item))
    save()
    t=time.monotonic()
    last=0
    progress=t
    i=0
    while time.monotonic()-t<duration:
        row=sample(name,t)
        if name!='cooldown':
            if i%10==0: queue()
            if gpu:
                if name=='recovery' and row['s']>=duration-10 and gpu.poll()==0: break
                if bad or gpu.poll() is not None: raise RuntimeError('GPU Burn error or early exit')
                if ops!=last: last=ops;progress=time.monotonic()
                if time.monotonic()-progress>25: raise RuntimeError('GPU Burn stalled')
            if cpu and cpu.poll()!=None and row['s']<duration-2: raise RuntimeError('stress-ng early exit')
            if name=='idle' and row['util']>10: raise RuntimeError('GPU busy')
            if name=='gpu' and i==12: snap('during_test')
            if n and i==10: snap(name)
        i+=1
        time.sleep(max(0,t+i-time.monotonic()))
    if cpu:
        item['rc']=cpu.wait(timeout=5)
        if item['rc']: raise RuntimeError('stress-ng error')
        cpu=None
    if name=='recovery':
        item['gpu_rc']=gpu.wait(timeout=15)
        reader.join(timeout=3)
        if bad or item['gpu_rc'] or 'GPU 0: OK' not in Path('gpu.log').read_text()[-1500:]: raise RuntimeError('GPU Burn final check failed')
        gpu=None
    item.update(end=now(),samples=i)
    log('maintenance.log',json.dumps(item))
    save()
try:
    log('maintenance.log',json.dumps(meta))
    snap('before_test')
    meta.update(host=call('hostname'),ip=call('hostname','-I'),gpu=call('nvidia-smi','--query-gpu=name,driver_version','--format=csv'),nvlink='single GPU, no peer',ready=call('../gpu_burn','-l'),binary=call('sha256sum','../gpu_burn','compare.fatbin',stress),cpu=sp.check_output([stress,'--version'],text=True,env=env),cores=call('nproc'),status='running',ambient='unknown',fan='unknown')
    log('server.log',json.dumps(meta))
    snap('after_ready')
    first=sample('check',time.monotonic());base=first['us']
    if first['util']>5 or first['gpu']>60 or meta['host']!='spark-b4fd': raise RuntimeError('preflight failed')
    phase('idle',600)
    phase('gpu',1800)
    for n in [5,10,15,20]: phase('combined'+str(n),900,n)
    phase('recovery',900)
    meta['result']='passed'
except BaseException as e:
    meta['error']=str(e)
    log('maintenance.log',now()+' '+str(e))
    raise
finally:
    cleanup()
    rate=0
    try:
        snap('after_cleanup')
        if any(r['stage']=='gpu' for r in meta['runs']) and meta.get('error')!='interrupted':
            phase('cooldown',1800)
        meta['status']='done' if meta.get('result')=='passed' else 'aborted'
    finally:
        if meta['status']=='running':meta['status']='aborted'
        meta['end']=now()
        log('maintenance.log',json.dumps(meta))
        save()
        data=list(map(json.loads,Path('data.jsonl').read_text().splitlines()))
        summary=[]
        for stage in dict.fromkeys(r['stage'] for r in data):
            rows=[r for r in data if r['stage']==stage]
            a=rows[10:] or rows
            vals=[r['gflops'] for r in a if r['gflops']>0]
            before,after=([int(v) for v in b['cpu_ticks'].split()[1:9]] for b in (a[0],a[-1]))
            total=sum(after)-sum(before)
            summary.append(dict(stage=stage,samples=len(rows),gpu_peak=max(r['gpu'] for r in rows),acpi_peak=max(max(r['z']) for r in rows),margin_min=min(r['margin'] for r in rows),cpu_pct=round(100*(1-(after[3]-before[3]+after[4]-before[4])/total),2) if total else None,median_gflops=statistics.median(vals) if vals else None,means={k:round(statistics.mean(r[k] for r in a),2) for k in ('w','gpu','sm','util')},active={k:sum(k in r['active'] for r in rows) for k in set(x for r in rows for x in r['active'])},counter_delta_us={k:v-rows[0]['us'][k] for k,v in rows[-1]['us'].items()}))
        Path('summary.json').write_text(json.dumps(summary,indent=2))
