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
    log('data.jsonl',json.dumps(row))
    if len(counts)<5 or max(z)>=98 or g>=94 or m<0 or any('Thermal' in a or 'Brake' in a for a in active) or any(('Thermal' in k or 'Braking' in k) and v>base.get(k,v) for k,v in counts.items()): raise RuntimeError('monitor safety stop '+str(row))
    return row
def queue():
    if any(json.load(urllib.request.urlopen('http://127.0.0.1:8188/queue',timeout=2)).values()): raise RuntimeError('queue busy')
def phase(name,seconds,flags=None):
    global p
    queue()
    cmd=['../gpu_burn','-m','4096','-i','0','-stts','3']+(flags or [])+[str(seconds)]
    item=dict(stage=name,start=now(),cmd=cmd if flags!=None else None)
    meta['runs'].append(item)
    log('maintenance.log',json.dumps(item))
    t=time.monotonic()
    if flags!=None:
        with open(name+'.log','w') as out:
            p=sp.Popen(cmd,stdout=out,stderr=sp.STDOUT,start_new_session=True)
    rows=[]
    while p.poll()==None if p else time.monotonic()-t<seconds:
        row=sample(name,t); rows.append(row)
        if len(rows)==10 and name=='default': snap('during_test')
        if len(rows)%10==0: queue()
        if row['s']>seconds+10: raise RuntimeError('timeout')
        time.sleep(max(0,t+len(rows)-time.monotonic()))
    if p:
        item['rc']=p.wait(); p=None
        raw=Path(name+'.log').read_text()
        if item['rc'] or 'OK' not in raw or re.search('errors: +[1-9]',raw) or len(rows)<seconds-4: raise RuntimeError(raw[-400:])
    item.update(end=now(),watts=statistics.mean(r['w'] for r in rows[5:seconds]))
    log('maintenance.log',json.dumps(item))
    return item['watts']
base={}
try:
    log('maintenance.log',json.dumps(meta))
    snap('before_test')
    meta.update(host=call('hostname'),ip=call('hostname','-I'),gpu=call('nvidia-smi','--query-gpu=name,driver_version','--format=csv'),nvlink='single GPU, no peer',ready=call('../gpu_burn','-l'),binary=call('sha256sum','../gpu_burn','compare.fatbin'))
    log('server.log',json.dumps(meta))
    snap('after_ready')
    first=sample('check',time.monotonic()); base=first['us']
    if first['util']>5 or first['gpu']>60: raise RuntimeError('busy')
    phase('idle',10)
    a=phase('default',45,[])
    b=phase('tensor',45,['-tc'])
    phase('sustained',600,['-tc'] if b>a else [])
    phase('cooldown',120)
    meta['status']='done'
except BaseException as e:
    meta['error']=str(e)
    raise
finally:
    if p:
        try: os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        p.wait()
    try: snap('after_cleanup')
    finally:
        meta['end']=now()
        log('maintenance.log',json.dumps(meta))
        record=json.dumps(meta,indent=2)
        Path('deployment.json').write_text(record)
        Path('deployment.md').write_text('# GPU Burn · GB10\n\n见 gpu-memory.log、events.log 及 maintenance.log。原生单卡测试，无服务切换。\n\n```json\n'+record+'\n```\n')
