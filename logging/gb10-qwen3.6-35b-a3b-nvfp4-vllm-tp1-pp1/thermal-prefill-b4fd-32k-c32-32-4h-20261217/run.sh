#!/bin/bash
set -Eeuo pipefail
cd "$(dirname "$0")"
test ! -e maintenance.log || exit 2
exec >>maintenance.log 2>&1
export TZ=Asia/Shanghai
start=$(date -Is)
echo "$start start"
name=prefill-b4fd-32k-32-$(date +%s)
client=$name-client
img=vllm/vllm-openai:latest
api=http://127.0.0.1:48170
model=Qwen3.6-35B-A3B
ready='' kv='' models=false smoke=false result='' cleanup=0 sampler='' begin=''
sample(){
 { echo "### $(date -Is) $1"; nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw --format=csv; free -b; } >>gpu-memory.log
}
phase(){ echo "$1" >phase; echo "$(date -Is) $1"; }
finish(){
 rc=$?
 trap - EXIT INT TERM
 set +e
 end=$(date -Is)
 phase cleanup
 if [[ -n $sampler ]]; then kill "$sampler"; wait "$sampler"; fi
 for c in "$client" "$name"; do
  if [[ $(docker inspect -f '{{index .Config.Labels "qwen36.run"}}' "$c" 2>/dev/null) == "$PWD" ]]; then
   if [[ $c == "$name" ]]; then docker logs -t "$name" >server.log 2>&1; fi
   docker rm -f "$c" || cleanup=1
  fi
 done
 sleep 4
 sample after_cleanup
 nvidia-smi -q -d TEMPERATURE,PERFORMANCE,POWER
 echo "$end end rc=$rc cleanup=$cleanup"
 python3 - "$start" "$end" "$rc" "$name" "$client" "$ready" "$kv" "$models" "$smoke" "$result" "$cleanup" "$begin" <<'PY'
import sys,json,pathlib,subprocess
p=pathlib.Path
x=dict(zip('started_at ended_at exit_code container client ready_seconds kv_tokens models_ok smoke_ok benchmark_exit cleanup_exit client_start'.split(),sys.argv[1:]))
x.update(host='spark-b4fd',ip='10.10.20.56',hardware='1 x NVIDIA GB10',nvlink=False,driver=subprocess.getoutput('nvidia-smi --query-gpu=driver_version --format=csv,noheader'),method='docker run',image='vllm/vllm-openai:latest',port='127.0.0.1:48170 -> 8000',weights='/opt/models/Qwen3.6-35B-A3B-NVFP4:/model:ro',HF_HUB_OFFLINE=1,tp=1,pp=1,max_model_len=262144,max_num_seqs=64,max_num_batched_tokens=8192,gpu_memory_utilization=0.6,kv_dtype='auto',prefix_caching=False,speculative='mtp 3',engram='not configured',restore='no prior service changed, no restore',gpu_memory='gpu-memory.log',benchmark='32768 / 32 fixed, C32, 14400s x1')
for k in ['digest','args']:
 if p(k).is_file():x[k]=p(k).read_text().strip()
p('deployment.json').write_text(json.dumps(x,indent=2)+'\n')
p('deployment.md').write_text('# 单机 GB10 长输入短输出热稳定性测试\n\n'+''.join(f'- {k}  `{v}`\n' for k,v in x.items()))
PY
 echo "$rc $cleanup $?" >finished
 phase finished
}
trap finish EXIT
trap 'exit 130' INT TERM
phase preflight
sample before_test
hostname; nvidia-smi; nvidia-smi -q -d TEMPERATURE,PERFORMANCE,POWER
[[ -z $(nvidia-smi --query-compute-apps=pid --format=csv,noheader) ]]
docker image inspect "$img" --format '{{.Id}} {{json .RepoDigests}}' | tee digest
sha256sum llm_decode_bench.py deploy.sh run.sh
phase deployment
t=$SECONDS
MODEL_SRC=/opt/models/Qwen3.6-35B-A3B-NVFP4 NAME="$name" RUN_LABEL="$PWD" bash deploy.sh
docker inspect "$name" --format '{{json .Config.Cmd}} {{json .Mounts}}' | tee args
while ! curl -fs --max-time 5 "$api/v1/models" >models.json; do
 [[ $(docker inspect -f '{{.State.Running}}' "$name") == true && $((SECONDS-t)) -lt 1500 ]] || exit 3
 sleep 5
done
ready=$((SECONDS-t))
python3 -c 'import json; m=json.load(open("models.json"))["data"][0];assert m["id"]=="Qwen3.6-35B-A3B" and m["max_model_len"]==262144'
models=true
sample after_ready
phase smoke
curl -fsS --max-time 180 -H 'Content-Type: application/json' -d '{"model":"Qwen3.6-35B-A3B","prompt":"The capital of France is","max_tokens":24,"temperature":0}' "$api/v1/completions" >smoke.json
python3 -c 'import json;assert json.load(open("smoke.json"))["choices"][0]["text"].strip()'
smoke=true
docker logs "$name" >startup.log 2>&1
kv=$(python3 -c 'import re;print(int(re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",open("startup.log").read(),re.I)[-1].replace(",","")))')
echo "kv=$kv ready=$ready"
((kv>=1049600))
phase load
echo "input=32768 output=32 ignore_eos=true concurrency=32 duration=14400"
(
 trap - EXIT
 for ((i=0;;i++)); do
  if ((i%60==6)); then sample during_test; fi
  date -Is
  curl -fsS --max-time 4 "$api/metrics" | grep -E '^vllm:(prompt_tokens_total|generation_tokens_total|num_requests_running|num_requests_waiting|kv_cache_usage_perc|request_success_total|num_preemptions_total|request_prompt_tokens_(sum|count)|request_generation_tokens_(sum|count))\{' || true
  sleep 5
 done
) >metrics.log &
sampler=$!
begin=$(date -Is)
echo "$begin client_start"
set +e
timeout 300m docker run --name "$client" --label "qwen36.run=$PWD" --network host --user "$(id -u):$(id -g)" -e HOME=/tmp -e LLM_BENCH_NO_UPDATE_CHECK=1 -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/test" -w /test --entrypoint python3 "$img" -u llm_decode_bench.py --host "$api" --model "$model" --display-mode plain --no-hw-monitor --no-resume --temperature 1 --token-targeting exact --max-tokens 32 --decode-warmup-seconds 15 --kv-budget "$kv" --cell-warmup-timeout-seconds 1800 --stream-read-timeout-seconds 1800 --unique-request-prefix --skip-prefill --concurrency 32 --contexts 32768 --duration 14400 --output /test/result.json >client.log 2>&1
result=$?
exit "$result"
