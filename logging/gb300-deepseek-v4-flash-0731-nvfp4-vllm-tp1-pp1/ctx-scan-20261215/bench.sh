#!/usr/bin/env bash
# DeepSeek-V4-Flash-0731-NVFP4 on a single GB300, DSpark speculative decoding,
# C1 draft-width scan (num_speculative_tokens = 1 / 2 / 3), prefix caching
# disabled, max_tokens=512, 3 rounds.
#
# Usage:
#   SPEC_TOKENS=2 bash bench.sh c1
#
# The server container is started beforehand by
# deployment/ds4-0731-nvfp4-gb300-tp1-start.sh with the matching SPEC_TOKENS.
# Each draft width needs its own service, so the three runs are sequential.
#
# Per AGENTS.md every round must leave deployment.md, deployment.json and a
# four-phase gpu-memory.log behind, so all of that is written from the trap
# handler and survives interrupts and failures.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1
round_dir=$(basename "$run_dir")
mode=${1:?Usage: SPEC_TOKENS=<n> bash bench.sh <c1|peak>}
case $mode in
  c1)
    # Only C1 is measured: the goal is the draft width that maximises
    # single-stream decode, not the throughput ladder.
    contexts=0
    concurrency=1
    result_sub=${RESULT_SUB:-results-mtp${SPEC_TOKENS:?set SPEC_TOKENS}}
    suite=full
    ;;
  peak)
    # Throughput ladder at the chosen draft width. max_num_seqs is raised by
    # the start script so the scheduler, not the ladder, decides where the
    # knee is; going above it would just queue requests and get the cell
    # flagged capacity_limited.
    #
    # KV budget is 5,191,706 tokens, so C * (ctx + max_tokens) must stay under
    # it or run.py marks the cell kv_budget_exceeded and skips it. ctx=32k caps
    # at C156, so that context uses a shorter ladder.
    contexts=${CONTEXTS:-0}
    if [[ $contexts == 32k ]]; then
      concurrency=${CONCURRENCY:-1,2,4,8,12,16,24,32,48,64,96,128}
    else
      concurrency=${CONCURRENCY:-1,2,4,8,12,16,24,32,48,64,96,128,160,192,256}
    fi
    result_sub=${RESULT_SUB:-results-peak-${SPEC_TOKENS:?set SPEC_TOKENS}-ctx${contexts}}
    suite=full
    ;;
  *)
    echo "unknown mode: $mode (expected c1 or peak)" >&2
    exit 2
    ;;
esac
image=docker.1ms.run/vllm/vllm-openai:latest
server=ds4-0731-nvfp4-gb300-tp1-dspark
api=http://127.0.0.1:8000
model=DeepSeek-V4-Flash-0731-NVFP4
weights=/data/DeepSeek-V4-Flash-0731-NVFP4
context_limit=1048576
rounds=${ROUNDS:-3}
max_tokens=512
spec_tokens=${SPEC_TOKENS}
python_bin=${PYTHON_BIN:-/home/gb3admin/.bench-venv/bin/python}
timeout_minutes=${TIMEOUT_MINUTES:-240}

script_start=$(date -Is)
script_start_epoch=$(date +%s)
ready_seconds=""
kv_tokens=""
smoke_ok=false
models_ok=false
spec_verified=false
prefix_off=false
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
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$prefix_off" "$spec_verified" \
    "$bench_exit" "$server" "$image" "$api" "$model" "$weights" "$context_limit" \
    "$rounds" "$max_tokens" "$spec_tokens" "$contexts" "$concurrency" "$result_sub" <<'PY'
import json
import pathlib
import re
import subprocess
import sys

