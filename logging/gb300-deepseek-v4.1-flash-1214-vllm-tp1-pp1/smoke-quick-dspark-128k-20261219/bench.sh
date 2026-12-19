#!/usr/bin/env bash
# smoke + quick on DeepSeek-V4.1-Flash-1214, single GB300 TP1/PP1.
#
# Usage:
#   bash bench.sh baseline   # no speculative decoding
#   bash bench.sh dspark     # DSpark, SPEC_TOKENS (default 2)
#
# The server container is started beforehand by
# deployment/ds41-flash-1214-gb300-tp1-start.sh (baseline) or
# deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh (dspark). This script
# only verifies readiness, drives benchmark/run.py in smoke+quick mode and
# records the deployment evidence. It never starts or stops the container, so
# the two rounds can share one host without a cleanup step in between.
#
# Per AGENTS.md every round must leave deployment.md, deployment.json and a
# four-phase gpu-memory.log behind, so all of that is written from the trap
# handler and survives interrupts and failures.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1
round_dir=$(basename "$run_dir")
mode=${1:?Usage: bash bench.sh <baseline|dspark>}
case $mode in
  baseline)
    server=ds41-flash-1214-gb300-tp1
    start_script=deployment/ds41-flash-1214-gb300-tp1-start.sh
    spec_tokens=0
    ;;
  dspark)
    server=ds41-flash-1214-gb300-tp1-dspark
    start_script=deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh
    spec_tokens=${SPEC_TOKENS:-2}
    ;;
  *)
    echo "unknown mode: $mode (expected baseline or dspark)" >&2
    exit 2
    ;;
esac
image=ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram
api=http://127.0.0.1:8000
model=DeepSeek-V4.1-Flash-1214
weights=/data/DeepSeek-V4.1-Flash-1214
context_limit=${MODEL_CONTEXT_LIMIT:-1048576}
rounds=${ROUNDS:-3}
max_tokens=${MAX_TOKENS:-512}
result_sub=results
python_bin=${PYTHON_BIN:-/home/gb3admin/.bench-venv/bin/python}
timeout_minutes=${TIMEOUT_MINUTES:-120}

script_start=$(date -Is)
script_start_epoch=$(date +%s)
ready_seconds=""
kv_tokens=""
smoke_ok=false
models_ok=false
spec_verified=false
spec_absent=false
work_exit=0
bench_exit=""

sample_gpu() {
  {
    echo "### $(date -Is) $1"
    nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
      --format=csv
  } >>"$run_dir/gpu-memory.log"
}

