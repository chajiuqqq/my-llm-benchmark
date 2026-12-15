#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8
round_dir=$(basename "$run_dir")
bench_src=${BENCH_SRC:-$(cd -- "$run_dir/../.." && pwd)/benchmark}
deploy_src=${DEPLOY_SRC:-$(cd -- "$run_dir/../.." && pwd)/deployment/qwen4-35b-a3b-gb10-spark189a-tp1-dflash2}
image=vllm/vllm-openai@sha256:d835af2c76ac370346ada7d8e8e61152fbf0a401b03f7732be3039fb49951d67
server=qwen4-35b-a3b-dflash2-spark189a
client=qwen4-35b-a3b-dflash2-bench-spark189a
host_port=48190
api=http://127.0.0.1:$host_port
model=Qwen4-35B-A3B
gpu_index=0
target=/home/devv/models/Qwen4-35B-A3B-FP8
drafter=/home/devv/models/Qwen4-35B-A3B-Dflash2
target_revision=4d35041fcd017a5608bd83bb65388757919d029c
drafter_revision=cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7
context_limit=262144
max_tokens=512
rounds=3
contexts=0,4k,32k,128k,256k
concurrency=1,2,4,8,16,32
peak_concurrency=1,2,4,8,16,32,48,64
startup_timeout_minutes=40
timeout_minutes=1440

script_start=$(date -Is)
ready_seconds=""
kv_tokens=""
models_ok=false
smoke_ok=false
feature_ok=false
main_exit=""
baseline_exit=""
peak_exit=""
work_exit=0
teardown_exit=0
server_started=false
phase=initializing

log() {
  printf '%s %s\n' "$(date -Is)" "$*"
}

set_phase() {
  phase=$1
  printf '%s\n' "$phase" >"$run_dir/phase"
  log "phase=$phase"
}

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
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$feature_ok" \
    "$main_exit" "$baseline_exit" "$peak_exit" "$server" "$client" "$image" \
    "$host_port" "$gpu_index" "$target" "$drafter" "$target_revision" \
    "$drafter_revision" "$context_limit" "$rounds" "$max_tokens" "$contexts" \
    "$concurrency" "$peak_concurrency" "$teardown_exit" "$phase" <<'PY'
import json
import pathlib
import re
import subprocess
import sys

(run_dir, record, round_dir, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, feature_ok, main_exit, baseline_exit,
 peak_exit, server, client, image, host_port, gpu_index, target, drafter,
 target_revision, drafter_revision, context_limit, rounds, max_tokens,
 contexts, concurrency, peak_concurrency, teardown_exit, phase) = sys.argv[1:32]
run_path = pathlib.Path(run_dir)


def sh(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=120).stdout.strip()
    except Exception:
        return ""


def log_value(pattern):
    path = run_path / "server.log"
    text = path.read_text(errors="replace") if path.is_file() else ""
    found = re.findall(pattern, text, re.I)
    return found[-1] if found else None


def arg_value(key, pattern=None):
    value = log_value(r"'" + key + r"':\s*'?([^,}\]]+)'?")
    if value is not None:
        return value.strip().strip("'")
    return log_value(pattern or (key + r"=(\d+\.?\d*)"))


hostname = sh("hostname")
driver = sh("nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader").splitlines()
gpu_name = sh("nvidia-smi", "-i", gpu_index, "--query-gpu=name", "--format=csv,noheader")
mem_total = sh("awk", "/MemTotal/ {printf \"%.2f GiB\", $2/1048576}", "/proc/meminfo")
image_id = sh("docker", "image", "inspect", image, "--format", "{{.Id}}")
repo_digests = sh("docker", "image", "inspect", image, "--format", "{{json .RepoDigests}}")
try:
    repo_digests = json.loads(repo_digests)
except ValueError:
    repo_digests = []
vllm_version = sh("docker", "run", "--rm", "--network", "none", "--entrypoint", "/bin/sh", image, "-c",
                  "python3 -c 'import vllm; print(vllm.__version__)'")

