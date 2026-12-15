#!/usr/bin/env bash
# Run from the repo checkout that holds this record directory.
#
# Smoke + Quick for the two-node Spark LWS deployment (Qwen3.6-35B-A3B-NVFP4,
# TP1 / PP2). The API only listens on the leader's loopback (spark-b4fd
# 127.0.0.1:18000), so the public benchmark client is copied to the leader and
# driven there over SSH; sampling, evidence capture and artifact collection run
# locally against both nodes.
#
# Per AGENTS.md every round must leave deployment.md, deployment.json and a
# four-phase gpu-memory.log behind, so all of that is written from the trap
# handler and survives interrupts and failures.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2
round_dir=$(basename "$run_dir")
# run_dir is logging/<record>/<round>, so the public flow is three levels up.
bench_src=${BENCH_SRC:-$(cd -- "$run_dir/../../.." && pwd)/benchmark}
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

script_start=$(date -Is)
ready_seconds=""
kv_tokens=""
models_ok=false
smoke_ok=false
smoke_exit=""
quick_exit=""
work_exit=0
teardown_exit=0
phase=initializing

log() {
  printf '%s %s\n' "$(date -Is)" "$*"
}

set_phase() {
  phase=$1
  printf '%s\n' "$phase" >"$run_dir/phase"
  log "phase=$phase"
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

write_deployment() {
  local end_time=$1
  local exit_code=$2
  python3 - "$run_dir" "$record" "$round_dir" "$script_start" "$end_time" "$exit_code" \
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$smoke_exit" "$quick_exit" \
    "$leader" "$worker" "$namespace" "$lws" "$leader_pod" "$worker_pod" "$api" "$model" \
    "$context_limit" "$rounds" "$max_tokens" "$teardown_exit" "$phase" "$remote_root" <<'PY'
import json
import pathlib
import re
import sys

(run_dir, record, round_dir, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, smoke_exit, quick_exit, leader, worker,
 namespace, lws, leader_pod, worker_pod, api, model, context_limit, rounds,
 max_tokens, teardown_exit, phase, remote_root) = sys.argv[1:28]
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
worker_text = (run_path / "server-worker.log").read_text(errors="replace") if (run_path / "server-worker.log").is_file() else ""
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
leader_args = (container(leader_pod_json).get("args") or [""])[0]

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
        "launch_method": "k8s (kubectl apply of docs/inference/vllm-lws.yaml, LWS size 2)",
        "namespace": namespace,
        "lws": lws,
        "leader_pod": leader_pod,
        "worker_pod": worker_pod,
        "image": container(leader_pod_json).get("image"),
        "image_id_leader": status(leader_pod_json).get("imageID"),
        "image_id_worker": status(worker_pod_json).get("imageID"),
        "api_endpoint": f"{api} (leader loopback only; hostNetwork, --host 127.0.0.1 --port 18000)",
        "manifest": "/home/dev/my/spark-compose/docs/inference/vllm-lws.yaml",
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
        "phases": ["before_test", "after_ready", "during_test", "after_test"],
        "nodes_sampled": [leader, worker],
        "note": "GB10 reports N/A for nvidia-smi memory.total/used; free -g is recorded with every sample. "
                "The service was deployed before this round, so before_test is taken with the pods already "
                "running and after_test leaves them running (no teardown was requested).",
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
        "results": ["results-smoke/", "results-quick/"],
    },
    "teardown_restore": {
        "workloads_disabled_or_scaled": [],
        "server_removed": False,
        "note": "No deployment or version was stopped or scaled; the LWS group was left running for further rounds.",
        "restore_exit": int(teardown_exit),
    },
    "sources": ["server.log", "server-worker.log", "gpu-memory.log", "models.json", "maintenance.log",
                "evidence/k8s-leader-pod.json", "evidence/k8s-worker-pod.json", "evidence/hardware.json",
                "results-smoke/smoke.json", "results-quick/summary.md"],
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
    "- 清单来源：`/home/dev/my/spark-compose/docs/inference/vllm-lws.yaml`",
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
    f"- smoke：{'通过' if smoke_ok == 'true' else '未通过'}，原始返回见 `results-smoke/smoke.json`",
    f"- KV cache tokens：`{kv_tokens or '未知'}`（Leader EngineCore 报告的 PP2 组共享逻辑 KV tokens）",
    "",
    "## 显存占用",
    "",
    "四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`，每个时点同时采样 spark-b4fd 与 spark-189a。",
    "GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A，"
    "因此每份采样附带 `free -g`；实际占用以 `server.log` 的 KV 池为准。",
    "",
    "本轮的口径偏差（如实记录，未事后补采）：",
    "",
    "- 服务在本轮脚本起跑前已由人工部署，因此 `before_test` 是「服务已运行、测试未开始」的采样，"
    "没有「服务启动前」的样本。",
    "- 本轮未做腾退，`after_test` 采样时 Pod 仍在运行，不存在「容器清理后」的样本。",
    "",
    "## 腾退与恢复",
    "",
    "- 本轮未停用或缩容任何 deployment / 版本，LWS 组保持运行供后续轮次使用。",
    f"- 收尾退出码：`{teardown_exit}`",
    "",
    "## 基准口径",
    "",
    f"- 模式 `smoke` + `quick`，quick `{rounds}` 轮，`max_tokens={max_tokens}`",
    f"- `--kv-budget {kv_tokens or '未知'}`，`--model-context-limit {context_limit}`（与实际部署一致）",
    f"- 客户端运行在 `{leader}`（`{remote_root}`），直连 Leader 回环，不经过 VPN",
    "- smoke 只跑 1 轮且无 decode 格子，`summarize.py` 会以 `no decode results found` 退出，"
    "因此 smoke 的判定取 `results-smoke/smoke.json` 的 `status`，不取编排器退出码。",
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
  capture_logs
  sample_gpu "测试结束后（after_test，服务仍在运行，未清理）"
  rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null 2>&1 || teardown_exit=1
  work_exit=$original_exit
  write_deployment "$(date -Is)" "$original_exit"
  echo "Finished $(date -Is) work_exit=$original_exit teardown_exit=$teardown_exit"
  echo "$original_exit $teardown_exit" >"$run_dir/finished"
}

