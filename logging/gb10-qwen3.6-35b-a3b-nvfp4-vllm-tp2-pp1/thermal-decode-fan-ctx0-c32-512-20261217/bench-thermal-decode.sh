#!/usr/bin/env bash
# Decode-heavy dual-node GB10 thermal run. This script owns one temporary
# spark-inference/spark-vllm LWS group and always leaves it at zero replicas.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
exec 9>"$run_dir/orchestrator.lock"
flock -n 9 || exit 90
[[ ! -e "$run_dir/phase" ]] || exit 91
record=gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp2-pp1
round_dir=$(basename "$run_dir")
repo_root=$(cd -- "$run_dir/../../.." && pwd)
bench_src=${BENCH_SRC:-$repo_root/benchmark}
manifest=${MANIFEST:-$repo_root/deployment/spark-lws/vllm-lws-matrix-tp2-bt32768.yaml}
leader=spark-b4fd
worker=spark-189a
namespace=spark-inference
lws=spark-vllm
leader_pod=spark-vllm-0
worker_pod=spark-vllm-0-1
api=http://127.0.0.1:18000
model=Qwen3.6-35B-A3B
context_limit=135168
rounds=1
max_tokens=512
smoke_max_tokens=256
duration=7200
concurrency=32
contexts=0
request_timeout=800
cell_warmup_timeout=1800
timeout_minutes=${TIMEOUT_MINUTES:-180}
ready_timeout_minutes=30
cooldown_seconds=${COOLDOWN_SECONDS:-1800}
remote_root=/home/devv/spark-bench/$record/$round_dir
evidence=$run_dir/evidence
client_image=vllm/vllm-openai:latest
client_container=spark-vllm-bench-client-decode-fan

script_start=$(date -Is)
test_end=""
ready_seconds=""
kv_tokens=""
models_ok=false
smoke_ok=false
smoke_exit=""
baseline_exit=""
mode_exits=""
work_exit=0
cleanup_exit=0
deployed=false
cleaned=false
phase=initializing
sampler_pids=()
metrics_pid=""
telemetry_pid=""

log() {
  printf '%s %s\n' "$(date -Is)" "$*"
}

set_phase() {
  phase=$1
  printf '%s\n' "$phase" >"$run_dir/phase"
  log "phase=$phase"
}

note() {
  printf '# %s %s\n' "$(date -Is)" "$*" >>"$run_dir/maintenance.log"
}

remote() {
  ssh -o BatchMode=yes -o ConnectTimeout=15 "$leader" "$@"
}

kubectl_leader() {
  remote "export KUBECONFIG=\$HOME/.kube/config; kubectl -n $namespace $* 2>>$remote_root/kubectl.stderr"
}

sample_gpu() {
  local label=$1
  for node in $leader $worker; do
    {
      echo "### $(date -Is) $label · $node"
      ssh -o BatchMode=yes -o ConnectTimeout=15 "$node" \
        'nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw --format=csv
         echo "# $(date -Is) free -g (GB10 unified memory)"
         free -g'
    } >>"$run_dir/gpu-memory.log" 2>&1
  done
}

capture_logs() {
  kubectl_leader "logs $leader_pod" >"$run_dir/server.log" || true
  kubectl_leader "logs $worker_pod" >"$run_dir/server-worker.log" || true
}

wait_pods_gone() {
  local attempt remaining
  for ((attempt = 0; attempt < 120; attempt++)); do
    remaining=$(kubectl_leader "get pods --no-headers" | grep -c "spark-vllm" || true)
    if [[ ${remaining:-0} == 0 ]]; then
      return 0
    fi
    sleep 5
  done
  return 1
}

wait_ready() {
  local attempt running
  for ((attempt = 0; attempt < ready_timeout_minutes * 4; attempt++)); do
    running=$(kubectl_leader "get pods --no-headers" | grep -c "1/1.*Running" || true)
    if [[ $running == 2 ]] && remote "curl -fsS --max-time 5 $api/health -o /dev/null"; then
      return 0
    fi
    sleep 15
  done
  return 1
}

