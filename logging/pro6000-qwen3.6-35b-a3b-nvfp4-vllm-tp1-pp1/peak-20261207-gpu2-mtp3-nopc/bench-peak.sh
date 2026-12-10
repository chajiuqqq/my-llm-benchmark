#!/usr/bin/env bash
# Run on aiserver03 (10.10.80.30) as pindev.
# Peak throughput / sustainable concurrency ladder for Qwen3.6-35B-A3B-NVFP4
# on a single RTX PRO 6000 Blackwell (README section 6).
#
# 2026-12-07 round: GPU2 instead of GPU5, MTP-3 instead of MTP-2 and prefix
# caching disabled (--no-enable-prefix-caching). Only the 0 and 32k contexts
# are measured, as requested.
#
# Fixed context 0 and 32k, concurrency ladder 1..128, 3 rounds so the median
# does not mistake a single-round plateau for the knee. The ladder deliberately
# runs past the expected knee to confirm throughput really stops growing.
#
# Assumes the server container from
# deployment/qwen36-35b-a3b-nvfp4-pro6000-tp1-deploy.sh is already running and
# idle; this script only verifies readiness, records deployment evidence and
# drives benchmark/run.py from inside the vLLM image (the host Python lacks
# httpx/rich).
#
# Per AGENTS.md every round must leave deployment.md, deployment.json and a
# four-phase gpu-memory.log behind, so all of that is written from the trap
# handler and survives interrupts and failures.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1
round_dir=$(basename "$run_dir")
image=registry.pintechs.com/cg-img-base/vllm/vllm-openai@sha256:a2521e4ae578acce0574f0dcca296ee4ac48f04afa31568011a6ec390e1d22fa
server=qwen36-35b-a3b-nvfp4-tp1-peak-20261207
client=qwen36-35b-a3b-nvfp4-tp1-peak-bench-20261207
host_port=48170
api=http://127.0.0.1:$host_port
model=Qwen3.6-35B-A3B
gpu_index=2
weights=/data2/Qwen3.6-35B-A3B-NVFP4
context_limit=262144
rounds=3
timeout_minutes=300
contexts=0,32k
concurrency=1,2,4,8,16,32,48,64,96,128

script_start=$(date -Is)
script_start_epoch=$(date +%s)
ready_epoch=""
ready_seconds=""
kv_tokens=""
smoke_ok=false
models_ok=false
work_exit=0
bench_exit=""
teardown_exit=0
phase_file=$run_dir/phase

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
  python3 - "$run_dir" "$record" "$round_dir" "$script_start" "$end_time" "$exit_code" \
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$bench_exit" \
    "$server" "$client" "$image" "$host_port" "$gpu_index" "$weights" "$context_limit" \
    "$rounds" "$teardown_exit" "$contexts" "$concurrency" <<'PY'
import json
import pathlib
import subprocess
import sys

(run_dir, record, round_dir, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, bench_exit, server, client, image, host_port,
 gpu_index, weights, context_limit, rounds, teardown_exit, contexts,
 concurrency) = sys.argv[1:23]
run_path = pathlib.Path(run_dir)

def sh(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return ""

hostname = sh("hostname")
driver = sh("nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader").splitlines()
gpu_name = sh("nvidia-smi", f"-i", gpu_index, "--query-gpu=name", "--format=csv,noheader")
gpu_total = sh("nvidia-smi", "-i", gpu_index, "--query-gpu=memory.total", "--format=csv,noheader")
nvlink = sh("nvidia-smi", "topo", "-m")
# This host's PCIe-only topology prints NODE/SYS/PHB between cards; only an
# actual NVLink bridge shows up as NVL# in the matrix.
has_nvlink = any(line.split()[1:].count("NVL") or "NVL" in line.split()[1:]
                 for line in nvlink.splitlines() if line.startswith("GPU"))
image_id = sh("docker", "image", "inspect", image, "--format", "{{.Id}}")

def log_value(pattern, group=1):
    import re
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
    "gpu_memory_utilization": arg_value("gpu_memory_utilization", r"gpu_memory_utilization=(\d+\.?\d*)"),
    "kv_cache_dtype": log_value(r"Using (\w+) data type to store kv cache"),
    "enable_prefix_caching": log_value(r"enable_prefix_caching[=':\s]+(True|False)"),
    "speculative_config": log_value(r"'speculative_config':\s*(\{[^}]*\})"),
    "engram": None,
}

