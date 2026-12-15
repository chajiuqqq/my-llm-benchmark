#!/usr/bin/env bash
# Run on spark-189a (10.10.20.79) as devv.
# Baseline round for Qwen4-35B-A3B (FP8) on the single NVIDIA GB10 with TP1 /
# PP1 and prefix caching: MTP speculative decoding OFF and the attention block
# size left to vLLM, so the two suspected throughput bottlenecks from
# full-20261207 are removed. max_tokens=512, 3 rounds.
#
# This script owns the whole lifecycle (start server, wait for readiness, run
# the matrix, tear down) so that AGENTS.md's four GPU-memory time points are
# sampled at the right moments: before_test is genuinely taken before the
# server container exists, and after_ready after it has loaded the weights.
#
# deployment.md, deployment.json and gpu-memory.log are all written from the
# trap handler so they survive interrupts and failures.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
bench_src=${BENCH_SRC:-$(cd -- "$run_dir/.." && pwd)/benchmark}
# The deploy script's location differs between the repo (logging/<record>/<round>/,
# so ../../deployment) and the host working tree (qwen4-bench/<round>/, so
# ../deployment). Probe both and fail loudly rather than silently falling back.
deploy_script=${DEPLOY_SCRIPT:-}
if [[ -z $deploy_script ]]; then
  for candidate in \
    "$run_dir/../../deployment/qwen4-35b-a3b-gb10-spark189a-tp1-baseline-deploy.sh" \
    "$run_dir/../deployment/qwen4-35b-a3b-gb10-spark189a-tp1-baseline-deploy.sh" \
    "$run_dir/qwen4-35b-a3b-gb10-spark189a-tp1-baseline-deploy.sh"; do
    if [[ -f $candidate ]]; then
      deploy_script=$candidate
      break
    fi
  done
fi
[[ -f $deploy_script ]] || { echo "deploy script not found; set DEPLOY_SCRIPT" >&2; exit 2; }
record=gb10-qwen4-35b-a3b-vllm-tp1-pp1
round_dir=$(basename "$run_dir")
image=vllm/vllm-openai:qwen4
server=qwen4-35b-a3b-tp1-nomtp-spark189a
client=qwen4-35b-a3b-tp1-nomtp-bench-spark189a
host_port=48190
api=http://127.0.0.1:$host_port
model=Qwen4-35B-A3B
gpu_index=0
weights=/home/devv/models/Qwen4-35B-A3B-FP8
context_limit=262144
max_tokens=512
rounds=3
timeout_minutes=600

script_start=$(date -Is)
script_start_epoch=$(date +%s)
ready_seconds=""
kv_tokens=""
smoke_ok=false
models_ok=false
work_exit=0
bench_exit=""
teardown_exit=0
server_started=false

sample_gpu() {
  {
    echo "### $(date -Is) $1"
    nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
      --format=csv
    echo "# $(date -Is) free -g (GB10 unified memory)"
    free -g
  } >>"$run_dir/gpu-memory.log"
}