deploy_service() {
  remote "export KUBECONFIG=\$HOME/.kube/config; kubectl apply -f -" <"$manifest" >>"$run_dir/k8s-apply.log" 2>&1
  deployed=true
  wait_ready
}

scale_zero() {
  capture_logs
  kubectl_leader "scale lws $lws --replicas=0" >>"$run_dir/k8s-apply.log" 2>&1 || cleanup_exit=1
  remote "docker rm -f $client_container >/dev/null 2>&1 || true"
  wait_pods_gone || cleanup_exit=1
  deployed=false
}

start_sampler() {
  (
    sleep "$1"
    sample_gpu "测试进行中（during_test，$1 秒后采样）"
  ) &
  sampler_pids+=("$!")
}

stop_samplers() {
  local pid
  for pid in "${sampler_pids[@]:-}"; do
    [[ -n $pid ]] || continue
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  done
  sampler_pids=()
}

sample_telemetry() {
  local node=$1
  ssh -o BatchMode=yes -o ConnectTimeout=15 "$node" \
    'nvidia-smi --query-gpu=index,name,utilization.gpu,temperature.gpu,power.draw,clocks.sm,clocks_throttle_reasons.active,clocks_throttle_reasons.sw_thermal_slowdown,clocks_throttle_reasons.hw_thermal_slowdown,clocks_throttle_reasons.sw_power_cap,clocks_throttle_reasons.hw_slowdown,clocks_throttle_reasons.hw_power_brake_slowdown --format=csv,noheader,nounits' \
    >>"$run_dir/telemetry-$node.csv" 2>>"$run_dir/telemetry.stderr"
}

start_continuous_samplers() {
  (
    while true; do
      printf '%s\n' "$(date -Is)" >>"$run_dir/metrics.jsonl"
      remote "curl -fsS --max-time 4 $api/metrics" >>"$run_dir/metrics.jsonl" 2>>"$run_dir/metrics.stderr" || true
      printf '\n' >>"$run_dir/metrics.jsonl"
      sleep 5
    done
  ) &
  metrics_pid=$!
  (
    local header='timestamp,index,name,utilization.gpu,temperature.gpu,power.draw,clocks.sm,throttle.active,sw_thermal,hw_thermal,sw_power_cap,hw_slowdown,hw_power_brake'
    printf '%s\n' "$header" >"$run_dir/telemetry-$leader.csv"
    printf '%s\n' "$header" >"$run_dir/telemetry-$worker.csv"
    while true; do
      for node in $leader $worker; do
        printf '%s,' "$(date -Is)" >>"$run_dir/telemetry-$node.csv"
        sample_telemetry "$node" || true
      done
      sleep 10
    done
  ) &
  telemetry_pid=$!
}

stop_continuous_samplers() {
  kill "$metrics_pid" "$telemetry_pid" 2>/dev/null || true
  wait "$metrics_pid" "$telemetry_pid" 2>/dev/null || true
  metrics_pid=""
  telemetry_pid=""
}