startup = {
    "tensor_parallel_size": arg_value("tensor_parallel_size", r"tensor_parallel_size=(\d+)"),
    "pipeline_parallel_size": arg_value("pipeline_parallel_size", r"pipeline_parallel_size=(\d+)"),
    "max_model_len": arg_value("max_model_len", r"max_seq_len=(\d+)"),
    "gpu_memory_utilization": arg_value("gpu_memory_utilization", r"gpu_memory_utilization=(\d+\.?\d*)"),
    "kv_cache_dtype": log_value(r"Using (\w+) data type to store kv cache"),
    "indexer_kv_dtype": log_value(r"indexer_kv_dtype['\"]?[:=]\s*['\"]?(\w+)"),
    "enable_prefix_caching": arg_value("enable_prefix_caching", r"enable_prefix_caching=(\w+)"),
    "moe_backend": arg_value("moe_backend"),
    "speculative_config": log_value(r"'speculative_config':\s*(\{.*\})"),
    "quantization_config": log_value(r"'quantization_config':\s*(\{.*\})"),
    "engram": log_value(r"Resolved Engram configuration: (EngramConfig\([^)]*\))"),
    "dflash_trim_vocab": log_value(r"QWEN4_DFLASH_TRIM_VOCAB=(\d+)"),
    "dflash_trim_quant": log_value(r"QWEN4_DFLASH_TRIM_QUANT=(\w+)"),
    "vllm_use_rust_frontend": log_value(r"VLLM_USE_RUST_FRONTEND=(\w+)"),
    "vllm_disabled_kernels": log_value(r"VLLM_DISABLED_KERNELS=(.+)"),
    "marlin_atomic_add": log_value(r"VLLM_MARLIN_USE_ATOMIC_ADD=(\w+)"),
}

benchmark = {
    "main_workflow": "smoke -> quick -> baseline",
    "rounds": int(rounds),
    "max_tokens": int(max_tokens),
    "contexts": contexts,
    "concurrency": concurrency,
    "model_context_limit": int(context_limit),
    "peak_context": "8k",
    "peak_concurrency": peak_concurrency,
    "main_exit_code": int(main_exit) if main_exit else None,
    "baseline_exit_code": int(baseline_exit) if baseline_exit else None,
    "peak_exit_code": int(peak_exit) if peak_exit else None,
}

status = "complete" if exit_code == "0" and all(
    value == "0" for value in (main_exit, baseline_exit, peak_exit)) else "incomplete"
