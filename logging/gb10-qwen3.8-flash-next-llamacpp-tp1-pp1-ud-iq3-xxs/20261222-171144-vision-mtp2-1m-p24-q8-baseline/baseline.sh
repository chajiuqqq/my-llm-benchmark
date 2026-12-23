#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export start=$(date -Is) src="$HOME/qwen38-nomtp/20261222-165214-vision-full-mtp2-1048576-p24-q8"
run=$(date +%Y%m%d-%H%M%S)-vision-mtp2-1m-p24-q8-baseline
mkdir "$run"
echo "$run" > running
cp baseline.sh "$run/"
cd "$run"
exec >>maintenance.log 2>&1
export cid=$(cat "$src/cid")
export PATH=$HOME/qwen38-nomtp/bench-env/bin:$PATH PYTHONUNBUFFERED=1
sample(){
 { echo "### $(date -Is) $1"
 nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw --format=csv
 nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
 grep -E '^(MemTotal|MemAvailable):' /proc/meminfo
 } >>gpu-memory.log
}
finish(){
 export rc=$? end=$(date -Is)
 set +e
 if [ -n "${monitor:-}" ]; then kill "$monitor"; wait "$monitor"; fi
 sample end_service_retained
 curl -fsS --max-time 15 localhost:18080/metrics >metrics-end.txt
 curl -fsS --max-time 15 localhost:18080/health >health-end.json
 docker inspect -f '{{json .State.Health}}' "$cid" >docker-health.json
 echo "$end exit=$rc service retained, no eviction or restoration"
 docker logs --timestamps "$cid" >server.log 2>&1
 python3 - <<'PY'
from pathlib import Path as P
import os,json
src=P(os.environ['src'])
d=json.loads((src/'deployment.json').read_text())
d.update({k:os.environ[k] for k in ('cid','start','end','rc')})
d['startup_record']=src.name
d['startup_smoke']=d.pop('response')
d['samples']=P('gpu-memory.log').read_text()
d['maintenance']='Existing running container. No eviction, restart or restoration.'
d['cleanup']='Service retained. Pre-launch and readiness samples in original startup record for this CID.'
d['modes']=['baseline']
d['rounds']=3
d['max_tokens']=512
d['duration_seconds']=30
d['warmup_seconds']=15
d['concurrency']={'0,4k,32k':[1,2,4,8,16,24],'128k':[1,2,4]}
d['models_ok']=P('models.json').exists() and 'qwen38-flash-next-iq3' in P('models.json').read_text()
d['result_manifests']=[str(p) for p in P('.').glob('*/manifest.json')]
d['stream_probe_ok']=P('probe.sse').exists() and '[DONE]' in P('probe.sse').read_text()
P('deployment.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
P('deployment.md').write_text('# Qwen3.8 Flash Next · GB10 · baseline\n\n复用当前容器，启动前及就绪采样见同一 CID 的原始部署记录。本轮测试后保留服务。128K 输入加 512 输出在 C8 超过 1M KV 预算，最高测 C4。\n\n'+'\n'.join(f'- {k} = `{v}`' for k,v in d.items() if k not in ('samples','kv','response','startup_smoke'))+'\n\n原始采样见 gpu-memory.log，启动日志及 KV 分配见 server.log。\n')
PY
 echo "$rc" > exit-code
}
trap finish EXIT
trap 'exit 130' TERM INT
echo "$start $cid $(hostname) $(hostname -I)"
test "$(docker inspect -f '{{.Id}}' qwen38-iq3-mtp2-1048576-p24-q8)" = "$cid"
docker inspect -f '{{.Config.Image}} {{json .Args}} {{.State.Health.Status}} {{json .Mounts}} {{json .HostConfig.PortBindings}}' "$cid"
docker inspect -f '{{json .Args}}' "$cid" >docker-args.json
cmp docker-args.json "$src/docker-args.json"
nvidia-smi --query-gpu=name,driver_version --format=csv
sha256sum ../../bench-256k-p24/benchmark/*.py
sample pre_test
for item in v1/models props slots health metrics; do curl -fsS --max-time 15 localhost:18080/$item >"${item##*/}.json"; done
mv metrics.json metrics-before.txt
grep -q '^llamacpp:requests_processing 0$' metrics-before.txt
sample ready
(while true; do sample "$(cat phase 2>/dev/null || echo probe)"; sleep 5; done) &
monitor=$!
curl -fsS --max-time 45 localhost:18080/v1/chat/completions -H "Content-Type: application/json" -d '{"model":"qwen38-flash-next-iq3","messages":[{"role":"user","content":"Give me an example of weather in February."}],"stream":true,"stream_options":{"include_usage":true,"continuous_usage_stats":true},"max_tokens":12,"return_tokens":true,"timings_per_token":true}' >probe.sse
grep -q '\[DONE\]' probe.sse
echo "$(date -Is) probe completed"
for i in $(seq 1 900); do if test -f ../ready; then break; fi; sleep 1; done
test -f ../ready
cp ../adapter.py ../matrix.py .
sha256sum adapter.py matrix.py
python3 matrix.py