run_client() {
  local mode=$1
  local results=$2
  local log_file=$3
  local mode_max_tokens=$max_tokens
  if [[ $mode == smoke ]]; then
    mode_max_tokens=$smoke_max_tokens
  fi
  local remote_log=$remote_root/$mode-run.log
  local remote_exit=$remote_root/$mode.exit
  local remote_script=$remote_root/run-$mode.sh
  local attempt
  remote "rm -f $remote_exit $remote_log $remote_script; docker rm -f $client_container >/dev/null 2>&1 || true"
  remote "cat >$remote_script" <<EOF
#!/usr/bin/env bash
cd $remote_root || exit 97
docker run --rm --name $client_container \\
  --network host --user "\$(id -u):\$(id -g)" \\
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e LLM_BENCH_NO_UPDATE_CHECK=1 \\
  -v $remote_root:/run-bench -w /run-bench --entrypoint /bin/sh $client_image -c \\
  "python3 benchmark/run.py /run-bench/$results \\
    --mode $mode --rounds $rounds --max-tokens $mode_max_tokens --duration $duration \\
    --concurrency $concurrency --warmup 15 --cell-warmup-timeout $cell_warmup_timeout \\
    --request-timeout $request_timeout --contexts $contexts --kv-budget $kv_tokens \\
    --model-context-limit $context_limit --host $api --model $model \\
    --phase-file /run-bench/phase-$mode"
echo \$? >$remote_exit
EOF
  remote "chmod +x $remote_script && setsid nohup $remote_script >$remote_log 2>&1 < /dev/null &"
  for ((attempt = 0; attempt < timeout_minutes * 2; attempt++)); do
    if [[ $(remote "cat $remote_exit 2>/dev/null || true") =~ ^[0-9]+$ ]]; then
      remote "cat $remote_log" >"$log_file" 2>&1 || true
      return "$(remote "cat $remote_exit")"
    fi
    if ((attempt % 6 == 0)); then
      log "$mode running: $(remote "cat $remote_root/phase-$mode 2>/dev/null || echo unknown")"
    fi
    sleep 30
  done
  remote "cat $remote_log" >"$log_file" 2>&1 || true
  note "$mode 客户端等待超过 ${timeout_minutes} 分钟；保留远端进程和证据"
  return 124
}