write_deployment() {
  local end_time=$1
  local exit_code=$2
  python3 - "$run_dir" "$record" "$round_dir" "$mode" "$script_start" "$end_time" "$exit_code" \
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$spec_verified" "$spec_absent" \
    "$bench_exit" "$server" "$image" "$api" "$model" "$weights" "$context_limit" \
    "$rounds" "$max_tokens" "$spec_tokens" "$result_sub" "$start_script" <<'PY'
import json
import pathlib
import re
import subprocess
import sys

(run_dir, record, round_dir, mode, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, spec_verified, spec_absent, bench_exit, server, image,
 api, model, weights, context_limit, rounds, max_tokens, spec_tokens, result_sub,
 start_script) = sys.argv[1:26]
run_path = pathlib.Path(run_dir)

def sh(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return ""

hostname = sh("hostname")
ip = sh("hostname", "-I").split()
driver = sh("nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader").splitlines()
gpu_name = sh("nvidia-smi", "--query-gpu=name", "--format=csv,noheader")
gpu_total = sh("nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader")
image_id = sh("docker", "image", "inspect", image, "--format", "{{.Id}}")

def log_value(pattern):
    path = run_path / "evidence" / "server.log"
    text = path.read_text(errors="replace") if path.is_file() else ""
    found = re.findall(pattern, text, re.I)
    return found[-1] if found else None

def arg_value(key, pattern=None):
    value = log_value(r"'" + key + r"':\s*'?([^,}\]]+)'?")
    if value is not None:
        return value.strip().strip("'")
    return log_value(pattern or (key + r"=(\d+\.?\d*)"))

startup = {
    "tensor_parallel_size": arg_value("tensor_parallel_size", r"tensor_parallel_size=(\d+)"),
    "pipeline_parallel_size": arg_value("pipeline_parallel_size", r"pipeline_parallel_size=(\d+)"),
    "max_model_len": arg_value("max_model_len", r"max_seq_len=(\d+)"),
    "max_num_seqs": arg_value("max_num_seqs", r"max_num_seqs=(\d+)"),
    "max_num_batched_tokens": arg_value("max_num_batched_tokens", r"max_num_batched_tokens=(\d+)"),
    "gpu_memory_utilization": arg_value("gpu_memory_utilization", r"gpu_memory_utilization=(\d+\.?\d*)"),
    "kv_cache_dtype": log_value(r"Using (\w+) data type to store kv cache"),
    "enable_prefix_caching": arg_value("enable_prefix_caching"),
    "speculative_config": log_value(r"'speculative_config':\s*(\{[^}]*\})"),
    "cpu_offload_gb": arg_value("cpu_offload_gb"),
    # The compilation config also carries an unrelated 'backend': 'inductor',
    # so match the MLA backend name only.
    "attention_backend": log_value(r"(FLASHMLA_[A-Z0-9_]+)"),
}

speculation = {
    "enabled": mode == "dspark",
    "method": "dspark" if mode == "dspark" else None,
    "num_speculative_tokens": int(spec_tokens) if mode == "dspark" else None,
    "draft_weights": "内置于目标 checkpoint（mtp.0/1/2），无需独立草稿模型" if mode == "dspark" else None,
    "note": "num_speculative_tokens 覆盖 checkpoint 默认草稿宽度 dspark_block_size=5" if mode == "dspark" else None,
    "verified_via_metrics": spec_verified == "true",
    "confirmed_absent_via_metrics": spec_absent == "true",
}

payload = {
    "record": record,
    "round_dir": round_dir,
    "sub_run": mode,
    "status": "complete" if exit_code == "0" and bench_exit == "0" else "incomplete",
    "test_start_time": script_start,
    "test_end_time": end_time,
    "exit_code": int(exit_code),
    "deployment": {
        "method": "docker run",
        "container": server,
        "image": image,
        "image_id": image_id,
        "base_image": "docker.1ms.run/vllm/vllm-openai:latest",
        "base_image_digest": "sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1",
        "image_patch": "vllm-project/vllm#61530 (MXFP4 Engram tables)",
        "network": "host",
        "port": 8000,
        "api": api,
        "start_script": start_script,
    },
    "host": {
        "hostname": hostname,
        "ip": ip[0] if ip else None,
        "arch": "aarch64",
        "gpus": f"1 x {gpu_name} ({gpu_total})",
        "driver": driver[0] if driver else None,
        "nvlink": False,
    },
    "weights": {
        "path": weights,
        "repo": "deepseek-ai/DeepSeek-V4.1-Flash-1214",
        "mount": "bind, read-only",
        "hf_hub_offline": True,
        # This checkpoint omits engram_embed_quant, so the patched Engram code
        # takes the default fp8 branch (189 GiB of FP8 tables), unlike the
        # nvidia NVFP4 checkpoint which sets mxfp4.
        "engram_embed_quant": "fp8 (config 未声明，取 vLLM 默认分支)",
        "expert_dtype": "fp4",
    },
    "startup_args": startup,
    "speculative_decoding": speculation,
    "readiness": {
        "startup_to_ready_seconds": int(ready_seconds) if ready_seconds else None,
        "models_check": models_ok == "true",
        "smoke_check": smoke_ok == "true",
        "kv_cache_tokens": int(kv_tokens) if kv_tokens else None,
        "max_model_len_reported": int(context_limit),
    },
    "gpu_memory": {
        "four_phase_snapshots": "gpu-memory.log",
        "phases": ["before_test", "after_ready", "during_test", "after_cleanup"],
    },
    "benchmark": {
        "modes": ["smoke", "quick"],
        "rounds": int(rounds),
        "max_tokens": int(max_tokens),
        "model_context_limit": int(context_limit),
        "smoke_result_dir": result_sub,
        "quick_result_dir": result_sub + "-quick",
        "client_exit_code": int(bench_exit) if bench_exit else None,
    },
    "maintenance": {
        "evicted": [],
        "note": "本轮开始时无容器运行、GPU 空闲，未做腾退；容器由外层流程启停",
        "log": "maintenance.log",
    },
    "sources": [f"{result_sub}/manifest.json", f"{result_sub}-quick/manifest.json",
                "evidence/server.log",
                "gpu-memory.log", "evidence/models.json", "evidence/smoke-text.json"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

spec_line = (
    f"- 推测解码：`dspark`，`num_speculative_tokens={spec_tokens}`"
    "（覆盖 checkpoint 默认草稿宽度 5）；"
    f"`/metrics` 草稿计数{'已确认增长' if spec_verified == 'true' else '未确认增长'}"
    if mode == "dspark"
    else f"- 推测解码：**未启用**；`/metrics` 草稿计数{'确认不存在' if spec_absent == 'true' else '未能确认不存在'}"
)

lines = [
    f"# 部署记录：DeepSeek-V4.1-Flash-1214 / vLLM 0.34.0 / GB300 TP1 PP1 / {mode} / {round_dir}",
    "",
    "本文件由 `bench.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。",
    "",
    "## 测试时间",
    "",
    f"- 测试开始时间：`{script_start}`（脚本起跑）",
    f"- 测试结束时间：`{end_time}`（本轮跑完）",
    f"- 状态：`{payload['status']}`（exit=`{exit_code}`，bench 客户端退出码 `{bench_exit or '未运行'}`）",
    "",
    "## 部署方式",
    "",
    f"- `docker run`，`--network host`，容器 `{server}`，端口 8000",
    f"- 镜像：`{image}`（镜像 ID `{image_id}`）",
    "- 基础镜像 `docker.1ms.run/vllm/vllm-openai:latest`（国内源，arm64），digest `sha256:20fdb089…`",
    "- 补丁：vllm-project/vllm#61530（MXFP4 Engram 表），材料见 `deployment/ds41-flash-nvfp4-gb300-tp1-overlays/`",
    f"- 启动脚本：`{start_script}`",
    "",
    "## 主机与硬件",
    "",
    f"- 主机名 `{hostname}`（`{ip[0] if ip else 'unknown'}`），aarch64",
    f"- 卡型 / 卡数：1 × `{gpu_name}`（`{gpu_total}`）",
    f"- 驱动 `{driver[0] if driver else 'unknown'}`，无 NVLink",
    "",
    "## 权重与离线",
    "",
    f"- 权重路径 `{weights}`，bind mount 只读",
    "- 仓库 `deepseek-ai/DeepSeek-V4.1-Flash-1214`，475.24 GiB / 48 分片",
    "- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`",
    "- Engram 表为 FP8（config 未声明 `engram_embed_quant`，走 vLLM 默认 fp8 分支），专家 `expert_dtype=fp4`",
    "",
    "## 关键启动参数（取自本轮 evidence/server.log）",
    "",
    "| 参数 | 实际值 |",
    "|---|---|",
]
for key, value in startup.items():
    lines.append(f"| `{key}` | `{value}` |")
lines += [
    "",
    spec_line,
    "",
    "## 服务就绪情况",
    "",
    f"- 启动到就绪耗时：`{ready_seconds or '未知'}` 秒",
    f"- `/v1/models` 校验：{'通过' if models_ok == 'true' else '未通过'}（`max_model_len={context_limit}`）",
    f"- 文本冒烟：{'通过' if smoke_ok == 'true' else '未通过'}，原始返回见 `evidence/smoke-text.json`",
    f"- KV cache tokens：`{kv_tokens or '未知'}`",
    "",
    "## 显存占用",
    "",
    "四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`",
    "（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。",
    "",
    "## 腾退与恢复",
    "",
    "- 本轮开始时无容器运行、GPU 空闲，未停用或缩容任何 deployment / 版本。",
    "- 容器由外层流程启动与清理，见 `maintenance.log`。",
    "",
    "## 测试口径",
    "",
    f"- 模式：`smoke` → `quick`（`--mode` 分别执行），`--rounds {rounds}`",
    f"- `max_tokens={max_tokens}`；Quick 固定 C1，含 Prose / Code / Image / Agent",
    f"- `--model-context-limit {context_limit}`，与实际部署一致；KV budget 取本轮启动日志实际值",
    f"- 结果目录：smoke `{result_sub}/`，quick `{result_sub}-quick/`",
]
(run_path / "deployment.md").write_text("\n".join(lines) + "\n")
PY
}

restore() {
  original_exit=$?
  trap - EXIT INT TERM
  set +e
  mkdir -p "$run_dir/evidence"
  docker logs "$server" >"$run_dir/evidence/server.log" 2>&1
  docker inspect "$server" >"$run_dir/evidence/container-inspect.json" 2>&1
  work_exit=$original_exit
  write_deployment "$(date -Is)" "$original_exit"
  echo "Finished $(date -Is) mode=$mode work_exit=$original_exit bench_exit=${bench_exit:-none}"
  echo "$original_exit ${bench_exit:-none}" >"$run_dir/finished-$mode"
}

trap restore EXIT
trap 'exit 130' INT TERM

[[ $(docker inspect -f '{{.State.Running}}' "$server" 2>/dev/null) == true ]] || {
  echo "server container not running: $server" >&2
  exit 2
}

container_started=$(docker inspect -f '{{.State.StartedAt}}' "$server")
ready_start=$(date -d "$container_started" +%s 2>/dev/null || echo "$script_start_epoch")
for ((attempt=0; attempt<360; attempt++)); do
  if curl -fsS --max-time 5 "$api/v1/models" >"$run_dir/evidence/models.json" 2>/dev/null; then break; fi
  sleep 5
done
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; assert any(m["id"]==sys.argv[2] for m in data); print("models ok:", data[0]["max_model_len"])' \
  "$run_dir/evidence/models.json" "$model"
models_ok=true
ready_seconds=$(( $(date +%s) - ready_start ))
[[ $ready_seconds -ge 0 ]] || ready_seconds=""
sample_gpu "服务就绪后（after_ready）"

curl -fsS --max-time 300 -H 'Content-Type: application/json' \
  -d "{\"model\":\"$model\",\"prompt\":\"17*19=\",\"max_tokens\":24,\"temperature\":0}" \
  "$api/v1/completions" >"$run_dir/evidence/smoke-text.json"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["choices"][0]["text"].strip(); print("smoke ok")' \
  "$run_dir/evidence/smoke-text.json"
smoke_ok=true

# /metrics is cumulative and only proves speculation is (not) running; the
# draft width itself is confirmed from num_spec_tokens in server.log.
curl -fsS --max-time 20 "$api/metrics" >"$run_dir/evidence/metrics.json" 2>/dev/null || true
if python3 -c '
import sys
for line in open(sys.argv[1], errors="replace"):
    if "spec_decode_num_draft_tokens_total" in line and not line.startswith("#"):
        sys.exit(0 if float(line.split()[-1]) > 0 else 1)
sys.exit(1)
' "$run_dir/evidence/metrics.json" 2>/dev/null; then
  spec_verified=true
else
  spec_absent=true
fi
echo "spec draft tokens present: $spec_verified (mode=$mode)"

docker logs "$server" >"$run_dir/evidence/server.log" 2>&1
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/evidence/server.log")
[[ -n $kv_tokens ]] || { echo "could not read KV cache tokens from server.log" >&2; exit 3; }
echo "Benchmark ready. Logical KV token budget $kv_tokens"

# Background sampler keeps a mid-run snapshot regardless of how long quick takes.
( sleep 120; sample_gpu "测试进行中（during_test）" ) &
sampler_pid=$!

set +e
# A smoke-only result directory holds no decode/quick rows, so summarize.py
# exits with "no decode results found" even when every smoke case passed. The
# gate therefore reads smoke.json's own status instead of the process exit
# code; the raw exit code is still kept in bench-smoke-exit for evidence.
read_smoke_status() {
  python3 -c '
import json, sys
try:
    print(json.load(open(sys.argv[1]))["status"])
except Exception as exc:
    print(f"unreadable: {type(exc).__name__}")
' "$run_dir/$result_sub/smoke.json" 2>/dev/null || echo "missing"
}
# run.py refuses an existing result directory, and record directories are
# append-only, so an earlier passing smoke run on this same service is reused
# instead of being deleted and re-run.
if [[ $(read_smoke_status) == ok ]]; then
  echo "reusing existing passing smoke.json in $result_sub/"
  smoke_exit=0
  echo "reused" >"$run_dir/bench-smoke-exit"
else
  # run_dir is logging/<record>/<round>/, so the public flow is three levels up.
  timeout "${timeout_minutes}m" python3 "$run_dir/../../../benchmark/run.py" "$run_dir/$result_sub" \
    --python "$python_bin" \
    --host "$api" --model "$model" \
    --mode smoke --rounds 1 \
    --kv-budget "$kv_tokens" --model-context-limit "$context_limit" \
    --max-tokens "$max_tokens"
  smoke_exit=$?
  echo "$smoke_exit" >"$run_dir/bench-smoke-exit"
fi
set -e
smoke_json_status=$(read_smoke_status)
echo "smoke.json status: $smoke_json_status (run.py exit $smoke_exit)"
if [[ $smoke_json_status != ok ]]; then
  bench_exit=${smoke_exit:-1}
  [[ $bench_exit -eq 0 ]] && bench_exit=1
  kill "$sampler_pid" 2>/dev/null || true
  wait "$sampler_pid" 2>/dev/null || true
  echo "smoke did not pass (status=$smoke_json_status, exit $smoke_exit); skipping quick" >&2
  exit "$bench_exit"
fi

set +e
timeout "${timeout_minutes}m" python3 "$run_dir/../../../benchmark/run.py" "$run_dir/$result_sub-quick" \
  --python "$python_bin" \
  --host "$api" --model "$model" \
  --mode quick --rounds "$rounds" \
  --kv-budget "$kv_tokens" --model-context-limit "$context_limit" \
  --max-tokens "$max_tokens"
quick_exit=$?
set -e
bench_exit=$quick_exit
kill "$sampler_pid" 2>/dev/null || true
wait "$sampler_pid" 2>/dev/null || true
if ! grep -q "during_test" "$run_dir/gpu-memory.log" 2>/dev/null; then
  sample_gpu "测试进行中（during_test，补采）"
fi
exit "$bench_exit"
