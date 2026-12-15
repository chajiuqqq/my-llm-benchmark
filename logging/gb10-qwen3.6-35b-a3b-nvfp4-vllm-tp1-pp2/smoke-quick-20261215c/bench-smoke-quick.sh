#!/usr/bin/env bash
# Run from the repo checkout that holds this record directory.
#
# Smoke + Quick for the two-node Spark LWS deployment (Qwen3.6-35B-A3B-NVFP4,
# TP1 / PP2). This round owns the whole lifecycle so that the four GPU memory
# phases required by AGENTS.md are real: teardown, deploy from
# deployment/spark-lws/vllm-lws.yaml, smoke + quick, cleanup, restore.
#
# The API only listens on the leader's loopback (spark-b4fd 127.0.0.1:18000), so
# the public benchmark client is copied to the leader and driven there over
# SSH; sampling, evidence capture and artifact collection run locally against
# both nodes. Every artifact is written from the trap handler, so interrupts
# and failures still leave deployment.md, deployment.json and gpu-memory.log
# behind and still restore the service.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2
round_dir=$(basename "$run_dir")
# run_dir is logging/<record>/<round>, so the repo root is three levels up.
repo_root=$(cd -- "$run_dir/../../.." && pwd)
bench_src=${BENCH_SRC:-$repo_root/benchmark}
manifest=${MANIFEST:-$repo_root/deployment/spark-lws/vllm-lws.yaml}
leader=spark-b4fd
worker=spark-189a
namespace=spark-inference
lws=spark-vllm
leader_pod=spark-vllm-0
worker_pod=spark-vllm-0-1
api=http://127.0.0.1:18000
model=Qwen3.6-35B-A3B
context_limit=8192
rounds=3
max_tokens=512
remote_root=/home/devv/spark-bench/$record/$round_dir
evidence=$run_dir/evidence
timeout_minutes=90
ready_timeout_minutes=25

script_start=$(date -Is)
ready_seconds=""
kv_tokens=""
models_ok=false
smoke_ok=false
smoke_exit=""
quick_exit=""
work_exit=0
teardown_exit=0
restore_exit=0
deployed=false
cleaned=false
sampler_pids=()
phase=initializing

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

# k3s writes a "permission denied" warning for /etc/rancher/k3s/config.yaml to
# stderr on every kubectl call, so stdout and stderr are captured separately
# and only stdout is parsed as JSON or YAML.
kubectl_leader() {
  remote "export KUBECONFIG=\$HOME/.kube/config; kubectl -n $namespace $* 2>>$remote_root/kubectl.stderr"
}

# GB10 is a unified-memory SoC: nvidia-smi reports N/A for memory.total/used,
# so free -g is recorded next to every sample. Both nodes hold model weights
# and KV cache, so both are sampled at each of the four phases.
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
  remote "export KUBECONFIG=\$HOME/.kube/config; kubectl apply -f -" <"$manifest" >"$run_dir/k8s-apply.log" 2>&1
  deployed=true
  wait_ready
}

teardown_service() {
  capture_logs
  kubectl_leader "delete lws $lws --wait=true" >>"$run_dir/k8s-apply.log" 2>&1 || teardown_exit=1
  wait_pods_gone || teardown_exit=1
  deployed=false
}

