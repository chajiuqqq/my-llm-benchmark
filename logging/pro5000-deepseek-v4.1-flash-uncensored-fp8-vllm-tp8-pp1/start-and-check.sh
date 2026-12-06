#!/usr/bin/env bash
set -euo pipefail
cd /home/devv/ds41-uncensored-tp8
IMAGE=ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522
mkdir -p results
docker image inspect "$IMAGE" > results/image-inspect.json
docker run --rm --gpus all -v "$PWD/inspect-image.py:/inspect-image.py:ro" "$IMAGE" python /inspect-image.py 2>&1 | tee results/image-check.log
docker compose up -d
python3 -u - <<'PY'
import time,urllib.request,subprocess,json
from pathlib import Path
start=time.monotonic()
while time.monotonic()-start < 5400:
    state=json.loads(subprocess.check_output(['docker','inspect','ds41-uncensored-tp8']))[0]['State']
    if state['Status'] not in ['running','restarting']:
        raise SystemExit('Container stopped: '+str(state))
    try:
        with urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=5) as r:
            if r.status==200:
                print('READY elapsed_s',time.monotonic()-start,flush=True); break
    except Exception: pass
    time.sleep(30)
else: raise SystemExit('Readiness timeout after 90 minutes')
Path('results/startup.log').write_bytes(subprocess.check_output(['docker','logs','ds41-uncensored-tp8'],stderr=subprocess.STDOUT))
with urllib.request.urlopen('http://127.0.0.1:8000/v1/models',timeout=10) as r:
    Path('results/models.json').write_bytes(r.read())
PY
python3 -u smoke.py --output results/smoke.json 2>&1 | tee results/smoke.log