write_deployment() {
  local final_exit=$1
  export RUN_DIR="$run_dir" RECORD="$record" ROUND_DIR="$round_dir"
  export SCRIPT_START="$script_start" TEST_END="$test_end" FINAL_EXIT="$final_exit"
  export READY_SECONDS="$ready_seconds" KV_TOKENS="$kv_tokens" MODELS_OK="$models_ok"
  export SMOKE_OK="$smoke_ok" SMOKE_EXIT="$smoke_exit" BASELINE_EXIT="$baseline_exit"
  export MODE_EXITS="$mode_exits" CLEANUP_EXIT="$cleanup_exit" FINAL_PHASE="$phase"
  export LEADER="$leader" WORKER="$worker" NAMESPACE="$namespace" LWS="$lws"
  export LEADER_POD="$leader_pod" WORKER_POD="$worker_pod" API="$api" MODEL="$model"
  export CONTEXT_LIMIT="$context_limit" ROUNDS="$rounds" MAX_TOKENS="$max_tokens"
  export SMOKE_MAX_TOKENS="$smoke_max_tokens" DURATION="$duration" CONCURRENCY="$concurrency"
  export CONTEXTS="$contexts" REQUEST_TIMEOUT="$request_timeout"
  export CELL_WARMUP_TIMEOUT="$cell_warmup_timeout" REMOTE_ROOT="$remote_root"
  export MANIFEST_PATH="$manifest" CLIENT_IMAGE="$client_image"
  export CLIENT_CONTAINER="$client_container" COOLDOWN_SECONDS="$cooldown_seconds"
  python3 - <<'PY'
import hashlib
import json
import os
import pathlib
import re

root = pathlib.Path(os.environ["RUN_DIR"])
evidence = root / "evidence"


def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def last(pattern, text):
    found = re.findall(pattern, text, re.I)
    return found[-1] if found else None


server = (root / "server.log").read_text(errors="replace") if (root / "server.log").is_file() else ""
leader_pod = load(evidence / "k8s-leader-pod.json")
worker_pod = load(evidence / "k8s-worker-pod.json")
hardware = load(evidence / "hardware.json")
models = load(root / "models.json")
benchmark = load(root / "remote-run/results-baseline/baseline.json")
result = (benchmark.get("results") or [{}])[0]
leader_container = ((leader_pod.get("spec") or {}).get("containers") or [{}])[0]
leader_status = ((leader_pod.get("status") or {}).get("containerStatuses") or [{}])[0]
worker_status = ((worker_pod.get("status") or {}).get("containerStatuses") or [{}])[0]
leader_env = {item["name"]: item.get("value") for item in leader_container.get("env") or []}


def ready_time(pod):
    for condition in (pod.get("status") or {}).get("conditions") or []:
        if condition.get("type") == "Ready":
            return condition.get("lastTransitionTime")
    return None


startup = {
    "tensor_parallel_size": last(r"tensor_parallel_size[=':\s]+(\d+)", server),
    "pipeline_parallel_size": last(r"pipeline_parallel_size[=':\s]+(\d+)", server),
    "nnodes": last(r"nnodes[=':\s]+(\d+)", server),
    "max_model_len": last(r"max_model_len[=':\s]+(\d+)", server),
    "max_num_seqs": last(r"max_num_seqs[=':\s]+(\d+)", server),
    "max_num_batched_tokens": last(r"max_num_batched_tokens[=':\s]+(\d+)", server),
    "gpu_memory_utilization": last(r"gpu_memory_utilization[=':\s]+([0-9.]+)", server),
    "kv_cache_dtype": last(r"kv_cache_dtype[=':\s]+(\w+)", server),
    "enable_prefix_caching": last(r"enable_prefix_caching[=':\s]+(True|False)", server),
    "enforce_eager": last(r"enforce_eager[=':\s]+(True|False)", server),
    "speculative_config": last(r"speculative_config[=':\s]+(\w+)", server),
    "engram": last(r"Resolved Engram configuration: (EngramConfig\([^)]*\))", server),
    "parallel_mode_env": leader_env.get("PARALLEL_MODE"),
    "vllm_version": last(r"Initializing a V1 LLM engine \(v([0-9.]+)\)", server),
}
exit_codes = {}
for item in os.environ["MODE_EXITS"].split():
    if "=" in item:
        key, value = item.split("=", 1)
        exit_codes[key] = int(value)
manifest_path = pathlib.Path(os.environ["MANIFEST_PATH"])
payload = {
    "cooling": "Large external fan directed at both nodes, user reported. Ambient temperature not measured.",
    "record": os.environ["RECORD"],
    "round_dir": os.environ["ROUND_DIR"],
    "status": "complete" if os.environ["FINAL_EXIT"] == "0" and os.environ["SMOKE_OK"] == "true" else "incomplete",
    "test_window": {
        "script_start": os.environ["SCRIPT_START"],
        "test_end": os.environ["TEST_END"],
        "work_exit": int(os.environ["FINAL_EXIT"]),
    },
    "deployment": {
        "runtime": f"k3s + LeaderWorkerSet + vLLM {startup['vllm_version'] or 'unknown'}",
        "launch_method": "k8s apply; temporary LWS group; final replicas=0",
        "namespace": os.environ["NAMESPACE"],
        "lws": os.environ["LWS"],
        "leader_pod": os.environ["LEADER_POD"],
        "worker_pod": os.environ["WORKER_POD"],
        "image": leader_container.get("image"),
        "image_id_leader": leader_status.get("imageID"),
        "image_id_worker": worker_status.get("imageID"),
        "api_endpoint": os.environ["API"],
        "manifest": str(manifest_path),
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "client_container_image": os.environ["CLIENT_IMAGE"],
        "client_container": os.environ["CLIENT_CONTAINER"],
    },
    "hosts": {
        "leader": hardware.get("leader"),
        "worker": hardware.get("worker"),
        "inter_node_link": "2 x RoCE v2, no NVLink",
    },
    "weights": {
        "checkpoint": "nv-community/Qwen3.6-35B-A3B-NVFP4 (ModelScope)",
        "leader_host_path": "/opt/models/Qwen3.6-35B-A3B-NVFP4",
        "worker_host_path": "/home/devv/models/Qwen3.6-35B-A3B-NVFP4",
        "mount": "hostPath read-only at /model on both pods",
        "hf_hub_offline": leader_env.get("HF_HUB_OFFLINE") == "1",
    },
    "startup_args": startup,
    "nccl_env": {key: value for key, value in leader_env.items() if key.startswith(("NCCL_", "GLOO_"))},
    "readiness": {
        "pod_start_time": (leader_pod.get("status") or {}).get("startTime"),
        "leader_ready_time": ready_time(leader_pod),
        "worker_ready_time": ready_time(worker_pod),
        "startup_to_ready_seconds": int(os.environ["READY_SECONDS"] or 0) or None,
        "models_check": os.environ["MODELS_OK"] == "true",
        "max_model_len_reported": ((models.get("data") or [{}])[0]).get("max_model_len"),
        "smoke_check": os.environ["SMOKE_OK"] == "true",
        "kv_cache_tokens": int(os.environ["KV_TOKENS"] or 0) or None,
    },
    "gpu_memory": {
        "four_phase_snapshots": "gpu-memory.log",
        "phases": ["before_test", "after_ready", "during_test", "after_cleanup"],
        "nodes_sampled": [os.environ["LEADER"], os.environ["WORKER"]],
    },
    "benchmark": {
        "modes": ["smoke", "baseline"],
        "client_host": os.environ["LEADER"],
        "client_path": os.environ["REMOTE_ROOT"],
        "rounds": int(os.environ["ROUNDS"]),
        "max_tokens": int(os.environ["MAX_TOKENS"]),
        "smoke_max_tokens": int(os.environ["SMOKE_MAX_TOKENS"]),
        "concurrency": [int(os.environ["CONCURRENCY"])],
        "contexts": [os.environ["CONTEXTS"]],
        "kv_budget": int(os.environ["KV_TOKENS"] or 0) or None,
        "model_context_limit": int(os.environ["CONTEXT_LIMIT"]),
        "cell_warmup_timeout_seconds": int(os.environ["CELL_WARMUP_TIMEOUT"]),
        "request_timeout_seconds": int(os.environ["REQUEST_TIMEOUT"]),
        "duration_seconds": int(os.environ["DURATION"]),
        "cooldown_seconds": int(os.environ["COOLDOWN_SECONDS"]),
        "mode_exit_codes": exit_codes,
        "result": {
            "measurement_seconds": result.get("measurement_seconds"),
            "aggregate_tps": result.get("aggregate_tps"),
            "effective_concurrency": result.get("effective_concurrency"),
            "avg_queue_reqs": result.get("avg_queue_reqs"),
            "capacity_limited": result.get("capacity_limited"),
            "underfilled": result.get("underfilled"),
            "warmup_timed_out": result.get("warmup_timed_out"),
            "num_errors": result.get("num_errors"),
        },
        "results": ["remote-run/results-smoke/", "remote-run/results-baseline/baseline.json"],
    },
    "teardown_restore": {
        "workloads_disabled_or_scaled": ["LeaderWorkerSet spark-inference/spark-vllm scaled to 0"],
        "service_restored": False,
        "cleanup_exit": int(os.environ["CLEANUP_EXIT"]),
        "note": "No inference service is restored. The LWS object remains at zero replicas.",
    },
    "sources": [
        "server.log", "server-worker.log", "gpu-memory.log", "models.json", "maintenance.log",
        "k8s-apply.log", "manifest.sha256", "evidence/k8s-leader-pod.json",
        "evidence/k8s-worker-pod.json", "evidence/hardware.json",
        "remote-run/results-smoke/smoke.json", "remote-run/results-baseline/baseline.json",
    ],
}
(root / "deployment.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
lines = [
    f"# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP2/PP1 · {os.environ['ROUND_DIR']}",
    "",
    "本文件由本轮独立脚本的 trap 收尾流程自动生成；原始日志与 JSON 未改写。",
    "",
    "## 测试时间",
    "",
    f"- 脚本起跑：`{os.environ['SCRIPT_START']}`",
    f"- 全部流程结束：`{os.environ['TEST_END']}`",
    f"- 工作退出码：`{os.environ['FINAL_EXIT']}`；结束阶段：`{os.environ['FINAL_PHASE']}`",
    "",
    "## 部署与硬件",
    "",
    f"- k3s + LWS `{os.environ['NAMESPACE']}/{os.environ['LWS']}`；Leader `{os.environ['LEADER_POD']}`，Worker `{os.environ['WORKER_POD']}`",
    f"- 镜像：`{leader_container.get('image')}`；Leader digest `{leader_status.get('imageID')}`；Worker digest `{worker_status.get('imageID')}`",
    f"- API：`{os.environ['API']}`；清单 `{manifest_path}`；SHA-256 `{payload['deployment']['manifest_sha256']}`",
    f"- Leader：`{hardware.get('leader')}`",
    f"- Worker：`{hardware.get('worker')}`",
    "- 节点间互联：2 × RoCE v2，无 NVLink。",
    "",
    "## 权重、离线与启动参数",
    "",
    "- Leader 权重 `/opt/models/Qwen3.6-35B-A3B-NVFP4`；Worker 权重 `/home/devv/models/Qwen3.6-35B-A3B-NVFP4`；均只读挂载 `/model`。",
    f"- `HF_HUB_OFFLINE={leader_env.get('HF_HUB_OFFLINE')}`",
]
for key, value in startup.items():
    lines.append(f"- `{key}`：`{value}`")
lines += [
    "",
    "## 服务就绪",
    "",
    f"- 启动到就绪：`{os.environ['READY_SECONDS'] or '未知'}` 秒",
    f"- `/v1/models`：`{payload['readiness']['models_check']}`，`max_model_len={payload['readiness']['max_model_len_reported']}`",
    f"- smoke：`{payload['readiness']['smoke_check']}`；KV cache：`{payload['readiness']['kv_cache_tokens']}` tokens",
    "",
    "## 基准口径",
    "",
    f"- `ctx=0`、C32、1 轮、7200 秒、`max_tokens=512`、warmup 15 秒、cell warmup timeout 1800 秒、request timeout 800 秒。",
    f"- 模式退出码：`{exit_codes}`；baseline 原始结果：`remote-run/results-baseline/baseline.json`。",
    f"- 客户端结果：`{payload['benchmark']['result']}`",
    "- smoke 以 `smoke.json.status` 判定；run.py 随后因无 decode 结果调用 summarize 返回 1，该退出码保留但不判 smoke 失败。",
    "",
    "## 显存与清理",
    "",
    "- 四时点双节点完整采样见 `gpu-memory.log`：before_test、after_ready、during_test、after_cleanup。",
    f"- 清理退出码：`{os.environ['CLEANUP_EXIT']}`；LWS 保持 0 副本，未恢复任何推理服务。",
    f"- 清理后冷却观察：`{os.environ['COOLDOWN_SECONDS']}` 秒。",
]
(root / "deployment.md").write_text("\n".join(lines) + "\n")
PY
}

finish() {
  local original_exit=$?
  trap - EXIT INT TERM
  set +e
  stop_samplers
  if [[ $cleaned != true && $deployed == true ]]; then
    note "trap 收尾：确保测试客户端与 LWS 缩容到 0"
    scale_zero
    cleaned=true
    sample_gpu "测试结束且容器清理后（after_cleanup）"
  fi
  stop_continuous_samplers
  rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null 2>&1 || true
  test_end=$(date -Is)
  write_deployment "$original_exit"
  echo "Finished $test_end work_exit=$original_exit cleanup_exit=$cleanup_exit"
  echo "$original_exit $cleanup_exit" >"$run_dir/finished"
}

trap finish EXIT
trap 'exit 130' INT TERM

mkdir -p "$evidence" "$run_dir/remote-run"
remote "mkdir -p $remote_root"
sha256sum "$manifest" >"$run_dir/manifest.sha256"
: >"$run_dir/maintenance.log"
: >"$run_dir/gpu-memory.log"
: >"$run_dir/k8s-apply.log"

set_phase preflight
for node in $leader $worker; do
  ssh -o BatchMode=yes -o ConnectTimeout=15 "$node" \
    'test "$(systemctl is-active netdata)" = active; nvidia-smi >/dev/null; hostname; date -Is'
done
replicas=$(kubectl_leader "get lws $lws -o jsonpath='{.spec.replicas}'")
[[ $replicas == 0 ]] || { note "预检失败：LWS replicas=$replicas，不是 0"; exit 20; }
if [[ $(kubectl_leader "get pods --no-headers" | grep -c "spark-vllm" || true) != 0 ]]; then
  note "预检失败：存在 spark-vllm Pod"
  exit 21
fi
if remote "docker ps --format '{{.Names}}' | grep -qx '$client_container'"; then
  note "预检失败：测试客户端容器已存在"
  exit 22
fi
remote "docker image inspect $client_image >/dev/null"
python3 - "$manifest" <<'PY'
import pathlib
import sys
text = pathlib.Path(sys.argv[1]).read_text()
required = ["PARALLEL_MODE, value: tp2", "--max-model-len 135168",
            "--max-num-batched-tokens 32768", "--no-enable-prefix-caching",
            "--max-num-seqs 32", "--gpu-memory-utilization 0.55"]
missing = [item for item in required if item not in text]
if missing:
    raise SystemExit("manifest mismatch: " + ", ".join(missing))
PY
note "外置大风扇直吹两机（用户报告），室温未独立测量。只执行 smoke 和一轮 Decode，不执行 Quick，不恢复服务。"
note "预检通过：两机空载、Netdata 在线、LWS 0 副本、无测试客户端、清单参数匹配"
start_continuous_samplers
sample_gpu "测试前（零副本、服务启动前）before_test"

set_phase deploy
note "部署本轮临时 LWS；仅操作 spark-inference/spark-vllm"
deploy_service "$manifest"
note "部署完成：两个 Pod Ready，/health 200"
kubectl_leader "get lws $lws -o yaml" >"$evidence/k8s-lws.yaml"
kubectl_leader "get pod $leader_pod -o json" >"$evidence/k8s-leader-pod.json"
kubectl_leader "get pod $worker_pod -o json" >"$evidence/k8s-worker-pod.json"
kubectl_leader "get pods -o wide" >"$evidence/k8s-pods.txt"

python3 - "$leader" "$worker" "$evidence/hardware.json" <<'PY'
import json
import subprocess
import sys

leader, worker, output = sys.argv[1:4]
probe = ("hostname; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader; "
         "nvidia-smi --query-gpu=name --format=csv,noheader | wc -l; "
         "awk '/MemTotal/ {printf \"%.2f GiB\", $2/1048576}' /proc/meminfo")
addresses = {"spark-b4fd": "10.10.20.56", "spark-189a": "10.10.20.79"}
payload = {}
for role, node in (("leader", leader), ("worker", worker)):
    result = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", node, probe],
                            capture_output=True, text=True, timeout=60, check=True)
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    gpu = next(line for line in lines if "NVIDIA" in line)
    counts = [line for line in lines if line.isdigit()]
    payload[role] = {
        "hostname": lines[0], "ip": addresses.get(lines[0]),
        "gpu_name": gpu.split(",")[0], "driver": gpu.split(",")[1].strip(),
        "gpu_count": int(counts[-1]),
        "mem_total": next(line for line in lines if line.endswith("GiB")),
    }