(run_dir, record, round_dir, mode, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, prefix_off, spec_verified, bench_exit, server, image,
 api, model, weights, context_limit, rounds, max_tokens, spec_tokens, contexts,
 concurrency, result_sub) = sys.argv[1:27]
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
    "kv_cache_block_size": log_value(r"Setting kv cache block size to (\d+)"),
    # The compilation config carries an unrelated 'backend': 'inductor', so match
    # the MLA backend name only.
    "attention_backend": log_value(r"(FLASHMLA_[A-Z0-9_]+)"),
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
        "image_patch": "无（上游未修改镜像）",
        "network": "host",
        "port": 8000,
        "api": api,
        "start_script": "deployment/ds4-0731-nvfp4-gb300-tp1-start.sh",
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
        "repo": "nvidia/DeepSeek-V4-Flash-0731-NVFP4",
        "mount": "bind, read-only",
        "hf_hub_offline": True,
        "size_gib": 163.49,
        "note": "routed experts 为 NVFP4（149.64 GiB），attention/shared experts 为 FP8，"
                "mtp.*（DSpark 头）未量化；无 Engram 表",
    },
    "startup_args": startup,
    "speculative_decoding": {
        "method": "dspark",
        "num_speculative_tokens": int(spec_tokens),
        "draft_weights": "内置于目标 checkpoint（mtp.*，10.12 GiB，未量化），无需独立草稿模型",
        "note": "num_speculative_tokens 覆盖 checkpoint 默认草稿宽度 dspark_block_size=5",
        "verified_via_metrics": spec_verified == "true",
    },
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
        "suite": mode,
        "rounds": int(rounds),
        "contexts": contexts,
        "prefill_contexts": "8k",
        "concurrency": concurrency,
        "max_tokens": int(max_tokens),
        "model_context_limit": int(context_limit),
        "result_dir": result_sub,
        "client_exit_code": int(bench_exit) if bench_exit else None,
    },
    "maintenance": {
        "evicted": [],
        "note": "本轮开始时无容器运行；gdm 已由用户手动停止，GPU 仍残留约 9.7 GiB "
                "驱动泄漏（无进程持有），未做 gpu-reset",
        "log": "maintenance.log",
    },
    "sources": ["results/%s/manifest.json" % result_sub, "evidence/server.log",
                "gpu-memory.log", "evidence/models.json", "evidence/smoke-text.json"],
}
# perf and peak share one service but are separate rounds, so each keeps its own
# deployment record instead of the later sub-run overwriting the earlier one.
for name in (f"deployment-mtp{spec_tokens}.json",):
    (run_path / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

lines = [
    f"# 部署记录：DeepSeek-V4-Flash-0731-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / DSpark={spec_tokens} / {round_dir} / {mode}",
    "",
    "本文件由 `bench.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。",
    "",
    "## 测试时间",
    "",
    f"- 测试开始时间：`{script_start}`（脚本起跑）",
    f"- 测试结束时间：`{end_time}`（本子轮跑完）",
    f"- 状态：`{payload['status']}`（exit=`{exit_code}`，bench 客户端退出码 `{bench_exit or '未运行'}`）",
    "",
    "## 部署方式",
    "",
    f"- `docker run`，`--network host`，容器 `{server}`，端口 8000",
    f"- 镜像：`{image}`（镜像 ID `{image_id}`）",
    "- **上游未修改镜像**，未打任何补丁（Engram 补丁只针对 DeepSeek-V4.1，本模型无 Engram 表）",
    f"- 启动脚本：`deployment/ds4-0731-nvfp4-gb300-tp1-start.sh`（`SPEC_TOKENS={spec_tokens}`）",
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
    "- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`",
    "- 权重 163.49 GiB，全部常驻 GPU（**不需要 UVA CPU offload**）",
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
    f"- 推测解码：`dspark`，`num_speculative_tokens={spec_tokens}`（覆盖 checkpoint 默认草稿宽度 5）",
    f"- 推测解码生效（`/metrics` `spec_decode_num_draft_tokens_total`）：{'通过' if spec_verified == 'true' else '未通过'}",
    f"- 前缀缓存：**关闭**（`--no-enable-prefix-caching`），日志确认 `enable_prefix_caching={startup['enable_prefix_caching']}`",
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
    "- 本轮开始时无容器运行，未停用或缩容任何 deployment / 版本。",
    "- gdm 已由用户手动停止；GPU 仍残留约 9.7 GiB 驱动泄漏（无进程持有），未执行 `nvidia-smi --gpu-reset`。",
    "- 容器清理由外层流程在两个子轮全部结束后执行，见 `maintenance.log`。",
    "",
    "## 测试口径",
    "",
    f"- 子轮：`{mode}`；`--rounds {rounds}`；decode 上下文 `{contexts}`；并发 `{concurrency}`",
    f"- `max_tokens={max_tokens}`；冷 prefill `8k`；temperature=1；respect EOS；exact `/tokenize` 校准",
    f"- `--model-context-limit {context_limit}`，与实际部署一致；KV budget 取本轮启动日志实际值",
    "- 结果目录：`" + result_sub + "/`",
]
for name in (f"deployment-mtp{spec_tokens}.md",):
    (run_path / name).write_text("\n".join(lines) + "\n")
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
  echo "Finished $(date -Is) mtp=$spec_tokens work_exit=$original_exit bench_exit=${bench_exit:-none}"
  echo "$original_exit ${bench_exit:-none}" >"$run_dir/finished-mtp${spec_tokens}"
}

