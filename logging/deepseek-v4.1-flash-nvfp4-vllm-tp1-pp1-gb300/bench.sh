#!/usr/bin/env bash
# Full benchmark run for DeepSeek-V4.1-Flash-NVFP4 on a single GB300 (TP1/PP1).
# Samples GPU memory at the four required points and writes deployment.md /
# deployment.json from the trap, so an interrupted run still leaves a record.
set -euo pipefail
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
run_dir="${1:?Usage: bash bench.sh RUN_DIR [kv-budget]}"
kv_budget="${2:?Usage: bash bench.sh RUN_DIR <kv-budget from server.log>}"
model_context_limit="${MODEL_CONTEXT_LIMIT:-1048576}"
host="${HOST:-http://127.0.0.1:8000}"
model="${MODEL:-DeepSeek-V4.1-Flash-NVFP4}"
python_bin="${PYTHON_BIN:-/home/gb3admin/.bench-venv/bin/python}"
container="${CONTAINER:-ds41-flash-nvfp4-gb300-tp1}"

# run.py refuses an existing result directory, so only the evidence dir is
# created here; run.py creates results/ itself.
mkdir -p "$run_dir/evidence"
run_dir="$(cd -- "$run_dir" && pwd)"
start_iso="$(date -Is)"
end_iso=""
status="running"
exit_code=0

sample_gpu() {
  {
    echo "### $(date -Is) $1"
    nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
      --format=csv
  } >> "$run_dir/gpu-memory.log"
}

finalize() {
  exit_code=$?
  end_iso="$(date -Is)"
  if [[ $exit_code -ne 0 ]]; then status="failed"; else status="completed"; fi
  docker logs "$container" > "$run_dir/evidence/server.log" 2>&1 || true
  docker inspect "$container" > "$run_dir/evidence/container-inspect.json" 2>&1 || true
  curl -s -m 20 "$host/v1/models" > "$run_dir/evidence/models.json" 2>&1 || true
  hostname > "$run_dir/evidence/hostname.txt" || true
  nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
    --format=csv > "$run_dir/evidence/nvidia-smi-now.csv" 2>&1 || true
  nvidia-smi topo -m > "$run_dir/evidence/nvidia-smi-topo.txt" 2>&1 || true
  python3 - "$run_dir" "$start_iso" "$end_iso" "$status" "$exit_code" "$kv_budget" \
    "$model_context_limit" "$model" <<'PY'
import json, pathlib, subprocess, sys
run_dir, start, end, status, code, kv, limit, model = sys.argv[1:9]
root = pathlib.Path(run_dir)
image = ""
try:
    inspect = json.loads((root / "evidence" / "container-inspect.json").read_text())
    image = inspect[0].get("Image", "")
except Exception:
    pass
payload = {
    "record": "deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300",
    "run_dir": str(root),
    "test_start_time": start,
    "test_end_time": end,
    "status": status,
    "exit_code": int(code),
    "deployment": {
        "method": "docker run",
        "container": "ds41-flash-nvfp4-gb300-tp1",
        "image": image,
        "port": 8000,
    },
    "weights": {
        "path": "/data/DeepSeek-V4.1-Flash-NVFP4",
        "mount": "bind, read-only",
        "hf_hub_offline": True,
    },
    "benchmark": {
        "model": model,
        "kv_budget": int(kv),
        "model_context_limit": int(limit),
    },
}
(root / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
PY
  {
    echo "# 部署记录：DeepSeek-V4.1-Flash-NVFP4 / vLLM / GB300 TP1 PP1"
    echo
    echo "- 测试开始时间：$start_iso"
    echo "- 测试结束时间：$end_iso"
    echo "- 状态：$status（exit=$exit_code）"
    echo "- KV budget：$kv_budget；model context limit：$model_context_limit"
    echo "- 证据：server.log / gpu-memory.log / maintenance.log / evidence/"
    echo
    echo "详细参数与就绪情况见 evidence/server.log。"
  } > "$run_dir/deployment.md"
}
trap finalize EXIT

sample_gpu "服务就绪后（基准开始前）"
python3 "$script_dir/../../benchmark/run.py" "$run_dir/results" \
  --python "$python_bin" \
  --host "$host" --model "$model" \
  --kv-budget "$kv_budget" \
  --model-context-limit "$model_context_limit" \
  --contexts 0,4k,32k,128k,256k \
  --prefill-contexts 8k,32k \
  --concurrency 1,2,4,8,16,24 \
  --rounds 5
bench_status=$?

sample_gpu "测试进行中（基准结束后）"
python3 "$script_dir/../../benchmark/summarize.py" "$run_dir/results" || true
exit "$bench_status"