start_sampler() {
  delayed_sample "$1" &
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

write_deployment() {
  local end_time=$1
  local exit_code=$2
  python3 - "$run_dir" "$record" "$round_dir" "$script_start" "$end_time" "$exit_code" \
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$smoke_exit" "$quick_exit" \
    "$leader" "$worker" "$namespace" "$lws" "$leader_pod" "$worker_pod" "$api" "$model" \
    "$context_limit" "$rounds" "$max_tokens" "$teardown_exit" "$restore_exit" "$phase" \
    "$remote_root" "$manifest" <<'PY'
import json
import pathlib
import re
import sys

(run_dir, record, round_dir, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, smoke_exit, quick_exit, leader, worker,
 namespace, lws, leader_pod, worker_pod, api, model, context_limit, rounds,
 max_tokens, teardown_exit, restore_exit, phase, remote_root, manifest) = sys.argv[1:29]
run_path = pathlib.Path(run_dir)
evidence = run_path / "evidence"


def load_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def log_value(text, pattern):
    found = re.findall(pattern, text, re.I)
    return found[-1] if found else None


def arg_value(text, key, pattern=None):
    value = log_value(text, r"'" + key + r"':\s*'?([^,}\]]+)'?")
    if value is not None:
        return value.strip().strip("'")
    return log_value(text, pattern or (key + r"=(\d+\.?\d*)"))


server_text = (run_path / "server.log").read_text(errors="replace") if (run_path / "server.log").is_file() else ""
leader_pod_json = load_json(evidence / "k8s-leader-pod.json")
worker_pod_json = load_json(evidence / "k8s-worker-pod.json")
hardware = load_json(evidence / "hardware.json")
models = load_json(run_path / "models.json")
model_entry = (models.get("data") or [{}])[0]


def container(pod):
    return ((pod.get("spec") or {}).get("containers") or [{}])[0]


def status(pod):
    return ((pod.get("status") or {}).get("containerStatuses") or [{}])[0]


def ready_time(pod):
    for condition in (pod.get("status") or {}).get("conditions") or []:
        if condition.get("type") == "Ready":
            return condition.get("lastTransitionTime")
    return None


leader_env = {item["name"]: item.get("value") for item in container(leader_pod_json).get("env") or []}

startup = {
    "tensor_parallel_size": arg_value(server_text, "tensor_parallel_size", r"tensor_parallel_size=(\d+)"),
    "pipeline_parallel_size": arg_value(server_text, "pipeline_parallel_size", r"pipeline_parallel_size=(\d+)"),
    "nnodes": arg_value(server_text, "nnodes", r"nnodes=(\d+)"),
    "distributed_executor_backend": arg_value(server_text, "distributed_executor_backend"),
    "max_model_len": arg_value(server_text, "max_model_len", r"max_seq_len=(\d+)"),
    "max_num_seqs": arg_value(server_text, "max_num_seqs", r"max_num_seqs=(\d+)"),
    "max_num_batched_tokens": arg_value(server_text, "max_num_batched_tokens", r"max_num_batched_tokens=(\d+)"),
    "gpu_memory_utilization": arg_value(server_text, "gpu_memory_utilization", r"gpu_memory_utilization=(\d+\.?\d*)"),
    "kv_cache_dtype": log_value(server_text, r"Using (\w+) data type to store kv cache")
                       or log_value(server_text, r"kv_cache_dtype=(\w+)"),
    "enable_prefix_caching": arg_value(server_text, "enable_prefix_caching", r"enable_prefix_caching=(\w+)"),
    "enforce_eager": arg_value(server_text, "enforce_eager", r"enforce_eager=(\w+)"),
    "enable_auto_tool_choice": arg_value(server_text, "enable_auto_tool_choice", r"enable_auto_tool_choice=(\w+)"),
    "tool_call_parser": arg_value(server_text, "tool_call_parser"),
    "speculative_config": log_value(server_text, r"'speculative_config':\s*(\{[^}]*\})"),
    "engram": log_value(server_text, r"Resolved Engram configuration: (EngramConfig\([^)]*\))"),
    "parallel_mode_env": leader_env.get("PARALLEL_MODE"),
    "vllm_version": log_value(server_text, r"Initializing a V1 LLM engine \(v([\d.]+)\)"),
}

payload = {
    "record": record,
    "round_dir": round_dir,
    "status": "complete" if exit_code == "0" and smoke_ok == "true" and quick_exit == "0" else "incomplete",
    "test_window": {"script_start": script_start, "test_end": end_time, "work_exit": int(exit_code)},
    "deployment": {
        "runtime": f"k3s + LeaderWorkerSet + vLLM {startup['vllm_version'] or 'unknown'}",
        "launch_method": "k8s (kubectl apply of the in-repo LWS manifest, size 2)",
        "namespace": namespace,
        "lws": lws,
        "leader_pod": leader_pod,
        "worker_pod": worker_pod,
        "image": container(leader_pod_json).get("image"),
        "image_id_leader": status(leader_pod_json).get("imageID"),
        "image_id_worker": status(worker_pod_json).get("imageID"),
        "api_endpoint": f"{api} (leader loopback only; hostNetwork, --host 127.0.0.1 --port 18000)",
        "manifest": manifest,
        "manifest_sha256": (run_path / "manifest.sha256").read_text().split()[0]
                           if (run_path / "manifest.sha256").is_file() else None,
    },
    "hosts": {
        "leader": hardware.get("leader"),
        "worker": hardware.get("worker"),
        "inter_node_link": "2 × RoCE v2 (rdma/roce_gdr + rdma/roce_rail1), no NVLink",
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
        "pod_start_time": (leader_pod_json.get("status") or {}).get("startTime"),
        "leader_ready_time": ready_time(leader_pod_json),
        "worker_ready_time": ready_time(worker_pod_json),
        "startup_to_ready_seconds": int(ready_seconds) if ready_seconds else None,
        "models_check": models_ok == "true",
        "max_model_len_reported": model_entry.get("max_model_len"),
        "smoke_check": smoke_ok == "true",
        "kv_cache_tokens": int(kv_tokens) if kv_tokens else None,
        "kv_cache_note": "Shared logical KV tokens reported once by the leader EngineCore for the PP2 group.",
    },
    "gpu_memory": {
        "four_phase_snapshots": "gpu-memory.log",
        "phases": ["before_test", "after_ready", "during_test", "after_cleanup"],
        "nodes_sampled": [leader, worker],
        "note": "GB10 reports N/A for nvidia-smi memory.total/used; free -g is recorded with every sample. "
                "before_test is taken after the previous LWS group was deleted and before this round's "
                "deployment; after_cleanup is taken after this round's group was deleted again.",
    },
    "benchmark": {
        "modes": ["smoke", "quick"],
        "client_host": leader,
        "client_path": remote_root,
        "rounds": int(rounds),
        "max_tokens": int(max_tokens),
        "kv_budget": int(kv_tokens) if kv_tokens else None,
        "model_context_limit": int(context_limit),
        "smoke_exit_code": int(smoke_exit) if smoke_exit else None,
        "quick_exit_code": int(quick_exit) if quick_exit else None,
        "results": ["remote-run/results-smoke/", "remote-run/results-quick/"],
    },
    "teardown_restore": {
        "workloads_disabled_or_scaled": [f"LeaderWorkerSet {namespace}/{lws} (deleted, then re-applied)"],
        "note": "The LWS group is deleted before the round, re-applied from the in-repo manifest, deleted "
                "again after the measurements and re-applied once more so the service is left running.",
        "teardown_exit": int(teardown_exit),
        "restore_exit": int(restore_exit),
    },
    "sources": ["server.log", "server-worker.log", "gpu-memory.log", "models.json", "maintenance.log",
                "k8s-apply.log", "manifest.sha256", "evidence/k8s-leader-pod.json",
                "evidence/k8s-worker-pod.json", "evidence/hardware.json",
                "remote-run/results-smoke/smoke.json", "remote-run/results-quick/summary.md"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

lines = [
    f"# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP1/PP2 · {round_dir}",
    "",
    "本文件由 `bench-smoke-quick.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。",
    "",
    "## 测试时间",
    "",
    f"- 脚本起跑：`{script_start}`",
    f"- 全部轮次结束：`{end_time}`",
    f"- 工作退出码：`{exit_code}`（smoke `{smoke_exit or '未运行'}`，quick `{quick_exit or '未运行'}`）",
    f"- 结束阶段：`{phase}`",
    "",
    "## 部署方式",
    "",
    f"- k8s（k3s）+ LeaderWorkerSet `{lws}`，namespace `{namespace}`，size 2，LeaderCreated",
    f"- Pod：`{leader_pod}`（Leader，spark-b4fd）、`{worker_pod}`（Worker，spark-189a）",
    f"- 镜像：`{container(leader_pod_json).get('image')}`",
    f"- 镜像 digest（Leader）：`{status(leader_pod_json).get('imageID')}`",
    f"- 镜像 digest（Worker）：`{status(worker_pod_json).get('imageID')}`",
    f"- API：`{api}`，仅 Leader 本机回环（hostNetwork，`--host 127.0.0.1 --port 18000`）",
    f"- 清单：`{manifest}`（SHA-256 `{payload['deployment']['manifest_sha256']}`）",
    "",
    "## 主机与硬件",
    "",
]
for role in ("leader", "worker"):
    info = hardware.get(role) or {}
    lines.append(f"- {role}：`{info.get('hostname')}`（`{info.get('ip')}`），"
                 f"`{info.get('gpu_name')}` × {info.get('gpu_count')}，驱动 `{info.get('driver')}`，"
                 f"OS MemTotal `{info.get('mem_total')}`")
lines += [
    "- 节点间互联：2 × RoCE v2（`rdma/roce_gdr` + `rdma/roce_rail1`），无 NVLink",
    "- 两台节点驱动版本不同，跨节点数据不能归因给单一变量。",
    "",
    "## 权重与离线",
    "",
    "- Leader 权重：`/opt/models/Qwen3.6-35B-A3B-NVFP4`",
    "- Worker 权重：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`",
    "- 两端均 hostPath 只读挂载到 `/model`",
    f"- `HF_HUB_OFFLINE={leader_env.get('HF_HUB_OFFLINE')}`",
    "",
    "## 关键启动参数（取自本轮 server.log 与 Pod spec）",
    "",
    "| 参数 | 实际值 |",
    "|---|---|",
]
for key, value in startup.items():
    lines.append(f"| `{key}` | `{value}` |")
lines += [
    "",
    "NCCL / Gloo 环境变量（Leader Pod spec）：",
    "",
    "| 变量 | 值 |",
    "|---|---|",
]
for key, value in sorted(payload["nccl_env"].items()):
    lines.append(f"| `{key}` | `{value}` |")
lines += [
    "",
    "## 服务就绪情况",
    "",
    f"- Pod 启动时间：`{(leader_pod_json.get('status') or {}).get('startTime')}`",
    f"- Leader Ready：`{ready_time(leader_pod_json)}`；Worker Ready：`{ready_time(worker_pod_json)}`",
    f"- 启动到 Leader Ready 耗时：`{ready_seconds or '未知'}` 秒",
    f"- `/v1/models` 校验：{'通过' if models_ok == 'true' else '未通过'}"
    f"（`max_model_len={model_entry.get('max_model_len')}`）",
    f"- smoke：{'通过' if smoke_ok == 'true' else '未通过'}，原始返回见 `remote-run/results-smoke/smoke.json`",
    f"- KV cache tokens：`{kv_tokens or '未知'}`（Leader EngineCore 报告的 PP2 组共享逻辑 KV tokens）",
    "",
    "## 显存占用",
    "",
    "四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`，每个时点同时采样 spark-b4fd 与 spark-189a：",
    "",
    "- `before_test`：删除上一组 LWS 之后、本轮部署之前；",
    "- `after_ready`：本轮服务就绪之后；",
    "- `during_test`：smoke / quick 运行期间；",
    "- `after_cleanup`：本轮 LWS 删除之后、恢复部署之前。",
    "",
    "GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A，"
    "因此每份采样附带 `free -g`；实际占用以 `server.log` 的 KV 池为准。",
    "",
    "## 腾退与恢复",
    "",
    f"- 本轮停用并删除 `{namespace}/{lws}`（含 Leader 与 Worker 两个 Pod），部署与清理均记录在 `k8s-apply.log`。",
    "- 测量结束后再次删除该组，随后按同一清单重新部署，**服务保持运行**供后续轮次使用。",
    f"- 清理退出码：`{teardown_exit}`；恢复退出码：`{restore_exit}`",
    "- 集群常驻组件（NVIDIA Device Plugin、RDMA Shared Device Plugin、LWS 控制器）本轮未改动。",
    "",
    "## 基准口径",
    "",
    f"- 模式 `smoke` + `quick`，quick `{rounds}` 轮，`max_tokens={max_tokens}`",
    f"- `--kv-budget {kv_tokens or '未知'}`，`--model-context-limit {context_limit}`（与实际部署一致）",
    f"- 客户端运行在 `{leader}`（`{remote_root}`），直连 Leader 回环，不经过 VPN",
    "- smoke 的判定取 `results-smoke/smoke.json` 的 `status`：smoke 无 decode 格子，"
    "`summarize.py` 会以 `no decode results found` 退出，编排器退出码不反映 smoke 结果。",
    "- 本轮未跑 baseline / peak：服务上下文上限 8192、`max_num_seqs=2`，"
    "默认 baseline 矩阵（0/4K/32K/128K × C1–C32）无法在该配置下成立。",
]
(run_path / "deployment.md").write_text("\n".join(lines) + "\n")
PY
}

restore() {
  original_exit=$?
  trap - EXIT INT TERM
  set +e
  stop_samplers
  if [[ $cleaned != true && $deployed == true ]]; then
    note "trap 收尾：本轮未走到清理阶段，删除 LWS 并补采 after_cleanup"
    teardown_service
    cleaned=true
    sample_gpu "测试结束且容器清理后（after_cleanup）"
  elif [[ $cleaned != true ]]; then
    note "trap 收尾：本轮未部署服务，无 LWS 需要清理，也没有 after_cleanup 采样"
  fi
  if ! wait_ready 2>/dev/null; then
    note "恢复：服务未处于就绪状态，重新 apply 清单"
    deploy_service || restore_exit=1
    wait_ready || restore_exit=1
  fi
  note "恢复：LWS 组 $lws 处于就绪状态，restore_exit=$restore_exit"
  rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null 2>&1 || true
  work_exit=$original_exit
  write_deployment "$(date -Is)" "$original_exit"
  echo "Finished $(date -Is) work_exit=$original_exit teardown_exit=$teardown_exit restore_exit=$restore_exit"
  echo "$original_exit $teardown_exit $restore_exit" >"$run_dir/finished"
}

trap restore EXIT
trap 'exit 130' INT TERM

mkdir -p "$evidence" "$run_dir/remote-run"
remote "mkdir -p $remote_root"
sha256sum "$manifest" >"$run_dir/manifest.sha256"
: >"$run_dir/maintenance.log"

set_phase teardown
for node in $leader $worker; do
  ssh -o BatchMode=yes -o ConnectTimeout=15 "$node" hostname >/dev/null
done
note "腾退：删除 $namespace/$lws，准备按仓库内清单重新部署"
teardown_service
note "腾退完成：teardown_exit=$teardown_exit"
sample_gpu "测试前（腾退后、服务启动前）before_test"

set_phase deploy
note "部署：apply $manifest"
deploy_service
note "部署完成：两个 Pod 就绪，/health 200"
kubectl_leader "get lws $lws -o yaml" >"$evidence/k8s-lws.yaml"
kubectl_leader "get pod $leader_pod -o json" >"$evidence/k8s-leader-pod.json"
kubectl_leader "get pod $worker_pod -o json" >"$evidence/k8s-worker-pod.json"
kubectl_leader "get pods -o wide" >"$evidence/k8s-pods.txt"

python3 - "$leader" "$worker" "$evidence/hardware.json" <<'PY'
import json
import subprocess
import sys

leader, worker, out = sys.argv[1:4]
probe = (
    "hostname; hostname -I | awk '{print $1}'; "
    "nvidia-smi --query-gpu=name,driver_version --format=csv,noheader; "
    "nvidia-smi --query-gpu=name --format=csv,noheader | wc -l; "
    "awk '/MemTotal/ {printf \"%.2f GiB\", $2/1048576}' /proc/meminfo"
)
# Management addresses are the ones this script SSHes to; hostname -I puts the
# RoCE data-plane address first, which is not the host's management IP.
management = {"spark-b4fd": "10.10.20.56", "spark-189a": "10.10.20.79"}
payload = {}
for role, node in (("leader", leader), ("worker", worker)):
    result = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", node, probe],
                            capture_output=True, text=True, timeout=60)
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    gpu = [line for line in lines if "NVIDIA" in line]
    counts = [line for line in lines if line.isdigit()]
    mem = [line for line in lines if line.endswith("GiB")]
    hostname = lines[0] if lines else None
    payload[role] = {
        "hostname": hostname,
        "ip": management.get(hostname),
        "data_plane_ip": lines[1] if len(lines) > 1 else None,
        "gpu_name": gpu[0].split(",")[0] if gpu else None,
        "driver": gpu[0].split(",")[1].strip() if gpu else None,
        "gpu_count": int(counts[-1]) if counts else None,
        "mem_total": mem[-1] if mem else None,
    }
with open(out, "w") as handle:
    json.dump(payload, handle, indent=2, ensure_ascii=False)
    handle.write("\n")
PY

remote "curl -fsS --max-time 10 $api/v1/models" >"$run_dir/models.json"
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; assert any(m["id"]==sys.argv[2] for m in data); print("models ok:", data[0]["id"], data[0]["max_model_len"])' \
  "$run_dir/models.json" "$model"
models_ok=true

capture_logs
ready_seconds=$(python3 - "$evidence/k8s-leader-pod.json" <<'PY'
import datetime as dt
import json
import sys

pod = json.load(open(sys.argv[1]))
start = dt.datetime.fromisoformat(pod["status"]["startTime"].replace("Z", "+00:00"))
ready = next(c["lastTransitionTime"] for c in pod["status"]["conditions"] if c["type"] == "Ready")
ready = dt.datetime.fromisoformat(ready.replace("Z", "+00:00"))
print(int((ready - start).total_seconds()))
PY
)
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/server.log")
[[ -n $kv_tokens ]] || { echo "could not read KV cache tokens from server.log" >&2; exit 3; }
log "ready_seconds=$ready_seconds kv_tokens=$kv_tokens"
sample_gpu "服务就绪后（after_ready）"

set_phase sync_client
rsync -az -e "ssh -o BatchMode=yes" "$bench_src/" "$leader:$remote_root/benchmark/"
( cd "$bench_src" && sha256sum run.py summarize.py llm_decode_bench.py ) >"$run_dir/source-hashes.log"
remote "cd $remote_root/benchmark && sha256sum -c -" <"$run_dir/source-hashes.log" >/dev/null

run_client() {
  local mode=$1
  local results=$2
  local log_file=$3
  local exit_code=0
  set +e
  timeout "${timeout_minutes}m" ssh -o BatchMode=yes -o ServerAliveInterval=30 "$leader" \
    "cd $remote_root && PYTHONDONTWRITEBYTECODE=1 LLM_BENCH_NO_UPDATE_CHECK=1 python3 benchmark/run.py $results \
       --mode $mode --rounds $rounds --max-tokens $max_tokens \
       --kv-budget $kv_tokens --model-context-limit $context_limit \
       --host $api --model $model --phase-file $remote_root/phase-$mode" 2>&1 | tee "$log_file"
  exit_code=${PIPESTATUS[0]}
  set -e
  return "$exit_code"
}

# A killable sampler: the function runs in the background job, so killing the
# job stops the pending sleep and no sample is written after the phase ended.
delayed_sample() {
  sleep "$1"
  sample_gpu "测试进行中（during_test，smoke/quick）"
}

set_phase smoke
start_sampler 10

smoke_exit=0
run_client smoke results-smoke "$run_dir/smoke-run.log" || smoke_exit=$?
rsync -az -e "ssh -o BatchMode=yes" "$leader:$remote_root/results-smoke" "$run_dir/remote-run/" >/dev/null 2>&1 || true
smoke_status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$run_dir/remote-run/results-smoke/smoke.json" 2>/dev/null || echo missing)
if [[ $smoke_status == ok ]]; then
  smoke_ok=true
  log "smoke ok (orchestrator exit $smoke_exit)"
else
  log "smoke failed: status=$smoke_status"
  stop_samplers
  rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null 2>&1 || true
  exit 1
fi

set_phase quick
stop_samplers
start_sampler 60

quick_exit=0
run_client quick results-quick "$run_dir/quick-run.log" || quick_exit=$?

stop_samplers
if ! grep -q during_test "$run_dir/gpu-memory.log"; then
  sample_gpu "测试进行中（during_test，补采）"
fi

set_phase collect
rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null
rsync -az -e "ssh -o BatchMode=yes" "$leader:$remote_root/kubectl.stderr" "$run_dir/remote-run/" >/dev/null 2>&1 || true
note "采集完成：远端产物已同步到 remote-run/"

set_phase cleanup
note "清理：删除 $namespace/$lws"
teardown_service
cleaned=true
sample_gpu "测试结束且容器清理后（after_cleanup）"
note "清理完成：teardown_exit=$teardown_exit"

set_phase restore
note "恢复：重新 apply $manifest"
deploy_service || restore_exit=1
wait_ready || restore_exit=1
note "恢复完成：restore_exit=$restore_exit，服务保持运行"
set_phase done
exit "$quick_exit"