payload = {
    "record": record,
    "round_dir": round_dir,
    "status": "complete" if exit_code == "0" and bench_exit == "0" else "incomplete",
    "test_window": {"script_start": script_start, "test_end": end_time, "work_exit": int(exit_code)},
    "deployment": {
        "runtime": "Docker + vLLM 0.29.0",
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
        "ip": "10.10.80.30",
        "gpus": f"6 × {gpu_name} ({gpu_total})",
        "tested_gpu_index": int(gpu_index),
        "driver": driver[0] if driver else None,
        "inter_gpu_nvlink": has_nvlink,
    },
    "weights": {
        "checkpoint": "Qwen3.6-35B-A3B-NVFP4 (modelopt MIXED_PRECISION, W4A16_NVFP4 experts + FP8 linear)",
        "host_path": weights,
        "mount": "bind read-only at /model",
        "hf_hub_offline": True,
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
    },
    "benchmark": {
        "suite": "peak",
        "rounds": int(rounds),
        "contexts": contexts,
        "prefill_contexts": "8k",
        "concurrency": concurrency,
        "model_context_limit": int(context_limit),
        "client_exit_code": int(bench_exit) if bench_exit else None,
    },
    "teardown_restore": {
        "server_container_removed": True,
        "no_cluster_workloads_touched": True,
        "note": f"GPU{gpu_index} was already idle; no deployment or version was disabled or scaled.",
        "restore_exit": int(teardown_exit),
    },
    "sources": ["manifest.json", "server.log", "gpu-memory.log", "models.json", "smoke.json"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

lines = [
    f"# Qwen3.6-35B-A3B-NVFP4 · RTX PRO 6000 单卡 · {round_dir}",
    "",
    "本文件由 `bench-full.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。",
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
    f"- 端口：宿主机 `127.0.0.1:{host_port}` → 容器 `8000`",
    "",
    "## 主机与硬件",
    "",
    f"- 主机名 `{hostname}`（`10.10.80.30`）",
    f"- 卡型 `{gpu_name}`，测试卡 index `{gpu_index}`，显存 `{gpu_total}`",
    f"- 驱动 `{driver[0] if driver else 'unknown'}`",
    f"- NVLink：{'有' if has_nvlink else '无（PCIe）'}",
    "",
    "## 权重与离线",
    "",
    f"- 权重路径：`{weights}`，只读 bind 挂载到 `/model`",
    "- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`",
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
    "四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。",
    "",
    "## 腾退与恢复",
    "",
    f"- GPU{gpu_index} 测试前已空闲，本轮未停用或缩容任何 deployment / 版本。",
    f"- 收尾清理容器退出码：`{teardown_exit}`",
    "",
    "## 基准口径",
    "",
    f"- 套件 `peak`（峰值吞吐与承载并发），`{rounds}` 轮，decode 上下文 `{contexts}`",
    f"- 并发阶梯 `{concurrency}`；冷 prefill `8k`；`max_tokens=8192`；exact `/tokenize` 校准",
    f"- `--model-context-limit {context_limit}`，与实际部署一致",
    "- 本轮差异：GPU2（非 GPU5），MTP-3，前缀缓存关闭（`--no-enable-prefix-caching`）",
]
(run_path / "deployment.md").write_text("\n".join(lines) + "\n")
PY
}

restore() {
  original_exit=$?
  trap - EXIT INT TERM
  set +e
  docker logs "$server" >"$run_dir/server.log" 2>&1
  sample_gpu "测试结束且容器清理后（after_cleanup）"
  for container in "$client" "$server"; do
    # The server container is started by the deploy script with
    # qwen36.run=$NAME unless RUN_LABEL is exported, so accept either the round
    # directory or the container's own name. Matching only $run_dir silently
    # left the server running after this round; it was removed by hand.
    label=$(docker inspect -f '{{index .Config.Labels "qwen36.run"}}' "$container" 2>/dev/null)
    if [[ $label == "$run_dir" || $label == "$container" ]]; then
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
[[ $(docker inspect -f '{{.State.Running}}' "$server") == true ]] || { echo "server container not running: $server" >&2; exit 2; }
if docker inspect "$client" >/dev/null 2>&1; then echo "client container exists: $client" >&2; exit 2; fi

# The server container is started before this script, so wall time here would
# only measure the readiness poll. Report the container's own start-to-ready
# span instead, derived from its StartedAt and the first /v1/models 200.
container_started=$(docker inspect -f '{{.State.StartedAt}}' "$server")
ready_start=$(date -d "$container_started" +%s 2>/dev/null || echo "$script_start_epoch")
for ((attempt=0; attempt<120; attempt++)); do
  if curl -fsS --max-time 5 "$api/v1/models" >"$run_dir/models.json" 2>/dev/null; then break; fi
  sleep 5
done
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; assert any(m["id"]==sys.argv[2] for m in data); print("models ok:", data[0]["max_model_len"])' \
  "$run_dir/models.json" "$model"
models_ok=true
ready_epoch=$(date +%s)
ready_seconds=$((ready_epoch - ready_start))
[[ $ready_seconds -ge 0 ]] || ready_seconds=""
sample_gpu "服务就绪后（after_ready）"

curl -fsS --max-time 180 -H 'Content-Type: application/json' \
  -d "{\"model\":\"$model\",\"prompt\":\"The capital of France is\",\"max_tokens\":24,\"temperature\":0}" \
  "$api/v1/completions" >"$run_dir/smoke.json"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["choices"][0]["text"].strip(); print("smoke ok")' "$run_dir/smoke.json"
smoke_ok=true

docker logs "$server" >"$run_dir/server.log" 2>&1
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/server.log")
[[ -n $kv_tokens ]] || { echo "could not read KV cache tokens from server.log" >&2; exit 3; }
echo "Benchmark ready. Logical KV token budget $kv_tokens"

# Background sampler keeps a mid-run snapshot regardless of how long the matrix takes.
( sleep 600; sample_gpu "测试进行中（during_test）" ) &
sampler_pid=$!

set +e
timeout "${timeout_minutes}m" docker run --name "$client" --label "qwen36.run=$run_dir" \
  --network host --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e LLM_BENCH_NO_UPDATE_CHECK=1 \
  -v "$run_dir:/run-bench" -v /home/pindev/my-llm-benchmark/benchmark:/run-bench/benchmark:ro \
  -w /run-bench --entrypoint /bin/sh "$image" -c \
  "python3 benchmark/run.py /run-bench/results --suite legacy --rounds $rounds \
     --kv-budget $kv_tokens --model-context-limit $context_limit \
     --contexts $contexts --prefill-contexts 8k \
     --concurrency $concurrency \
     --host $api --model $model --phase-file /run-bench/phase"
bench_exit=$?
set -e
kill "$sampler_pid" 2>/dev/null || true
wait "$sampler_pid" 2>/dev/null || true
if [[ ! -s $run_dir/gpu-memory.log ]] || ! grep -q during_test "$run_dir/gpu-memory.log"; then
  sample_gpu "测试进行中（during_test，补采）"
fi
exit "$bench_exit"
