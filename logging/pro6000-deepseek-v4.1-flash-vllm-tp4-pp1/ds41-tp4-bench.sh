#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
image=sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522
server=ds41-tp4-bench-1205
client=ds41-tp4-client-1205
# 只停用占用 GPU 2-5 的 cg-local 部署；cg-tenant/d-20 固定在 GPU0，不动。
targets=(cg-local/d-705400127 cg-local/d-769001443)
disabled=()
versions=(d-705400127-v1 d-769001443-v1 d-705400127-v2 d-769001443-v2)
devices=2,3,4,5
kc() { kubectl --request-timeout=15s "$@"; }
restore() {
  original_exit=$?
  trap - EXIT INT TERM
  set +e
  docker logs "$server" >server.log 2>&1
  for container in "$client" "$server"; do
    if [[ $(docker inspect -f '{{index .Config.Labels "ds41.run"}}' "$container" 2>/dev/null) == "$run_dir" ]]; then
      docker rm -f "$container" >/dev/null 2>&1 || true
    fi
  done
  failed=0
  for version in "${disabled[@]}"; do
    for try in 1 2 3; do
      kc -n cg-local patch singlenodedeployment "$version" --type=merge -p '{"spec":{"enabled":true}}' && break
      sleep 3
    done
  done
  for target in "${targets[@]}"; do
    ns=${target%/*}
    name=${target#*/}
    for ((attempt=0; attempt<90; attempt++)); do
      if kc -n "$ns" get deploy "$name" >/dev/null 2>&1; then break; fi
      sleep 2
    done
    kubectl -n "$ns" rollout status deploy/"$name" --timeout=15m || failed=1
    kc -n "$ns" get deploy "$name" -o custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas
  done
  nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv
  echo "Finished $(date -Is) work_exit=$original_exit restore_exit=$failed"
  echo "$original_exit $failed" > finished
}
for target in "${targets[@]}"; do
  state=$(kc -n "${target%/*}" get deploy "${target#*/}" -o jsonpath='{.spec.replicas}/{.status.readyReplicas}')
  [[ $state == 1/1 ]]
  kc -n "${target%/*}" get deploy "${target#*/}" -o json >"${target#*/}-before.json"
done
for version in "${versions[@]}"; do
  kc -n cg-local get singlenodedeployment "$version" -o json >"$version-before.json"
  [[ $(kc -n cg-local get singlenodedeployment "$version" -o jsonpath='{.spec.enabled}') == true ]]
done
for container in "$server" "$client"; do
  if docker inspect "$container" >/dev/null 2>&1; then exit 2; fi
done
docker run --rm --network none --entrypoint python "$image" -c 'import httpx,rich'
test -f benchmark/run.py
test -f benchmark/summarize.py
test -s benchmark/llm_decode_bench.py
trap restore EXIT
trap 'exit 130' INT TERM
for version in "${versions[@]}"; do
  disabled+=("$version")
  kc -n cg-local patch singlenodedeployment "$version" --type=json -p '[{"op":"test","path":"/spec/enabled","value":true},{"op":"replace","path":"/spec/enabled","value":false}]'
done
for ((attempt=0; attempt<120; attempt++)); do
  gpu_memory=$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits)
  free=1
  for d in ${devices//,/ }; do
    used=$(awk -F', ' -v i="$d" '$1==i {print $2}' <<< "$gpu_memory")
    if [[ -n $used && $used -gt 0 ]]; then free=0; fi
  done
  if [[ $free -eq 1 ]]; then break; fi
  sleep 2
done
if [[ $free -ne 1 ]]; then echo "GPU release failed: $gpu_memory"; exit 3; fi
echo "GPU $devices released"
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
docker run -d --name "$server" --label "ds41.run=$run_dir" --init --ipc=host --gpus "\"device=$devices\"" \
  -p 127.0.0.1:48164:8000 --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  -v /data2/DeepSeek-V4.1-Flash:/models/DeepSeek-V4.1-Flash:ro -v "$run_dir/cache:/cache" \
  -e PROFILE=ds41-flash -e HARDWARE_PROFILE=rtx-pro-6000-pcie -e TP=4 -e PORT=8000 \
  -e MODEL=/models/DeepSeek-V4.1-Flash -e SERVED_MODEL_NAME=DeepSeek-V4.1-Flash \
  -e MAX_MODEL_LEN=131072 -e MAX_NUM_SEQS=128 -e MAX_NUM_BATCHED_TOKENS=4096 \
  -e GPU_MEMORY_UTILIZATION=0.95 -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1 \
  -e B12X_AUTOTUNE=0 -e VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0 \
  -e VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0 "$image" \
  --engram-table-memory ram --mode dspark --draft-tokens 7 \
  --adaptive-verification=true --adaptive-verification-cost-scale 0.5
for ((attempt=0; attempt<300; attempt++)); do
  if curl -fsS --max-time 3 http://127.0.0.1:48164/v1/models >models.json 2>/dev/null; then break; fi
  [[ $(docker inspect -f '{{.State.Running}}' "$server") == true ]] || exit 4
  sleep 5
done
python3 -c 'import json; assert any(m["id"]=="DeepSeek-V4.1-Flash" for m in json.load(open("models.json"))["data"])'
curl -fsS --max-time 180 -H 'Content-Type: application/json' -d '{"model":"DeepSeek-V4.1-Flash","prompt":"The capital of France is","max_tokens":12,"temperature":0}' http://127.0.0.1:48164/v1/completions >smoke.json
python3 -c 'import json; assert json.load(open("smoke.json"))["choices"][0]["text"].strip()'
docker logs "$server" >server.log 2>&1
budget=$(python3 -c 'import re; s=open("server.log").read(); m=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",s,re.I); print(int(m[-1].replace(",","")))' )
echo "Benchmark ready. Logical KV token budget $budget"
timeout 150m docker run --name "$client" --label "ds41.run=$run_dir" --network host --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -v "$run_dir:/run-bench" -w /run-bench --entrypoint python "$image" \
  benchmark/run.py /run-bench/peak --suite legacy --rounds 3 --kv-budget "$budget" \
  --model-context-limit 131072 --contexts 0 \
  --concurrency 1,2,4,8,16,32,48,64,96,128 \
  --cell-warmup-timeout 600 --prefill-contexts 8k \
  --host http://127.0.0.1:48164 --model DeepSeek-V4.1-Flash
timeout 240m docker run --name "$client-full" --label "ds41.run=$run_dir" --network host --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -v "$run_dir:/run-bench" -w /run-bench --entrypoint python "$image" \
  benchmark/run.py /run-bench/full --suite full --rounds 5 --kv-budget "$budget" \
  --model-context-limit 131072 \
  --host http://127.0.0.1:48164 --model DeepSeek-V4.1-Flash