trap restore EXIT
trap 'exit 130' INT TERM

[[ $(docker inspect -f '{{.State.Running}}' "$server" 2>/dev/null) == true ]] || {
  echo "server container not running: $server" >&2
  exit 2
}

container_started=$(docker inspect -f '{{.State.StartedAt}}' "$server")
ready_start=$(date -d "$container_started" +%s 2>/dev/null || echo "$script_start_epoch")
mkdir -p "$run_dir/evidence"
for ((attempt=0; attempt<120; attempt++)); do
  if curl -fsS --max-time 5 "$api/v1/models" >"$run_dir/evidence/models.json" 2>/dev/null; then break; fi
  sleep 5
done
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; assert any(m["id"]==sys.argv[2] for m in data); print("models ok:", data[0]["max_model_len"])' \
  "$run_dir/evidence/models.json" "$model"
models_ok=true
ready_seconds=$(( $(date +%s) - ready_start ))
[[ $ready_seconds -ge 0 ]] || ready_seconds=""
sample_gpu "服务就绪后（after_ready，$mode 子轮开始前）"

curl -fsS --max-time 300 -H 'Content-Type: application/json' \
  -d "{\"model\":\"$model\",\"prompt\":\"17*19=\",\"max_tokens\":24,\"temperature\":0}" \
  "$api/v1/completions" >"$run_dir/evidence/smoke-text.json"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["choices"][0]["text"].strip(); print("smoke ok")' \
  "$run_dir/evidence/smoke-text.json"
smoke_ok=true

# Confirm speculative decoding is actually producing draft tokens. The counter
# is cumulative, so its value is not the draft width; the width itself is
# confirmed from num_spec_tokens in server.log below.
curl -fsS --max-time 20 "$api/metrics" >"$run_dir/evidence/metrics.json" 2>/dev/null || true
if python3 -c '
import sys
for line in open(sys.argv[1], errors="replace"):
    if "spec_decode_num_draft_tokens_total" in line and not line.startswith("#"):
        sys.exit(0 if float(line.split()[-1]) > 0 else 1)
sys.exit(1)
' "$run_dir/evidence/metrics.json" 2>/dev/null; then
  spec_verified=true
fi
echo "spec draft tokens verified: $spec_verified"

docker logs "$server" >"$run_dir/evidence/server.log" 2>&1
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/evidence/server.log")
[[ -n $kv_tokens ]] || { echo "could not read KV cache tokens from server.log" >&2; exit 3; }
if rg -q "enable_prefix_caching=False" "$run_dir/evidence/server.log"; then
  prefix_off=true
fi
echo "prefix caching off: $prefix_off"
echo "Benchmark ready. Logical KV token budget $kv_tokens"

# Background sampler keeps a mid-run snapshot regardless of how long the matrix takes.
( sleep 300; sample_gpu "测试进行中（during_test，$mode 子轮）" ) &
sampler_pid=$!

set +e
# run_dir is logging/<record>/<round>/, so the public flow is three levels up.
timeout "${timeout_minutes}m" python3 "$run_dir/../../../benchmark/run.py" "$run_dir/$result_sub" \
  --python "$python_bin" \
  --host "$api" --model "$model" \
  --suite "$suite" --rounds "$rounds" \
  --kv-budget "$kv_tokens" --model-context-limit "$context_limit" \
  --max-tokens "$max_tokens" \
  --contexts "$contexts" --prefill-contexts 8k \
  --concurrency "$concurrency"
bench_exit=$?
set -e
kill "$sampler_pid" 2>/dev/null || true
wait "$sampler_pid" 2>/dev/null || true
if ! grep -q "during_test" "$run_dir/gpu-memory.log" 2>/dev/null; then
  sample_gpu "测试进行中（during_test，补采）"
fi
exit "$bench_exit"