with open(output, "w") as handle:
    json.dump(payload, handle, ensure_ascii=False, indent=2)
    handle.write("\n")
PY

remote "curl -fsS --max-time 10 $api/v1/models" >"$run_dir/models.json"
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; assert any(m["id"]==sys.argv[2] and m["max_model_len"]==135168 for m in data)' \
  "$run_dir/models.json" "$model"
models_ok=true
capture_logs
ready_seconds=$(python3 - "$evidence/k8s-leader-pod.json" <<'PY'
import datetime as dt
import json
import sys

pod = json.load(open(sys.argv[1]))
start = dt.datetime.fromisoformat(pod["status"]["startTime"].replace("Z", "+00:00"))
ready = next(item["lastTransitionTime"] for item in pod["status"]["conditions"] if item["type"] == "Ready")
print(int((dt.datetime.fromisoformat(ready.replace("Z", "+00:00")) - start).total_seconds()))
PY
)
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/server.log")
[[ -n $kv_tokens ]] || { note "无法从 server.log 读取 KV cache tokens"; exit 3; }
note "服务就绪：ready_seconds=$ready_seconds kv_tokens=$kv_tokens"
sample_gpu "服务就绪后（after_ready）"

set_phase sync_client
rsync -az -e "ssh -o BatchMode=yes" "$bench_src/" "$leader:$remote_root/benchmark/"
(cd "$bench_src" && sha256sum run.py summarize.py llm_decode_bench.py) >"$run_dir/source-hashes.log"
remote "cd $remote_root/benchmark && sha256sum -c -" <"$run_dir/source-hashes.log" >/dev/null

