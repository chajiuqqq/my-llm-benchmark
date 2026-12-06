#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
image=sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e
server=ds41-nvfp4-tp4-feas-1210
client=ds41-nvfp4-tp4-feas-client-1210
weights=/data2/DeepSeek-V4.1-Flash-NVFP4
overlay_src=$run_dir/quant_config.py
shim_dir=$run_dir/shim
devices=2,3,4,5
targets=(cg-local/d-705400127 cg-local/d-769001443)
disabled=()
versions=(d-705400127-v1 d-769001443-v1 d-705400127-v2 d-769001443-v2)
start_time=$(date -Is)
budget=""
work_exit=-1
restore_exit=-1
kc() { kubectl --request-timeout=15s "$@"; }

sample_gpu() {
  {
    echo "### $(date -Is) $1"
    nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
      --format=csv
    echo
  } >> gpu-memory.log
}

write_deployment() {
  end_time=$(date -Is)
  python3 - "$start_time" "$end_time" "$work_exit" "$restore_exit" "$budget" <<'PY'
import json, os, re, subprocess, sys
start_time, end_time, work_exit, restore_exit, budget = sys.argv[1:6]
run_dir = os.getcwd()

def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception as exc:
        return f"<error: {exc}>"

log = open("server.log", encoding="utf-8", errors="replace").read() if os.path.exists("server.log") else ""

def find(pattern, flags=re.I):
    m = re.findall(pattern, log, flags)
    return m[-1] if m else None

weights = find(r"Model loading took ([\d.]+) GiB")
nontorch = find(r"Actual usage is ([\d.]+) GiB for consumed memory")
activation = find(r"([\d.]+) GiB for peak activation")
graph = find(r"([\d.]+) GiB for CUDAGraph memory")
free_mem = find(r"Free memory on device \(([\d.]+/[\d.]+) GiB\)")
desired = find(r"Desired GPU memory utilization is \(([\d.]+, [\d.]+ GiB)\)")
engram = find(r"Engram mapped-host RAM: ([\d.]+) GiB packed tables across TP(\d+)")
engram_rank = find(r"Engram layer \d+ TP rank \d+: allocating ([\d.]+) GiB")
max_conc = find(r"Maximum concurrency for [\d,]+ tokens per request: ([\d.]+)x")
tp = find(r"'tensor_parallel_size': (\d+)")
pp = find(r"'pipeline_parallel_size': (\d+)")
slots = find(r"'max_num_seqs': (\d+)")
ctx_limit = find(r"'max_model_len': (\d+)")
batched = find(r"'max_num_batched_tokens': (\d+)")
kv_dtype = find(r"'kv_cache_dtype': '([a-z0-9]+)'")
allreduce = find(r"Using B12X PCIe all-reduce \(([^)]*)\)")

models_ok = False
if os.path.exists("models.json"):
    try:
        models_ok = any(m.get("id") == "DeepSeek-V4.1-Flash-NVFP4"
                        for m in json.load(open("models.json"))["data"])
    except Exception:
        models_ok = False
smoke_ok = False
if os.path.exists("smoke.json"):
    try:
        smoke_ok = bool(json.load(open("smoke.json"))["choices"][0]["text"].strip())
    except Exception:
        smoke_ok = False

ready_seconds = None
if os.path.exists("ready.txt"):
    try:
        ready_seconds = int(open("ready.txt").read().strip())
    except Exception:
        ready_seconds = None

doc = {
    "record": "pro6000-deepseek-v4.1-flash-nvfp4-vllm-tp4-pp1",
    "round": "feasibility-20261205-karmic20261008",
    "purpose": "NVFP4 权重在 4 卡（同 NUMA）上的可行性验证，不做完整 benchmark",
    "test_start": start_time,
    "test_end": end_time,
    "exit": {"work_exit": int(work_exit or -1), "restore_exit": int(restore_exit or -1)},
    "deployment": {
        "method": "docker run",
        "container": "ds41-nvfp4-tp4-feas-1210",
        "image": "sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e",
        "port": "127.0.0.1:48165:8000",
        "gpu_devices": "2,3,4,5",
        "overlay": "quant_config.py -> vllm/models/deepseek_v4_1/quant_config.py (NVFP4 专家层)",
        "shim": "shim/sitecustomize.py via PYTHONPATH=/shim (triton_kernels.matmul_ogs 兼容层)",
        "shim_reason": "镜像系统级 triton_kernels 1.0.0+git4c7e62b7.nv26.8 已把 matmul_ogs.py 改名为 matmul.py，"
                       "vLLM fused_moe 仍按旧名 import，导致 MXFP4/NVFP4 启动失败",
    },
    "host": {
        "hostname": sh("hostname"),
        "ip": "10.10.80.30",
        "gpu_model": "NVIDIA RTX PRO 6000 Blackwell Server Edition",
        "gpu_count": 4,
        "gpu_memory": "96GB",
        "driver": sh("nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1"),
        "nvlink": "无（PCIe）",
        "numa": "GPU 2,3,4,5 同属 NUMA node 1（CPU 16-31,48-63）",
    },
    "weights": {
        "path": "/data2/DeepSeek-V4.1-Flash-NVFP4",
        "mount": "只读挂载到 /models/DeepSeek-V4.1-Flash-NVFP4",
        "disk_size_gib": 399.52,
        "engram_files_gib": 97.57,
        "non_engram_gib": 301.95,
        "quantization": "NVFP4（group_size 16，expert_dtype fp4），Engram embed 为 mxfp4",
        "hf_hub_offline": "HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1",
    },
    "launch_params": {
        "TP": int(tp) if tp else 4,
        "PP": int(pp) if pp else 1,
        "max_model_len": int(ctx_limit) if ctx_limit else None,
        "max_num_seqs": int(slots) if slots else None,
        "max_num_batched_tokens": int(batched) if batched else None,
        "gpu_memory_utilization": 0.95,
        "kv_cache_dtype": kv_dtype,
        "speculative": "dspark --draft-tokens 7 --adaptive-verification=true --adaptive-verification-cost-scale 0.5",
        "engram": "--engram-table-memory ram",
        "b12x_autotune": 0,
        "oneshot": "VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0, ..._FUSED_ADD_RMS_NORM_MAX_SIZE=0",
        "allreduce_logged": allreduce,
    },
    "readiness": {
        "startup_to_ready_seconds": ready_seconds,
        "models_check": models_ok,
        "smoke_check": smoke_ok,
        "kv_cache_tokens": int(budget) if budget and budget.isdigit() else None,
        "max_concurrency_131072": float(max_conc) if max_conc else None,
    },
    "memory_per_gpu_gib": {
        "weights_model_loading": float(weights) if weights else None,
        "weights_plus_nontorch": float(nontorch) if nontorch else None,
        "peak_activation": float(activation) if activation else None,
        "cudagraph": float(graph) if graph else None,
        "free_memory_on_device": free_mem,
        "desired_utilization": desired,
        "kv_cache_gib": None,
    },
    "engram_host_ram": {
        "mapped_total_gib": float(engram[0]) if engram else None,
        "tp": int(engram[1]) if engram else None,
        "per_rank_per_layer_gib": float(engram_rank) if engram_rank else None,
    },
    "gpu_memory_samples": "gpu-memory.log（四个时点）",
    "reclaim": {
        "disabled_singlenodedeployments": ["d-705400127-v1", "d-769001443-v1",
                                           "d-705400127-v2", "d-769001443-v2"],
        "scaled_deployments": [],
        "untouched": "cg-tenant/d-20（固定 GPU0）",
        "restore_result": sh("kubectl get deploy -A 2>/dev/null | grep -E 'd-705400127|d-769001443|d-20'"),
    },
    "notes": [
        "本轮只做可行性验证：确认服务能否起、实际显存占用与 KV 容量",
        "显存与时间均由脚本现场采集，证据见 server.log / gpu-memory.log / maintenance.log",
    ],
}

if budget and budget.isdigit() and nontorch:
    kv = 90.22 - float(nontorch) - (float(activation) if activation else 0) - (float(graph) if graph else 0)
    doc["memory_per_gpu_gib"]["kv_cache_gib"] = round(kv, 2)

json.dump(doc, open("deployment.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("wrote deployment.json")

mem = doc["memory_per_gpu_gib"]
launch = doc["launch_params"]
ready = doc["readiness"]
engram = doc["engram_host_ram"]
lines = [
    "# DeepSeek-V4.1-Flash-NVFP4 / TP4 可行性验证",
    "",
    f"测试开始：{start_time}",
    f"测试结束：{end_time}",
    f"退出码：work_exit={doc['exit']['work_exit']} restore_exit={doc['exit']['restore_exit']}",
    "",
    "## 部署",
    "",
    "| 项 | 值 |",
    "|---|---|",
    f"| 部署方式 | docker run，容器 `{doc['deployment']['container']}` |",
    f"| 镜像 | `{doc['deployment']['image']}` |",
    f"| 端口 | `{doc['deployment']['port']}` |",
    f"| GPU | `device={doc['deployment']['gpu_devices']}` |",
    f"| overlay | {doc['deployment']['overlay']} |",
    "",
    "## 主机与硬件",
    "",
    "| 项 | 值 |",
    "|---|---|",
    f"| 主机 | `{doc['host']['hostname']}` / `{doc['host']['ip']}` |",
    f"| 卡型 | {doc['host']['gpu_model']} × {doc['host']['gpu_count']}（{doc['host']['gpu_memory']}） |",
    f"| 驱动 | {doc['host']['driver']} |",
    f"| NVLink | {doc['host']['nvlink']} |",
    f"| NUMA | {doc['host']['numa']} |",
    "",
    "## 权重与离线",
    "",
    "| 项 | 值 |",
    "|---|---|",
    f"| 路径 | `{doc['weights']['path']}` |",
    f"| 挂载 | {doc['weights']['mount']} |",
    f"| 磁盘大小 | {doc['weights']['disk_size_gib']} GiB（Engram {doc['weights']['engram_files_gib']} GiB + 其余 {doc['weights']['non_engram_gib']} GiB） |",
    f"| 量化 | {doc['weights']['quantization']} |",
    f"| 离线 | {doc['weights']['hf_hub_offline']} |",
    "",
    "## 关键启动参数（取自 server.log）",
    "",
    "| 项 | 值 |",
    "|---|---|",
    f"| TP / PP | {launch['TP']} / {launch['PP']} |",
    f"| 上下文上限 | {launch['max_model_len']} |",
    f"| 槽位 max_num_seqs | {launch['max_num_seqs']} |",
    f"| max_num_batched_tokens | {launch['max_num_batched_tokens']} |",
    f"| 显存利用率 | {launch['gpu_memory_utilization']} |",
    f"| KV dtype | {launch['kv_cache_dtype']} |",
    f"| 推测解码 | {launch['speculative']} |",
    f"| Engram | {launch['engram']} |",
    f"| B12X autotune | {launch['b12x_autotune']} |",
    f"| oneshot | {launch['oneshot']} |",
    f"| all-reduce 日志 | {launch['allreduce_logged']} |",
    "",
    "## 服务就绪",
    "",
    "| 项 | 值 |",
    "|---|---|",
    f"| 启动到就绪 | {ready['startup_to_ready_seconds']} 秒 |",
    f"| /v1/models 校验 | {ready['models_check']} |",
    f"| 冒烟生成 | {ready['smoke_check']} |",
    f"| KV cache | {ready['kv_cache_tokens']} tokens |",
    f"| 131072 上下文最大并发 | {ready['max_concurrency_131072']}x |",
    "",
    "## 显存占用（每卡）",
    "",
    "| 项 | GiB |",
    "|---|---:|",
    f"| 权重（Model loading） | {mem['weights_model_loading']} |",
    f"| 权重 + non-torch | {mem['weights_plus_nontorch']} |",
    f"| 峰值激活 | {mem['peak_activation']} |",
    f"| CUDA Graph | {mem['cudagraph']} |",
    f"| KV cache（推算） | {mem['kv_cache_gib']} |",
    f"| 启动时可用 | {mem['free_memory_on_device']} |",
    f"| 目标利用率 | {mem['desired_utilization']} |",
    "",
    "## Engram 主机内存",
    "",
    f"- 映射总量：{engram['mapped_total_gib']} GiB（TP{engram['tp']}）",
    f"- 每 rank 每层：{engram['per_rank_per_layer_gib']} GiB",
    "- Engram 表走主机 RAM，不占显存",
    "",
    "## 显存采样",
    "",
    "四个时点的 `nvidia-smi` 原始输出见同目录 `gpu-memory.log`，每份带时间戳。",
    "",
    "## 腾退与恢复",
    "",
    "- 停用的 singlenodedeployment：" + "、".join(doc["reclaim"]["disabled_singlenodedeployments"]),
    f"- 缩容的 deployment：{doc['reclaim']['scaled_deployments'] or '无'}",
    f"- 未受影响：{doc['reclaim']['untouched']}",
    "",
    "恢复结果：",
    "",
    "```",
    doc["reclaim"]["restore_result"],
    "```",
    "",
    "## 证据文件",
    "",
    "| 文件 | 内容 |",
    "|---|---|",
    "| `server.log` | 服务启动日志（显存分解、KV、TP/PP、槽位） |",
    "| `gpu-memory.log` | 四个时点 nvidia-smi 原始输出 |",
    "| `maintenance.log` | 脚本全流程输出 |",
    "| `deployment.json` | 机器可读部署记录 |",
    "| `models.json` / `smoke.json` | /v1/models 与冒烟生成 |",
    "| `quick/` | 快速吞吐验证（C1/C8/C32 单轮） |",
    "",
]
open("deployment.md", "w", encoding="utf-8").write("\n".join(lines))
print("wrote deployment.md")
PY
}

restore() {
  original_exit=$?
  trap - EXIT INT TERM
  set +e
  docker logs "$server" >server.log 2>&1
  sample_gpu "测试结束且容器清理后"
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
  work_exit=$original_exit
  restore_exit=$failed
  echo "Finished $(date -Is) work_exit=$original_exit restore_exit=$failed"
  echo "$original_exit $failed" > finished
  write_deployment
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
test -f "$overlay_src"
test -f "$shim_dir/sitecustomize.py"
test -d "$weights"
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
sample_gpu "测试前（腾退后/服务启动前）"
launch_ts=$(date +%s)
docker run -d --name "$server" --label "ds41.run=$run_dir" --init --ipc=host --gpus "\"device=$devices\"" \
  -p 127.0.0.1:48165:8000 --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  -v "$weights:/models/DeepSeek-V4.1-Flash-NVFP4:ro" -v "$run_dir/cache:/cache" \
  -v "$overlay_src:/opt/venv/lib/python3.12/site-packages/vllm/models/deepseek_v4_1/quant_config.py:ro" \
  -v "$shim_dir:/shim:ro" -e PYTHONPATH=/shim \
  -e PROFILE=ds41-flash -e HARDWARE_PROFILE=rtx-pro-6000-pcie -e TP=4 -e PORT=8000 \
  -e MODEL=/models/DeepSeek-V4.1-Flash-NVFP4 -e SERVED_MODEL_NAME=DeepSeek-V4.1-Flash-NVFP4 \
  -e MAX_MODEL_LEN=131072 -e MAX_NUM_SEQS=128 -e MAX_NUM_BATCHED_TOKENS=4096 \
  -e GPU_MEMORY_UTILIZATION=0.95 -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1 \
  -e B12X_AUTOTUNE=0 -e VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0 \
  -e VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0 "$image" \
  --engram-table-memory ram --mode dspark --draft-tokens 7 \
  --adaptive-verification=true --adaptive-verification-cost-scale 0.5
ready=0
for ((attempt=0; attempt<360; attempt++)); do
  if curl -fsS --max-time 3 http://127.0.0.1:48165/v1/models >models.json 2>/dev/null; then ready=1; break; fi
  if [[ $(docker inspect -f '{{.State.Running}}' "$server" 2>/dev/null) != true ]]; then
    echo "container exited during startup"
    docker logs "$server" >server.log 2>&1
    exit 4
  fi
  sleep 5
done
if [[ $ready -ne 1 ]]; then
  echo "service did not become ready in 30 minutes"
  docker logs "$server" >server.log 2>&1
  exit 5
fi
echo $(( $(date +%s) - launch_ts )) > ready.txt
echo "ready after $(cat ready.txt) seconds"
sample_gpu "服务就绪后"
python3 -c 'import json; assert any(m["id"]=="DeepSeek-V4.1-Flash-NVFP4" for m in json.load(open("models.json"))["data"])'
curl -fsS --max-time 180 -H 'Content-Type: application/json' -d '{"model":"DeepSeek-V4.1-Flash-NVFP4","prompt":"The capital of France is","max_tokens":12,"temperature":0}' http://127.0.0.1:48165/v1/completions >smoke.json
python3 -c 'import json; assert json.load(open("smoke.json"))["choices"][0]["text"].strip()'
docker logs "$server" >server.log 2>&1
budget=$(python3 -c 'import re; s=open("server.log").read(); m=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",s,re.I); print(int(m[-1].replace(",","")) if m else "")' )
echo "Feasibility ready. Logical KV token budget ${budget:-UNKNOWN}"
echo "=== 显存分解 ==="
grep -oE "Model loading took [0-9.]+ GiB" server.log | sort -u | head -2
grep -oE "Actual usage is [0-9.]+ GiB for consumed memory \(weights \+ non-torch\), [0-9.]+ GiB for peak activation, and [0-9.]+ GiB for CUDAGraph memory" server.log | sort -u | head -2
grep -oE "Engram mapped-host RAM: [0-9.]+ GiB packed tables across TP[0-9]+" server.log | tail -1
grep -oE "Maximum concurrency for [0-9,]+ tokens per request: [0-9.]+x" server.log | tail -1
echo "=== 快速吞吐验证 (C1/C8/C32, 单轮) ==="
timeout 25m docker run --name "$client" --label "ds41.run=$run_dir" --network host --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -v "$run_dir:/run-bench" -w /run-bench --entrypoint python "$image" \
  benchmark/run.py /run-bench/quick --suite legacy --rounds 1 --kv-budget "$budget" \
  --model-context-limit 131072 --contexts 0 --concurrency 1,8,32 \
  --cell-warmup-timeout 600 --prefill-contexts 8k \
  --host http://127.0.0.1:48165 --model DeepSeek-V4.1-Flash-NVFP4 || quick_exit=$?
sample_gpu "测试进行中（quick 跑完时）"
echo "quick_exit=${quick_exit:-0}"
exit ${quick_exit:-0}