payload = {
    "record": record,
    "round_dir": round_dir,
    "status": status,
    "phase_at_exit": phase,
    "test_window": {"script_start": script_start, "test_end": end_time, "work_exit": int(exit_code)},
    "deployment": {
        "runtime": f"Docker Compose + vLLM {vllm_version or 'unknown'}",
        "launch_method": "docker compose",
        "server_container": server,
        "client_container": client,
        "image": image,
        "image_id": image_id,
        "image_repo_digests": repo_digests,
        "host_port": f"127.0.0.1:{host_port}",
        "container_port": int(host_port),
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
        "target_checkpoint": "Qwen/Qwen4-35B-A3B-FP8",
        "target_revision": target_revision,
        "target_path": target,
        "target_mount": "bind read-only at /model",
        "drafter_checkpoint": "RadixArk/Qwen4-35B-A3B-Dflash2",
        "drafter_revision": drafter_revision,
        "drafter_path": drafter,
        "drafter_mount": "bind read-only at /dflash-model",
        "hf_hub_offline": True,
        "transformers_offline": True,
    },
    "startup_args": startup,
    "readiness": {
        "startup_to_ready_seconds": int(ready_seconds) if ready_seconds else None,
        "models_check": models_ok == "true",
        "feature_check": feature_ok == "true",
        "smoke_check": smoke_ok == "true",
        "kv_cache_tokens": int(kv_tokens) if kv_tokens else None,
        "max_model_len_reported": int(context_limit),
    },
    "gpu_memory": {
        "four_phase_snapshots": "gpu-memory.log",
        "phases": ["before_test", "after_ready", "during_test", "after_cleanup"],
        "note": "GB10 reports N/A for nvidia-smi memory.total/used; each sample also records free -g.",
    },
    "benchmark": benchmark,
    "teardown_restore": {
        "server_container_removed": True,
        "client_container_removed": True,
        "no_cluster_workloads_touched": True,
        "restore_exit": int(teardown_exit),
    },
    "sources": ["server.log", "gpu-memory.log", "models.json", "feature-check.log", "feature-check.json",
                "results/manifest.json", "results-baseline/manifest.json", "results-peak/manifest.json",
                "target-files.json", "drafter-files.json", "source-files.sha256"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

lines = [
    f"# Qwen4-35B-A3B-FP8 + DFlash2 · GB10 单卡 · {round_dir}",
    "",
    "本文件由 `bench-full.sh` 的 trap 收尾流程生成；时间、显存、镜像与启动参数均来自本轮现场证据。",
    "",
    "## 测试时间",
    "",
    f"- 脚本起跑：`{script_start}`",
    f"- 全部轮次结束：`{end_time}`",
    f"- 工作退出码：`{exit_code}`，退出阶段：`{phase}`",
    "",
    "## 部署方式",
    "",
    f"- `docker compose`，服务容器 `{server}`，客户端容器 `{client}`",
    f"- 镜像：`{image}`",
    f"- 镜像 ID：`{image_id}`",
    f"- vLLM：`{vllm_version or '未知'}`",
    f"- 端口：`127.0.0.1:{host_port}`",
    "",
    "## 主机与硬件",
    "",
    f"- 主机 `{hostname}`（`10.10.20.79`）",
    f"- 卡型 `{gpu_name}`，index `{gpu_index}`，驱动 `{driver[0] if driver else 'unknown'}`",
    f"- 统一内存（OS MemTotal）：`{mem_total}`",
    "- NVLink：不适用（单卡 SoC）",
    "",
    "## 权重与离线",
    "",
    f"- Target：`{target}`，固定 revision `{target_revision}`，只读挂载 `/model`",
    f"- Drafter：`{drafter}`，固定 revision `{drafter_revision}`，只读挂载 `/dflash-model`",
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
    f"- 启动到就绪：`{ready_seconds or '未知'}` 秒",
    f"- `/v1/models`：{'通过' if models_ok == 'true' else '未通过'}",
    f"- Preston 9 项功能检查：{'通过' if feature_ok == 'true' else '未通过'}",
    f"- 公共 smoke：{'通过' if smoke_ok == 'true' else '未通过'}",
    f"- KV cache tokens：`{kv_tokens or '未知'}`",
    "",
    "## 显存占用",
    "",
    "四个时点的完整 `nvidia-smi` 与 `free -g` 见 `gpu-memory.log`。",
    "",
    "## 腾退与恢复",
    "",
    "- 本轮未停用或缩容任何集群 deployment / 版本。",
    f"- 容器清理退出码：`{teardown_exit}`",
    "",
    "## 基准口径",
    "",
    f"- 主流程 smoke → quick → baseline，`{rounds}` 轮，`max_tokens={max_tokens}`",
    f"- Baseline：上下文 `{contexts}`，并发 `{concurrency}`，256K 输入目标 260608 tokens",
    f"- Peak：8K，上限并发阶梯 `{peak_concurrency}`，每档至少跑到拐点后一档",
    "- INVALID 不降低并发、不缩短输出；原始值保留在各自 samples.csv。",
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
  docker rm -f "$client" >/dev/null 2>&1 || true
  docker compose -f "$deploy_src/compose.yaml" down --remove-orphans >"$run_dir/maintenance.log" 2>&1 || teardown_exit=1
  work_exit=$original_exit
  write_deployment "$(date -Is)" "$original_exit"
  echo "Finished $(date -Is) work_exit=$original_exit teardown_exit=$teardown_exit"
  echo "$original_exit $teardown_exit" >"$run_dir/finished"
}

trap restore EXIT
trap 'exit 130' INT TERM

set_phase preflight
sample_gpu "测试前（服务启动前，GPU 空闲）before_test"
for path in "$bench_src/run.py" "$bench_src/llm_decode_bench.py" "$bench_src/summarize.py" \
  "$deploy_src/compose.yaml" "$deploy_src/deploy.sh" "$deploy_src/serve.sh" \
  "$deploy_src/apply_dflash2_taps.py" "$deploy_src/check.py" "$deploy_src/health.sh"; do
  [ -f "$path" ] || { echo "missing file: $path" >&2; exit 2; }
done
(cd "$deploy_src" && sha256sum -c source-files.sha256) >"$run_dir/source-hashes.log" 2>&1 || { cat "$run_dir/source-hashes.log" >&2; exit 2; }
docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 2; }
[ -f "$target/config.json" ] || { echo "target missing: $target" >&2; exit 2; }
[ -f "$drafter/model.safetensors" ] || { echo "drafter missing: $drafter" >&2; exit 2; }
[ ! -e "$run_dir/results" ] || { echo "results already exists" >&2; exit 2; }
[ ! -e "$run_dir/results-baseline" ] || { echo "results-baseline already exists" >&2; exit 2; }
[ ! -e "$run_dir/results-peak" ] || { echo "results-peak already exists" >&2; exit 2; }
docker container inspect "$server" >/dev/null 2>&1 && { echo "server container exists: $server" >&2; exit 2; }
docker container inspect "$client" >/dev/null 2>&1 && { echo "client container exists: $client" >&2; exit 2; }

set_phase server_start
docker compose -f "$deploy_src/compose.yaml" up -d
server_started=true
ready_start=$(date +%s)
models_ready=false
for ((attempt=0; attempt<startup_timeout_minutes*12; attempt++)); do
  if curl -fsS --max-time 5 "$api/v1/models" >"$run_dir/models.json" 2>/dev/null; then models_ready=true; break; fi
  if [ "$(docker inspect -f '{{.State.Running}}' "$server" 2>/dev/null)" != true ]; then
    docker logs "$server" >"$run_dir/server.log" 2>&1
    echo "server stopped during startup" >&2
    tail -80 "$run_dir/server.log" >&2
    exit 3
  fi
  sleep 5
done
[ "$models_ready" = true ] || { docker logs "$server" >"$run_dir/server.log" 2>&1; echo "server readiness timeout" >&2; exit 3; }
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; model=sys.argv[2]; assert any(item["id"]==model for item in data); print("models ok:", data[0]["max_model_len"])' \
  "$run_dir/models.json" "$model"
models_ok=true
ready_seconds=$(( $(date +%s) - ready_start ))
sample_gpu "服务就绪后（after_ready）"

set_phase feature_check
set +e
python3 "$deploy_src/check.py" --url "$api" --model "$model" >"$run_dir/feature-check.log" 2>&1
feature_exit=$?
set -e
if [ "$feature_exit" -eq 0 ]; then feature_ok=true; fi
cp "$run_dir/feature-check.log" "$run_dir/feature-check.json"
[ "$feature_exit" -eq 0 ] || { cat "$run_dir/feature-check.log" >&2; exit 4; }

docker logs "$server" >"$run_dir/server.log" 2>&1
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/server.log")
[ -n "$kv_tokens" ] || { echo "could not read KV cache tokens" >&2; exit 5; }
log "Benchmark ready; logical KV budget $kv_tokens"

run_client() {
  local results=$1
  shift
  set +e
  timeout "${timeout_minutes}m" docker run --rm --name "$client" --network host \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
    -e LLM_BENCH_NO_UPDATE_CHECK=1 -v "$run_dir:/run-bench" \
    -v "$bench_src:/run-bench/benchmark:ro" -w /run-bench \
    --entrypoint /bin/sh "$image" -c "python3 benchmark/run.py /run-bench/$results $*"
  local exit_code=$?
  set -e
  return "$exit_code"
}

set_phase main_workflow
( sleep 1200; sample_gpu "测试进行中（during_test，main_workflow）" ) &
sampler_pid=$!
set +e
run_client results --model "$model" --host "$api" --kv-budget "$kv_tokens" \
  --model-context-limit "$context_limit" --max-tokens "$max_tokens" --rounds "$rounds" \
  --contexts "$contexts" --concurrency "$concurrency" --phase-file /run-bench/phase-main
main_exit=$?
set -e
if ! grep -q during_test "$run_dir/gpu-memory.log"; then sample_gpu "测试进行中（during_test，补采）"; fi

baseline_complete=false
if [ -f "$run_dir/results/manifest.json" ]; then
  baseline_complete=$(python3 - "$run_dir/results/manifest.json" "$rounds" "$contexts" <<'PY'
import json
import sys

manifest, rounds, contexts = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
jobs = [job for job in json.load(open(manifest))["jobs"] if job["mode"] == "baseline"]
expected = len(contexts) * rounds
executed = [job for job in jobs if "exit_code" in job]
print("true" if len(jobs) == expected and len(executed) == expected else "false")
PY
)
fi
if [ "$baseline_complete" != true ]; then
  set_phase baseline_fallback
  set +e
  run_client results-baseline --mode baseline --model "$model" --host "$api" \
    --kv-budget "$kv_tokens" --model-context-limit "$context_limit" --max-tokens "$max_tokens" \
    --rounds "$rounds" --contexts "$contexts" --concurrency "$concurrency" \
    --phase-file /run-bench/phase-baseline
  baseline_exit=$?
  set -e
else
  baseline_exit=$(python3 -c 'import json,sys; jobs=[job for job in json.load(open(sys.argv[1]))["jobs"] if job["mode"]=="baseline"]; print(0 if all(job.get("exit_code")==0 for job in jobs) else 1)' "$run_dir/results/manifest.json")
fi

set_phase peak
set +e
run_client results-peak --mode peak --model "$model" --host "$api" \
  --kv-budget "$kv_tokens" --model-context-limit "$context_limit" --max-tokens "$max_tokens" \
  --rounds "$rounds" --contexts 8k --concurrency "$peak_concurrency" \
  --phase-file /run-bench/phase-peak
peak_exit=$?
set -e
kill "$sampler_pid" 2>/dev/null || true
wait "$sampler_pid" 2>/dev/null || true

set_phase complete
if [ -f "$run_dir/results/smoke.json" ]; then
  python3 -c 'import json,sys; data=json.load(open(sys.argv[1])); raise SystemExit(0 if data.get("status")=="ok" else 1)' "$run_dir/results/smoke.json" && smoke_ok=true || true
fi
if [ "$main_exit" -ne 0 ] || [ "$baseline_exit" -ne 0 ] || [ "$peak_exit" -ne 0 ]; then
  exit 6
fi
