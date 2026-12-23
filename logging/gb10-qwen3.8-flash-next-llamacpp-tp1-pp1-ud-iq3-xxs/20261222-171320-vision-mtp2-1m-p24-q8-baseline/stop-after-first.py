"""Stop only the outer multi-round driver, letting both first-round clients finish."""
import pathlib, os, time, signal, subprocess, sys, json, datetime
P=pathlib.Path
def event(*a):
    print(datetime.datetime.now().astimezone().isoformat(timespec='seconds'),*a,flush=True)
def verify():
    return (driver/'cwd').resolve()==P.cwd() and (driver/'cmdline').read_bytes().split(b'\0')[1:2]==[b'matrix.py']
driver=P('/proc')/sys.argv[1]
pid=int(driver.name)
assert verify()
event('Requested one round only. Waiting for round1-128k. Outer driver',pid)
while not P('round1-128k/manifest.json').is_file():
    assert verify()
    time.sleep(2)
assert verify()
os.kill(pid,signal.SIGSTOP)
event('Paused multi-round driver only. Waiting for existing last group.')
time.sleep(1)
children=(driver/'task'/str(pid)/'children').read_text().split()
assert len(children)==1
child=P('/proc')/children[0]
assert b'round1-128k' in (child/'cmdline').read_bytes().split(b'\0')
while child.exists() and (child/'stat').read_text().split()[2]!='Z':
    time.sleep(2)
event('Last group finished',children, 'wait status', (child/'stat').read_text().split()[-1] if child.exists() else None)
assert verify()
os.kill(pid,signal.SIGTERM)
os.kill(pid,signal.SIGCONT)
event('Stopped the multi-round driver after round 1. Original trap records termination.')
target=P('one-round')
target.mkdir()
combined=None
for name in ['round1-32k','round1-128k']:
    folder=P(name)
    part=json.loads((folder/'manifest.json').read_text())
    if not combined:
        combined={**part,'jobs':[],'contexts':{'baseline':{}},'settings':{**part['settings'],'contexts':'0,4k,32k,128k','concurrency':'see individual jobs','local_dir':str(target.resolve())}}
    combined['contexts']['baseline'].update(part['contexts']['baseline'])
    for job in part['jobs']:
        src=folder/job['file']
        if src.exists(): (target/src.name).hardlink_to(src)
        combined['jobs'].append({**job,'source_folder':name})
(target/'manifest.json').write_text(json.dumps(combined,indent=2)+'\n')
rc=subprocess.run(['../../bench-env/bin/python3','../../bench-256k-p24/benchmark/summarize.py',str(target)]).returncode
event('Single round summary exit',rc)
(target/'exit-code').write_text(str(rc)+'\n')