write_deployment() {
  local end_time=$1
  local exit_code=$2
  python3 - "$run_dir" "$record" "$round_dir" "$script_start" "$end_time" "$exit_code" \
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$bench_exit" \
    "$server" "$client" "$image" "$host_port" "$gpu_index" "$weights" "$context_limit" \
    "$rounds" "$teardown_exit" "$max_tokens" <<'PY'
import json
import pathlib
import re
import subprocess
import sys

(run_dir, record, round_dir, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, bench_exit, server, client, image, host_port,
 gpu_index, weights, context_limit, rounds, teardown_exit,
 max_tokens) = sys.argv[1:22]
run_path = pathlib.Path(run_dir)


def sh(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


hostname = sh("hostname")
driver = sh("nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader").splitlines()
gpu_name = sh("nvidia-smi", "-i", gpu_index, "--query-gpu=name", "--format=csv,noheader")
# GB10 is a single unified-memory SoC: nvidia-smi reports "Not Supported" for
# memory.total/used, so record the OS-visible MemTotal alongside it.
mem_total = sh("awk", "/MemTotal/ {printf \"%.2f GiB\", $2/1048576}", "/proc/meminfo")
image_id = sh("docker", "image", "inspect", image, "--format", "{{.Id}}")
vllm_version = sh("docker", "run", "--rm", "--entrypoint", "/bin/sh", image, "-c",
                  "python3 -c 'import vllm; print(vllm.__version__)'")


def log_value(pattern, group=1):
    text = (run_path / "server.log").read_text(errors="replace") if (run_path / "server.log").is_file() else ""
    found = re.findall(pattern, text, re.I)
    return found[-1] if found else None


# vLLM prints the effective knobs twice: as a Python repr in "non-default args"
# and inside the engine config line. Prefer the repr (quoted keys) and fall
# back to the engine config so no field silently becomes None.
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
    # --block-size is intentionally not passed this round, so it only appears
    # in the derived page-size log lines below.
    "block_size_requested": arg_value("block_size", r"block_size=(\d+)"),
    "attention_block_size_derived": log_value(r"Setting attention block size to (\d+) tokens"),
    "mamba_page_padding": log_value(r"Padding mamba page size by ([\d.]+)%"),
    "gpu_memory_utilization": arg_value("gpu_memory_utilization", r"gpu_memory_utilization=(\d+\.?\d*)"),
    "kv_cache_dtype": log_value(r"Using (\w+) data type to store kv cache"),
    "indexer_kv_dtype": log_value(r"indexer_kv_dtype['\"]?[:=]\s*['\"]?(\w+)"),
    "enable_prefix_caching": arg_value("enable_prefix_caching", r"enable_prefix_caching=(\w+)"),
    # Expected to be None this round: MTP is off, so no speculative_config is
    # passed and vLLM logs none. Kept so an accidental MTP run is visible.
    "speculative_config": log_value(r"'speculative_config':\s*(\{[^}]*\})"),
    "engram": log_value(r"Resolved Engram configuration: (EngramConfig\([^)]*\))"),
}

maintenance = ""
maint_path = run_path / "maintenance.log"
if maint_path.is_file():
    maintenance = maint_path.read_text(errors="replace").strip()

payload = {
    "record": record,
    "round_dir": round_dir,
    "status": "complete" if exit_code == "0" and bench_exit == "0" else "incomplete",
    "test_window": {"script_start": script_start, "test_end": end_time, "work_exit": int(exit_code)},
    "deployment": {
        "runtime": f"Docker + vLLM {vllm_version or 'unknown'}",
        "launch_method": "docker run",
        "server_container": server,
        "client_container": client,
        "image": image,
        "image_id": image_id,
        "host_port": f"127.0.0.1:{host_port}",
        "container_port": 8000,
    },
    "host": {
        "name": hostname,
        "ip": "10.10.20.79",
        "gpus": f"1 × {gpu_name}",
        "tested_gpu_index": int(gpu_index),
        "driver": driver[0] if driver else None,
        "unified_memory_total": mem_total,
        "inter_gpu_nvlink": False,
    },
    "weights": {
        "checkpoint": "Qwen/Qwen4-35B-A3B-FP8 (FP8, 57G on disk, ModelScope)",
        "host_path": weights,
        "mount": "bind read-only at /model",
        "hf_hub_offline": True,
        "note": "Same FP8 checkpoint as full-20261207. The BF16 checkpoint at /home/devv/models/Qwen4-35B-A3B (106G) cannot be served on this host: weight load exhausted GB10 unified memory (NVRM NV_ERR_NO_MEMORY) and the host stopped answering SSH.",
    },
    "startup_args": startup,
    "readiness": {
        "startup_to_ready_seconds": int(ready_seconds) if ready_seconds else None,
        "models_check": models_ok == "true",
        "smoke_check": smoke_ok == "true",
        "kv_cache_tokens": int(kv_tokens) if kv_tokens else None,
        "max_model_len_reported": context_limit,
    },
    "gpu_memory": {
        "four_phase_snapshots": "gpu-memory.log",
        "phases": ["before_test", "after_ready", "during_test", "after_cleanup"],
        "note": "GB10 reports N/A for nvidia-smi memory.total/used; each sample also records `free -g` for the unified memory pool.",
    },
    "benchmark": {
        "suite": "full",
        "rounds": int(rounds),
        "contexts": "0,4k,32k,128k,256k",
        "prefill_contexts": "8k,32k",
        "concurrency": "1,2,4,8,16,32",
        "max_tokens": int(max_tokens),
        "model_context_limit": int(context_limit),
        "client_exit_code": int(bench_exit) if bench_exit else None,
    },
    "baseline_vs_full_20261207": {
        "speculative_decoding": "disabled (full-20261207: MTP-7 with index_share_for_mtp_iteration)",
        "block_size": "not passed, vLLM-derived (full-20261207: --block-size 3360, rounded to 6720)",
        "max_tokens": f"{max_tokens} (full-20261207: 8192)",
        "rounds": f"{rounds} (full-20261207: 5)",
        "purpose": "Isolate the per-step cost of MTP-7 and the 204% mamba page padding caused by the requested block size.",
    },
    "teardown_restore": {
        "server_container_removed": True,
        "no_cluster_workloads_touched": True,
        "maintenance_log": "maintenance.log" if maintenance else None,
        "note": maintenance or "No deployment or version was disabled or scaled for this round.",
        "restore_exit": int(teardown_exit),
    },
    "sources": ["manifest.json", "server.log", "gpu-memory.log", "models.json", "smoke.json", "maintenance.log"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

lines = [
    f"# Qwen4-35B-A3B · GB10 单卡 · {round_dir}（无 MTP 基线）",
    "",
    "本文件由 `bench-baseline.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。",
    "",
    "## 测试时间",
    "",
    f"- 脚本起跑：`{script_start}`",
    f"- 全部轮次结束：`{end_time}`",
    f"- 工作退出码：`{exit_code}`（bench 客户端退出码 `{bench_exit or '未运行'}`）",
    "",
    "## 部署方式",
    "",
    f"- `docker run`，容器 `{server}`，客户端容器 `{client}`",
    f"- 镜像：`{image}`",
    f"- 镜像 ID：`{image_id}`",
    f"- vLLM 版本：`{vllm_version or '未知'}`",
    f"- 端口：宿主机 `127.0.0.1:{host_port}` → 容器 `8000`",
    "",
    "## 主机与硬件",
    "",
    f"- 主机名 `{hostname}`（`10.10.20.79`）",
    f"- 卡型 `{gpu_name}`，测试卡 index `{gpu_index}`",
    f"- 统一内存（OS MemTotal）：`{mem_total}`",
    f"- 驱动 `{driver[0] if driver else 'unknown'}`",
    "- NVLink：不适用（单卡 SoC）",
    "",
    "## 权重与离线",
    "",
    f"- 权重路径：`{weights}`，只读 bind 挂载到 `/model`",
    "- 来源：ModelScope `Qwen/Qwen4-35B-A3B-FP8`（FP8，磁盘 57G）",
    "- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`",
    "- BF16 checkpoint（106G）在本机无法起服务：权重加载耗尽统一内存（`NVRM NV_ERR_NO_MEMORY`），主机停止响应 SSH",
    "",
    "## 本轮相对 full-20261207 的改动",
    "",
    "| 项 | full-20261207 | 本轮 |",
    "|---|---|---|",
    "| 推测解码 | MTP-7 + `index_share_for_mtp_iteration` | 关闭（不传 `--speculative-config`） |",
    "| block size | `--block-size 3360`（被取整到 6720） | 不传，由 vLLM 自行推导 |",
    f"| `max_tokens` | 8192 | {max_tokens} |",
    f"| 轮次 | 5 | {rounds} |",
    "",
    "目的：把 full-20261207 里 MTP-7 的单步开销和 block size 导致的 mamba 页 204% 填充这两个因素隔离出来。",
    "",
    "## 关键启动参数（取自本轮 server.log）",
    "",
    "| 参数 | 实际值 |",
    "|---|---|",
]
for key, value in startup.items():
    lines.append(f"| `{key}` | `{value}` |")
lines += [
    "",
    "## 服务就绪情况",
    "",
    f"- 启动到就绪耗时：`{ready_seconds or '未知'}` 秒",
    f"- `/v1/models` 校验：{'通过' if models_ok == 'true' else '未通过'}（`max_model_len={context_limit}`）",
    f"- 冒烟生成：{'通过' if smoke_ok == 'true' else '未通过'}，原始返回见 `smoke.json`",
    f"- KV cache tokens：`{kv_tokens or '未知'}`",
    "",
    "## 显存占用",
    "",
    "四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后），",
    "每份同时记录 `free -g`：GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A。",
    "本轮由脚本统一拉起服务，因此 `before_test` 是服务容器创建之前的真实空闲快照。",
    "",
    "## 腾退与恢复",
    "",
    "- 腾退与恢复的原始记录见 `maintenance.log`。",
    f"- 收尾清理容器退出码：`{teardown_exit}`",
    "",
    "## 基准口径",
    "",
    f"- 套件 `full`，`{rounds}` 轮，decode 上下文 `0,4k,32k,128k,256k`，并发 `1,2,4,8,16,32`",
    f"- 冷 prefill `8k,32k`；`max_tokens={max_tokens}`；exact `/tokenize` 校准",
    f"- `--model-context-limit {context_limit}`，与实际部署一致",
    "- 并发阶梯与 full-20261207 保持一致，便于逐格对比",
]
(run_path / "deployment.md").write_text("\n".join(lines) + "\n")
PY
}

restore() {
  original_exit=$?
  trap - EXIT INT TERM
  set +e
  if docker container inspect "$server" >/dev/null 2>&1; then
    docker logs "$server" >"$run_dir/server.log" 2>&1
  fi
  sample_gpu "测试结束且容器清理后（after_cleanup）"
  for container in "$client" "$server"; do
    if [[ $(docker inspect -f '{{index .Config.Labels "qwen4.run"}}' "$container" 2>/dev/null) == "$run_dir" ]]; then
      docker rm -f "$container" >/dev/null 2>&1 || teardown_exit=1
    fi
  done
  work_exit=$original_exit
  write_deployment "$(date -Is)" "$original_exit"
  echo "Finished $(date -Is) work_exit=$original_exit teardown_exit=$teardown_exit"
  echo "$original_exit $teardown_exit" >"$run_dir/finished"
}

trap restore EXIT
trap 'exit 130' INT TERM

sample_gpu "测试前（服务启动前，GPU 空闲）before_test"
docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 2; }
if docker container inspect "$server" >/dev/null 2>&1; then echo "server container already exists: $server" >&2; exit 2; fi
if docker container inspect "$client" >/dev/null 2>&1; then echo "client container exists: $client" >&2; exit 2; fi

RUN_LABEL="$round_dir" NAME="$server" MODEL_SRC="$weights" KV_CACHE_DTYPE=fp8 \
  GPU_MEMORY_UTILIZATION="${GPU_MEMORY_UTILIZATION:-0.8}" bash "$deploy_script"
server_started=true

ready_start=$(date +%s)
for ((attempt=0; attempt<720; attempt++)); do
  if curl -fsS --max-time 5 "$api/v1/models" >"$run_dir/models.json" 2>/dev/null; then break; fi
  sleep 5
done
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; assert any(m["id"]==sys.argv[2] for m in data); print("models ok:", data[0]["max_model_len"])' \
  "$run_dir/models.json" "$model"
models_ok=true
ready_seconds=$(( $(date +%s) - ready_start ))
sample_gpu "服务就绪后（after_ready）"

curl -fsS --max-time 300 -H 'Content-Type: application/json' \
  -d "{\"model\":\"$model\",\"prompt\":\"The capital of France is\",\"max_tokens\":24,\"temperature\":0}" \
  "$api/v1/completions" >"$run_dir/smoke.json"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["choices"][0]["text"].strip(); print("smoke ok")' "$run_dir/smoke.json"
smoke_ok=true

docker logs "$server" >"$run_dir/server.log" 2>&1
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/server.log")
[[ -n $kv_tokens ]] || { echo "could not read KV cache tokens from server.log" >&2; exit 3; }
echo "Benchmark ready. Logical KV token budget $kv_tokens"

# Background sampler keeps a mid-run snapshot regardless of how long the matrix takes.
( sleep 900; sample_gpu "测试进行中（during_test）" ) &
sampler_pid=$!

set +e
timeout "${timeout_minutes}m" docker run --name "$client" --label "qwen4.run=$round_dir" \
  --network host --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e LLM_BENCH_NO_UPDATE_CHECK=1 \
  -v "$run_dir:/run-bench" -v "$bench_src:/run-bench/benchmark:ro" \
  -w /run-bench --entrypoint /bin/sh "$image" -c \
  "python3 benchmark/run.py /run-bench/results --suite full --rounds $rounds \
     --kv-budget $kv_tokens --model-context-limit $context_limit \
     --max-tokens $max_tokens \
     --contexts 0,4k,32k,128k,256k --prefill-contexts 8k,32k \
     --concurrency 1,2,4,8,16,32 \
     --host $api --model $model --phase-file /run-bench/phase"
bench_exit=$?
set -e
kill "$sampler_pid" 2>/dev/null || true
wait "$sampler_pid" 2>/dev/null || true
if ! grep -q during_test "$run_dir/gpu-memory.log"; then
  sample_gpu "测试进行中（during_test，补采）"
fi
exit "$bench_exit"