trap restore EXIT
trap 'exit 130' INT TERM

mkdir -p "$evidence"
set_phase preflight
sample_gpu "测试前（服务已运行、测试未开始）before_test"

remote "mkdir -p $remote_root"
for node in $leader $worker; do
  ssh -o BatchMode=yes -o ConnectTimeout=15 "$node" hostname >/dev/null
done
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

remote "curl -fsS --max-time 10 $api/health -o /dev/null"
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

set_phase smoke
( sleep 90; sample_gpu "测试进行中（during_test，smoke/quick）" ) &
sampler_pid=$!

run_client smoke results-smoke "$run_dir/smoke-run.log"
smoke_exit=$?
mkdir -p "$run_dir/remote-run"
rsync -az -e "ssh -o BatchMode=yes" "$leader:$remote_root/results-smoke" "$run_dir/remote-run/" >/dev/null 2>&1 || true
smoke_status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$run_dir/remote-run/results-smoke/smoke.json" 2>/dev/null || echo missing)
if [[ $smoke_status == ok ]]; then
  smoke_ok=true
  log "smoke ok (orchestrator exit $smoke_exit)"
else
  log "smoke failed: status=$smoke_status"
  kill "$sampler_pid" 2>/dev/null || true
  wait "$sampler_pid" 2>/dev/null || true
  rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null 2>&1 || true
  exit 1
fi

set_phase quick
run_client quick results-quick "$run_dir/quick-run.log"
quick_exit=$?

kill "$sampler_pid" 2>/dev/null || true
wait "$sampler_pid" 2>/dev/null || true
if ! grep -q during_test "$run_dir/gpu-memory.log"; then
  sample_gpu "测试进行中（during_test，补采）"
fi

set_phase collect
rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null
rsync -az -e "ssh -o BatchMode=yes" "$leader:$remote_root/kubectl.stderr" "$run_dir/remote-run/" >/dev/null 2>&1 || true
{
  echo "# $(date -Is) 本轮未停用或缩容任何 deployment / 版本；LWS 组 $lws 保持运行。"
  echo "# $(date -Is) 远端客户端目录：$remote_root（未删除，保留原始产物）"
} >>"$run_dir/maintenance.log"
set_phase done
exit "$quick_exit"
