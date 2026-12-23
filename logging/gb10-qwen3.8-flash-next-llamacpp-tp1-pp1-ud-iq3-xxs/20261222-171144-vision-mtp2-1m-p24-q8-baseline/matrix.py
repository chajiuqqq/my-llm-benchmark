from pathlib import Path as P
import datetime,json,subprocess,sys
bench=P('../../bench-256k-p24/benchmark').resolve()
def stamp(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
results=P('results')
results.mkdir()
failures=[]
combined=None
for i in (1,2,3):
    for ctx,cc in [('0,4k,32k','1,2,4,8,16,24'),('128k','1,2,4')]:
        folder=P('round%d-%s'%(i,ctx.split(',')[-1]))
        cmd=[sys.executable,str(bench/'run.py'),str(folder),'--bench','adapter.py','--host','http://127.0.0.1:18080',
             '--model','qwen38-flash-next-iq3','--mode','baseline','--kv-budget','1048576','--model-context-limit','262144',
             '--rounds','1','--contexts',ctx,'--concurrency',cc,'--max-tokens','512','--duration','30','--warmup','15',
             '--cell-warmup-timeout','3600','--request-timeout','3600','--phase-file','phase']
        print(stamp(),cmd,flush=True)
        rc=subprocess.run(cmd).returncode
        print(stamp(),folder,rc,flush=True)
        if rc: failures.append(str(folder))
        manifest=json.loads((folder/'manifest.json').read_text())
        if not combined:
            combined={**manifest,'jobs':[],'rounds':3,'contexts':{'baseline':{}},'settings':{**manifest['settings'],'rounds':3,'contexts':'0,4k,32k,128k','concurrency':'see individual jobs','local_dir':str(results.resolve())}}
        combined['contexts']['baseline'].update(manifest['contexts']['baseline'])
        for job in manifest['jobs']:
            name=job['file'].replace('.json',f'-{i}.json')
            path=folder/job['file']
            if path.exists(): (results/name).hardlink_to(path)
            combined['jobs'].append({**job,'round':i,'file':name,'source_folder':str(folder)})
        (results/'manifest.json').write_text(json.dumps(combined,indent=2)+'\n')
        status=subprocess.run([sys.executable,str(bench/'summarize.py'),str(results)]).returncode
print(stamp(),failures)
sys.exit(int(bool(failures or status)))