set_phase smoke
start_sampler 20
mode_exit=0
run_client smoke results-smoke "$run_dir/smoke-run.log" || mode_exit=$?
smoke_exit=$mode_exit
mode_exits="$mode_exits smoke=$mode_exit"
rsync -az -e "ssh -o BatchMode=yes" "$leader:$remote_root/results-smoke" "$run_dir/remote-run/" >/dev/null 2>&1 || true
smoke_status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$run_dir/remote-run/results-smoke/smoke.json" 2>/dev/null || echo missing)
if [[ $smoke_status == ok ]]; then
  smoke_ok=true
  note "smoke 通过；run.py 退出码 $smoke_exit（无 decode 汇总导致 1 时不视为失败）"
else
  note "smoke 失败：status=$smoke_status；不启动 baseline"
  exit 4
fi

set_phase baseline
start_sampler 600
mode_exit=0
run_client baseline results-baseline "$run_dir/baseline-run.log" || mode_exit=$?
baseline_exit=$mode_exit
mode_exits="$mode_exits baseline=$mode_exit"
stop_samplers
rsync -az -e "ssh -o BatchMode=yes" "$leader:$remote_root/results-baseline" "$run_dir/remote-run/" >/dev/null 2>&1 || true
if [[ ! -s $run_dir/remote-run/results-baseline/baseline.json ]]; then
  note "baseline 未生成结果 JSON；保留全部失败证据"
  work_exit=5
elif ((mode_exit != 0)); then
  note "baseline 原始退出码 $mode_exit；结果已生成，按原始有效性保留"
  work_exit=$mode_exit
fi
if ! grep -q during_test "$run_dir/gpu-memory.log"; then
  sample_gpu "测试进行中（during_test，补采）"
fi
note "baseline 客户端结束：$(date -Is)，退出码 $baseline_exit"

set_phase cleanup
scale_zero
cleaned=true
sample_gpu "测试结束且容器清理后（after_cleanup）"
note "清理完成：LWS 0 副本，cleanup_exit=$cleanup_exit"

set_phase cooldown
note "清理后冷却观察 ${cooldown_seconds} 秒；不加载模型、不恢复服务"
for ((elapsed = 0; elapsed < cooldown_seconds; elapsed += 60)); do
  log "cooldown ${elapsed}/${cooldown_seconds}s"
  sleep 60
done
note "冷却观察结束：$(date -Is)"
set_phase done
exit "$work_exit"
