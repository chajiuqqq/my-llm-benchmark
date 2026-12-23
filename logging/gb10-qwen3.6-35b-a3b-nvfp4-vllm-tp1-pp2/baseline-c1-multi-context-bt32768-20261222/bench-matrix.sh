#!/usr/bin/env bash
# Dedicated two-node PP2 baseline: C1 across 0/4K/8K/12K/16K/24K/32K/128K,
# one round.
# This script refuses to touch ComfyUI unless ALLOW_COMFY_STOP=1 is explicit.
# It owns a round-specific LWS and never modifies the original spark-vllm LWS.
# It restores ComfyUI only when this round explicitly stopped it.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"

run_dir=$PWD
record=gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2
round_dir=$(basename "$run_dir")
repo_root=${REPO_ROOT:-$(cd -- "$run_dir/../../.." && pwd)}
bench_src=${BENCH_SRC:-}
matrix_manifest=${MATRIX_MANIFEST:-$repo_root/deployment/spark-lws/vllm-lws-matrix-bt32768.yaml}
rendered_manifest=$run_dir/evidence/rendered-lws.yaml
leader=spark-b4fd
worker=spark-189a
namespace=spark-inference
original_lws=spark-vllm
lws=spark-vllm-pp2-c1-contexts-20261222
leader_pod=$lws-0
worker_pod=$lws-0-1
api=http://127.0.0.1:18023
model=Qwen3.6-35B-A3B
context_limit=135168
rounds=${ROUNDS:-1}
max_tokens=512
concurrency=${CONCURRENCY:-1}
contexts=${CONTEXTS:-0,4k,8k,12k,16k,24k,32k,128k}
modes=${MODES:-"smoke baseline"}
request_timeout=${REQUEST_TIMEOUT:-800}
cell_warmup_timeout=${CELL_WARMUP_TIMEOUT:-1800}
timeout_minutes=${TIMEOUT_MINUTES:-480}
ready_timeout_minutes=${READY_TIMEOUT_MINUTES:-30}
allow_comfy_stop=${ALLOW_COMFY_STOP:-0}
resume_existing=${RESUME_EXISTING:-0}
remote_root=/home/devv/spark-bench/$record/$round_dir
evidence=$run_dir/evidence
client_image=vllm/vllm-openai:latest
client_container=spark-vllm-pp2-c1-contexts-bench-client
comfy_service=comfyui.service
comfy_scope=""
kubectl_stderr=$run_dir/kubectl.stderr
expected_run_sha=241bd67edc41913477002352b07bf82d50aea3dd9ccd383cfccf4155e92b1353
expected_summarize_sha=2dff39b4e54b80036a14f23d24b507729b36574b6b81bd948b83dfc841b5f4d4
expected_decode_sha=429043bd439eb1ae955e585a3bdcea8710647bb3c337bb35d37d2f115d69f5a2

script_start=${SCRIPT_START:-$(date -Is)}
phase=initializing
work_exit=0
mode_exits=""
smoke_exit=""
baseline_exit=""
smoke_ok=false
models_ok=false
ready_seconds=""
kv_tokens=""
deployed=false
cleaned=false
comfy_was_active=false
comfy_stopped=false
comfy_stopped_by_round=false
preflight_complete=false
teardown_exit=0
restore_exit=0
sampler_pids=()

log() { printf '%s %s\n' "$(date -Is)" "$*"; }
note() { printf '# %s %s\n' "$(date -Is)" "$*" >>"$run_dir/maintenance.log"; }
set_phase() { phase=$1; printf '%s\n' "$phase" >"$run_dir/phase"; log "phase=$phase"; }
remote() { ssh -o BatchMode=yes -o ConnectTimeout=15 "$leader" "$@"; }
kubectl_leader() {
  ssh -o BatchMode=yes -o ConnectTimeout=15 "$leader" \
    "export KUBECONFIG=\$HOME/.kube/config; kubectl -n $namespace $*" \
    2>>"$kubectl_stderr"
}

sample_gpu() {
  local label=$1 node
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
  for ((attempt=0; attempt<120; attempt++)); do
    remaining=$(kubectl_leader "get pods --no-headers" | grep -c "$lws" || true)
    [[ ${remaining:-0} == 0 ]] && return 0
    sleep 5
  done
  return 1
}

wait_ready() {
  local attempt running
  for ((attempt=0; attempt<ready_timeout_minutes*4; attempt++)); do
    running=$(kubectl_leader "get pods --no-headers" | grep -c "1/1.*Running" || true)
    if [[ $running == 2 ]] && remote "curl -fsS --max-time 5 $api/health -o /dev/null"; then
      return 0
    fi
    sleep 15
  done
  return 1
}

deploy_service() {
  remote "export KUBECONFIG=\$HOME/.kube/config; kubectl apply -f -" <"$rendered_manifest" >>"$run_dir/k8s-apply.log" 2>&1
  deployed=true
  wait_ready
}

teardown_service() {
  capture_logs
  kubectl_leader "delete lws $lws --wait=true" >>"$run_dir/k8s-apply.log" 2>&1 || teardown_exit=1
  wait_pods_gone || teardown_exit=1
  deployed=false
}

systemctl_remote() {
  if [[ $comfy_scope == user ]]; then
    remote "systemctl --user $*"
  elif [[ $comfy_scope == system ]]; then
    remote "systemctl $*"
  else
    return 1
  fi
}

restore_comfy() {
  if [[ $comfy_stopped == true ]]; then
    systemctl_remote "start $comfy_service" >>"$run_dir/maintenance.log" 2>&1 || restore_exit=1
    systemctl_remote "is-active --quiet $comfy_service" || restore_exit=1
    comfy_stopped=false
  fi
}

validate_static_parameters() {
  [[ $rounds == 1 ]] || { echo "rounds must be 1" >&2; exit 2; }
  [[ $max_tokens == 512 ]] || { echo "max_tokens must be 512" >&2; exit 2; }
  [[ $concurrency == 1 ]] || { echo "concurrency must be 1" >&2; exit 2; }
  [[ $contexts == 0,4k,8k,12k,16k,24k,32k,128k ]] || { echo "contexts mismatch" >&2; exit 2; }
  [[ $modes == "smoke baseline" ]] || { echo "modes must be smoke baseline" >&2; exit 2; }
  [[ $request_timeout == 800 ]] || { echo "request_timeout must be 800" >&2; exit 2; }
  [[ $cell_warmup_timeout == 1800 ]] || { echo "cell_warmup_timeout must be 1800" >&2; exit 2; }
  [[ $context_limit == 135168 ]] || { echo "context_limit must be 135168" >&2; exit 2; }
  grep -q -- '--pipeline-parallel-size "\$PP"' "$matrix_manifest" || { echo "PP manifest check failed" >&2; exit 2; }
  grep -q -- 'pp2) TP=1 PP=2' "$matrix_manifest" || { echo "PP2 manifest check failed" >&2; exit 2; }
  grep -q -- '--max-num-batched-tokens 32768' "$matrix_manifest" || { echo "batched-token manifest check failed" >&2; exit 2; }
}

render_manifest() {
  python3 - "$matrix_manifest" "$rendered_manifest" "$lws" <<'PY'
import pathlib
import sys

source, output, name = sys.argv[1:]
text = pathlib.Path(source).read_text()
if text.count("name: spark-vllm") != 1:
    raise SystemExit("unexpected LWS metadata name count")
text = text.replace("name: spark-vllm", f"name: {name}", 1)
if text.count("18000") != 2:
    raise SystemExit("unexpected API port occurrence count")
text = text.replace("18000", "18023")
pathlib.Path(output).write_text(text)
PY
  grep -q -- "name: $lws" "$rendered_manifest"
  ! grep -q -- "name: $original_lws" "$rendered_manifest"
  grep -q -- '127.0.0.1:18023' "$rendered_manifest"
}

prepare_benchmark_source() {
  local source_root
  if [[ -z $bench_src ]]; then
    source_root=$(mktemp -d /tmp/spark-pp2-benchmark.XXXXXX)
    git -C "$repo_root" archive 38a4251 benchmark | tar -x -C "$source_root"
    bench_src=$source_root/benchmark
  fi
  printf '%s  %s\n' "$expected_run_sha" run.py \
    "$expected_summarize_sha" summarize.py \
    "$expected_decode_sha" llm_decode_bench.py >"$run_dir/source-hashes.log"
  (cd "$bench_src" && sha256sum -c -) <"$run_dir/source-hashes.log" >/dev/null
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

delayed_sample() {
  sleep "$1"
  sample_gpu "测试进行中（during_test，$1 秒后采样）"
}

start_sampler() {
  delayed_sample "$1" &
  sampler_pids+=("$!")
}

run_client() {
  local mode=$1 results=$2 log_file=$3
  local remote_log=$remote_root/$mode-run.log
  local remote_exit=$remote_root/$mode.exit
  local remote_script=$remote_root/run-$mode.sh
  local attempt
  remote "rm -f $remote_exit $remote_log $remote_script; docker rm -f $client_container >/dev/null 2>&1 || true"
  ssh -o BatchMode=yes -o ConnectTimeout=15 "$leader" "cat >$remote_script" <<EOF
#!/usr/bin/env bash
cd $remote_root || exit 97
docker run --rm --name $client_container \
  --network host --user "\$(id -u):\$(id -g)" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e LLM_BENCH_NO_UPDATE_CHECK=1 \
  -v $remote_root:/run-bench -w /run-bench --entrypoint /bin/sh $client_image -c \
  "python3 benchmark/run.py /run-bench/$results \
    --mode $mode --rounds $rounds --max-tokens $max_tokens --concurrency $concurrency \
    --cell-warmup-timeout $cell_warmup_timeout --request-timeout $request_timeout \
    --contexts $contexts --kv-budget $kv_tokens --model-context-limit $context_limit \
    --host $api --model $model --phase-file /run-bench/phase-$mode"
echo \$? >$remote_exit
EOF
  remote "chmod +x $remote_script && setsid nohup $remote_script >$remote_log 2>&1 < /dev/null &"
  for ((attempt=0; attempt<timeout_minutes*2; attempt++)); do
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
  return 124
}

write_deployment() {
  local end_time=$1 exit_code=$2
  python3 - "$run_dir" "$record" "$round_dir" "$script_start" "$end_time" "$exit_code" \
    "$ready_seconds" "$kv_tokens" "$models_ok" "$smoke_ok" "$smoke_exit" "$baseline_exit" \
    "$leader" "$worker" "$namespace" "$original_lws" "$lws" "$api" "$model" "$context_limit" "$rounds" \
    "$max_tokens" "$concurrency" "$contexts" "$modes" "$mode_exits" "$request_timeout" \
    "$cell_warmup_timeout" "$matrix_manifest" "$rendered_manifest" "$remote_root" \
    "$comfy_scope" \
    "$comfy_was_active" "$comfy_stopped_by_round" "$teardown_exit" "$restore_exit" "$phase" <<'PY'
import json
import pathlib
import re
import sys

values = sys.argv[1:]
(run_dir, record, round_dir, script_start, end_time, exit_code, ready_seconds,
 kv_tokens, models_ok, smoke_ok, smoke_exit, baseline_exit, leader, worker,
 namespace, original_lws, lws, api, model, context_limit, rounds, max_tokens, concurrency,
 contexts, modes, mode_exits, request_timeout, cell_warmup_timeout,
 matrix_manifest, rendered_manifest, remote_root, comfy_scope, comfy_was_active,
 comfy_stopped, teardown_exit, restore_exit, phase) = values
run_path = pathlib.Path(run_dir)
server_text = (run_path / "server.log").read_text(errors="replace") if (run_path / "server.log").is_file() else ""

def last(pattern):
    found = re.findall(pattern, server_text, re.I)
    return found[-1] if found else None

def load_json(name):
    try:
        return json.loads((run_path / name).read_text())
    except (OSError, ValueError):
        return {}

leader_pod = load_json("evidence/k8s-leader-pod.json")
worker_pod = load_json("evidence/k8s-worker-pod.json")
hardware = load_json("evidence/hardware.json")
models = load_json("models.json")
container = ((leader_pod.get("spec") or {}).get("containers") or [{}])[0]
statuses = (leader_pod.get("status") or {}).get("containerStatuses") or [{}]
worker_statuses = (worker_pod.get("status") or {}).get("containerStatuses") or [{}]
env = {item["name"]: item.get("value") for item in container.get("env") or []}
startup = {
    "tensor_parallel_size": last(r"tensor_parallel_size[=':\s]+(\d+)"),
    "pipeline_parallel_size": last(r"pipeline_parallel_size[=':\s]+(\d+)"),
    "nnodes": last(r"nnodes[=':\s]+(\d+)"),
    "max_model_len": last(r"max_model_len[=':\s]+(\d+)"),
    "max_num_seqs": last(r"max_num_seqs[=':\s]+(\d+)"),
    "max_num_batched_tokens": last(r"max_num_batched_tokens[=':\s]+(\d+)"),
    "gpu_memory_utilization": last(r"gpu_memory_utilization[=':\s]+(\d+\.?\d*)"),
    "parallel_mode_env": env.get("PARALLEL_MODE"),
    "vllm_version": last(r"Initializing a V1 LLM engine \(v([\d.]+)\)"),
}
mode_exit_codes = {
    item.split("=", 1)[0]: int(item.split("=", 1)[1])
    for item in mode_exits.split() if "=" in item
}
manifest_hash = None
if (run_path / "manifest.sha256").is_file():
    manifest_hash = (run_path / "manifest.sha256").read_text().split()[0]
payload = {
    "record": record,
    "round_dir": round_dir,
    "status": "complete" if exit_code == "0" and smoke_ok == "true" else "incomplete",
    "test_window": {"script_start": script_start, "test_end": end_time, "work_exit": int(exit_code)},
    "deployment": {
        "launch_method": "k8s LeaderWorkerSet",
        "namespace": namespace,
        "lws": lws,
        "manifest": matrix_manifest,
        "rendered_manifest": rendered_manifest,
        "manifest_sha256": manifest_hash,
        "image": container.get("image"),
        "image_id_leader": statuses[0].get("imageID"),
        "image_id_worker": worker_statuses[0].get("imageID"),
        "api_endpoint": api,
    },
    "hosts": hardware,
    "weights": {
        "checkpoint": "nv-community/Qwen3.6-35B-A3B-NVFP4",
        "leader_host_path": "/opt/models/Qwen3.6-35B-A3B-NVFP4",
        "worker_host_path": "/home/devv/models/Qwen3.6-35B-A3B-NVFP4",
        "mount": "hostPath read-only at /model",
        "hf_hub_offline": env.get("HF_HUB_OFFLINE") == "1",
    },
    "startup_args": startup,
    "nccl_env": {key: value for key, value in env.items() if key.startswith(("NCCL_", "GLOO_"))},
    "readiness": {
        "startup_to_ready_seconds": int(ready_seconds) if ready_seconds else None,
        "models_check": models_ok == "true",
        "max_model_len_reported": ((models.get("data") or [{}])[0]).get("max_model_len"),
        "smoke_check": smoke_ok == "true",
        "kv_cache_tokens": int(kv_tokens) if kv_tokens else None,
    },
    "gpu_memory": {
        "four_phase_snapshots": "gpu-memory.log",
        "phases": ["before_test", "after_ready", "during_test", "after_cleanup"],
        "nodes_sampled": [leader, worker],
        "note": "GB10 unified memory: every sample includes nvidia-smi and free -g.",
    },
    "benchmark": {
        "modes": modes.split(),
        "rounds": int(rounds),
        "max_tokens": int(max_tokens),
        "concurrency": [int(item) for item in concurrency.split(",")],
        "contexts": contexts.split(","),
        "model_context_limit": int(context_limit),
        "request_timeout_seconds": int(request_timeout),
        "cell_warmup_timeout_seconds": int(cell_warmup_timeout),
        "mode_exit_codes": mode_exit_codes,
        "client_path": remote_root,
    },
    "teardown_restore": {
        "original_lws": original_lws,
        "original_lws_modified": False,
        "round_lws_deleted": True,
        "comfyui_scope": comfy_scope or None,
        "comfyui_was_active": comfy_was_active == "true",
        "comfyui_stopped_by_round": comfy_stopped == "true",
        "teardown_exit": int(teardown_exit),
        "restore_exit": int(restore_exit),
        "note": "The round uses a dedicated LWS and never modifies the original LWS. ComfyUI is restarted only if this round explicitly stopped it.",
    },
    "sources": ["server.log", "server-worker.log", "gpu-memory.log", "models.json",
                "maintenance.log", "k8s-apply.log", "manifest.sha256", "evidence/"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
lines = [
    f"# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP1/PP2 · {round_dir}",
    "",
    "本文件由 `bench-matrix.sh` 的 trap 收尾流程自动生成。",
    "",
    "## 测试时间",
    "",
    f"- 脚本起跑：`{script_start}`",
    f"- 全部轮次结束：`{end_time}`",
    f"- 工作退出码：`{exit_code}`；模式退出码：`{mode_exits or '无'}`",
    f"- 结束阶段：`{phase}`",
    "",
    "## 部署方式",
    "",
    f"- k3s LeaderWorkerSet `{namespace}/{lws}`，size 2",
    f"- 镜像：`{container.get('image')}`",
    f"- Leader digest：`{statuses[0].get('imageID')}`",
    f"- Worker digest：`{worker_statuses[0].get('imageID')}`",
    f"- API：`{api}`",
    f"- 清单：`{matrix_manifest}`；本轮渲染清单：`{rendered_manifest}`（SHA-256 `{manifest_hash}`）",
    "",
    "## 主机与硬件",
    "",
    f"- leader：`{hardware.get('leader')}`",
    f"- worker：`{hardware.get('worker')}`",
    "- 节点间互联：2 × RoCE v2，无 NVLink；两端驱动版本不同。",
    "",
    "## 权重与离线",
    "",
    "- Leader：`/opt/models/Qwen3.6-35B-A3B-NVFP4`",
    "- Worker：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`",
    "- 两端 hostPath 只读挂载到 `/model`",
    f"- `HF_HUB_OFFLINE={env.get('HF_HUB_OFFLINE')}`",
    "",
    "## 关键启动参数",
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
    f"- 启动到 Leader Ready：`{ready_seconds or '未知'}` 秒",
    f"- `/v1/models`：{'通过' if models_ok == 'true' else '未通过'}",
    f"- smoke：{'通过' if smoke_ok == 'true' else '未通过'}",
    f"- KV cache tokens：`{kv_tokens or '未知'}`",
    "",
    "## 显存占用",
    "",
    "四个时点的两机完整 `nvidia-smi` 与 `free -g` 原始输出见 `gpu-memory.log`：",
    "",
    "- `before_test`：腾退后、服务启动前",
    "- `after_ready`：服务就绪后",
    "- `during_test`：测试进行中",
    "- `after_cleanup`：本轮 LWS 清理后",
    "",
    "## 腾退与恢复",
    "",
    f"- 本轮独立 LWS：`{lws}`；结束时删除；原 `{original_lws}` 全程不修改。",
    f"- ComfyUI scope：`{comfy_scope or '未发现'}`；初始 active：`{comfy_was_active}`；本轮是否停止：`{comfy_stopped}`。",
    f"- 清理退出码：`{teardown_exit}`；恢复退出码：`{restore_exit}`。",
    "",
    "## 基准口径",
    "",
    f"- 模式：`{modes}`；轮次：`{rounds}`；`max_tokens={max_tokens}`",
    f"- 上下文：`{contexts}`；并发：`{concurrency}`",
    f"- `--model-context-limit {context_limit}`；`--kv-budget {kv_tokens or '未知'}`",
    f"- `--request-timeout {request_timeout}`；`--cell-warmup-timeout {cell_warmup_timeout}`",
]
(run_path / "deployment.md").write_text("\n".join(lines) + "\n")
PY
}

if [[ ${STATIC_CHECK_ONLY:-0} == 1 ]]; then
  mkdir -p "$evidence"
  validate_static_parameters
  render_manifest
  prepare_benchmark_source
  printf 'static checks passed: rounds=%s contexts=%s concurrency=%s lws=%s api=%s\n' \
    "$rounds" "$contexts" "$concurrency" "$lws" "$api"
  exit 0
fi

restore() {
  local original_exit=$?
  trap - EXIT INT TERM
  set +e
  stop_samplers
  if [[ $preflight_complete == true && $cleaned != true && $deployed == true ]]; then
    note "trap 收尾：删除本轮 LWS 并补采 after_cleanup"
    teardown_service
    cleaned=true
    sample_gpu "测试结束且容器清理后（after_cleanup）"
  elif [[ $cleaned != true ]]; then
    note "trap 收尾：本轮未部署服务，无 LWS 需要清理"
  fi
  if [[ $preflight_complete == true ]]; then
    restore_comfy
    rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" \
      "$run_dir/remote-run/" >/dev/null 2>&1 || true
  fi
  work_exit=$original_exit
  write_deployment "$(date -Is)" "$original_exit"
  echo "Finished $(date -Is) work_exit=$original_exit teardown_exit=$teardown_exit restore_exit=$restore_exit"
  echo "$original_exit $teardown_exit $restore_exit" >"$run_dir/finished"
}

trap restore EXIT
trap 'exit 130' INT TERM

validate_static_parameters
prepare_benchmark_source
mkdir -p "$evidence" "$run_dir/remote-run"
render_manifest
sha256sum "$rendered_manifest" >"$run_dir/manifest.sha256"
if [[ $resume_existing != 1 ]]; then
  : >"$run_dir/maintenance.log"
  : >"$run_dir/gpu-memory.log"
  : >"$kubectl_stderr"
fi

set_phase preflight
if [[ $resume_existing == 1 ]]; then
  resume_lws=$evidence/resume-lws.json
  if ! kubectl_leader "get lws -o json" >"$resume_lws"; then
    echo "kubectl resume preflight failed; see $kubectl_stderr" >&2
    exit 26
  fi
  python3 - "$resume_lws" "$original_lws" "$lws" <<'PY'
import json
import sys

path, original_name, round_name = sys.argv[1:]
by_name = {item["metadata"]["name"]: item for item in json.load(open(path)).get("items") or []}
if original_name not in by_name or round_name not in by_name:
    raise SystemExit("resume requires both original and round LWS")
if by_name[original_name].get("spec", {}).get("replicas") != 0:
    raise SystemExit("original LWS is not idle")
PY
  grep -q 'ComfyUI scope=user active=true' "$run_dir/maintenance.log" || {
    echo "resume requires recorded user-scope ComfyUI preflight" >&2
    exit 27
  }
  grep -q '已按显式授权停止 ComfyUI' "$run_dir/maintenance.log" || {
    echo "resume requires recorded authorized ComfyUI stop" >&2
    exit 27
  }
  grep -q 'before_test' "$run_dir/gpu-memory.log" || {
    echo "resume requires existing before_test GPU sample" >&2
    exit 27
  }
  if remote "systemctl --user is-active --quiet $comfy_service" ||
     remote "systemctl is-active --quiet $comfy_service"; then
    echo "ComfyUI unexpectedly active during resume" >&2
    exit 28
  fi
  comfy_scope=user
  comfy_was_active=true
  comfy_stopped=true
  comfy_stopped_by_round=true
  preflight_complete=true
  deployed=true
  note "恢复执行：接管既有本轮 LWS；原 $original_lws replicas=0；ComfyUI 保持本轮停止状态"
  remote "mkdir -p $remote_root"
  set_phase deploy
  wait_ready
else
preflight_lws=$evidence/preflight-lws.json
if ! kubectl_leader "get lws -o json" >"$preflight_lws"; then
  echo "kubectl preflight failed; see $kubectl_stderr" >&2
  exit 26
fi
preflight_state=$(python3 - "$preflight_lws" "$original_lws" "$lws" <<'PY'
import json
import sys

path, original_name, round_name = sys.argv[1:]
items = json.load(open(path)).get("items") or []
by_name = {item["metadata"]["name"]: item for item in items}
if original_name not in by_name:
    raise SystemExit("original LWS missing")
if round_name in by_name:
    raise SystemExit("round LWS already exists")
replicas = by_name[original_name].get("spec", {}).get("replicas", "missing")
print(replicas)
PY
) || { echo "LWS preflight state is unsafe" >&2; exit 22; }
original_state=$preflight_state
[[ $original_state == 0 ]] || { echo "original LWS is not idle" >&2; exit 21; }
if [[ -n $(remote "ss -lntH 'sport = :18023' 2>/dev/null") ]]; then
  echo "API port 18023 is already in use" >&2
  exit 24
fi
if remote "docker inspect $client_container >/dev/null 2>&1"; then
  echo "benchmark client container already exists" >&2
  exit 25
fi
user_active=false
system_active=false
if remote "systemctl --user is-active --quiet $comfy_service"; then
  user_active=true
fi
if remote "systemctl is-active --quiet $comfy_service"; then
  system_active=true
fi
if [[ $user_active == true && $system_active == true ]]; then
  comfy_scope=both
  comfy_was_active=true
elif [[ $user_active == true ]]; then
  comfy_scope=user
  comfy_was_active=true
elif [[ $system_active == true ]]; then
  comfy_scope=system
  comfy_was_active=true
fi
note "预检：原 $original_lws replicas=$original_state；本轮 LWS 不存在；ComfyUI scope=$comfy_scope active=$comfy_was_active"
if [[ $comfy_was_active == true ]]; then
  if [[ $comfy_scope == both ]]; then
    note "保护：ComfyUI 同时存在于 user 与 system scope，拒绝操作"
    echo "ComfyUI is active in both user and system scopes; refusing to proceed" >&2
    exit 23
  fi
  if [[ $allow_comfy_stop != 1 ]]; then
    note "保护：ComfyUI 正在运行；未设置 ALLOW_COMFY_STOP=1，拒绝腾退与部署"
    echo "ComfyUI is active; refusing to stop it without ALLOW_COMFY_STOP=1" >&2
    exit 20
  fi
  systemctl_remote "stop $comfy_service"
  comfy_stopped=true
  comfy_stopped_by_round=true
  note "已按显式授权停止 ComfyUI；trap 将恢复"
fi
preflight_complete=true
remote "mkdir -p $remote_root"

set_phase teardown
note "原 $original_lws 保持不变；本轮 LWS 尚未部署"
sample_gpu "测试前（腾退后、服务启动前）before_test"

set_phase deploy
deploy_service
fi
kubectl_leader "get lws $lws -o yaml" >"$evidence/k8s-lws.yaml"
kubectl_leader "get pod $leader_pod -o json" >"$evidence/k8s-leader-pod.json"
kubectl_leader "get pod $worker_pod -o json" >"$evidence/k8s-worker-pod.json"
kubectl_leader "get pods -o wide" >"$evidence/k8s-pods.txt"
python3 - "$leader" "$worker" "$evidence/hardware.json" <<'PY'
import json
import subprocess
import sys

leader, worker, output = sys.argv[1:]
probe = ("hostname; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader; "
         "nvidia-smi --query-gpu=name --format=csv,noheader | wc -l; "
         "awk '/MemTotal/ {printf \"%.2f GiB\", $2/1048576}' /proc/meminfo")
addresses = {"spark-b4fd": "10.10.20.56", "spark-189a": "10.10.20.79"}
payload = {}
for role, node in (("leader", leader), ("worker", worker)):
    result = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", node, probe],
                            capture_output=True, text=True, timeout=60)
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    hostname = lines[0]
    gpu = next(line for line in lines if "NVIDIA" in line).split(",")
    payload[role] = {
        "hostname": hostname,
        "ip": addresses[hostname],
        "gpu_name": gpu[0].strip(),
        "driver": gpu[1].strip(),
        "gpu_count": int(next(line for line in lines if line.isdigit())),
        "mem_total": next(line for line in lines if line.endswith("GiB")),
    }
with open(output, "w") as handle:
    json.dump(payload, handle, indent=2, ensure_ascii=False)
    handle.write("\n")
PY
remote "curl -fsS --max-time 10 $api/v1/models" >"$run_dir/models.json"
python3 -c 'import json,sys; data=json.load(open(sys.argv[1]))["data"]; assert any(m["id"]==sys.argv[2] for m in data); assert data[0]["max_model_len"]==int(sys.argv[3]); print("models ok:", data[0]["id"], data[0]["max_model_len"])' \
  "$run_dir/models.json" "$model" "$context_limit"
models_ok=true
capture_logs
ready_seconds=$(python3 - "$evidence/k8s-leader-pod.json" <<'PY'
import datetime as dt
import json
import sys

pod = json.load(open(sys.argv[1]))
start = dt.datetime.fromisoformat(pod["status"]["startTime"].replace("Z", "+00:00"))
ready = next(item["lastTransitionTime"] for item in pod["status"]["conditions"] if item["type"] == "Ready")
ready = dt.datetime.fromisoformat(ready.replace("Z", "+00:00"))
print(int((ready - start).total_seconds()))
PY
)
kv_tokens=$(python3 -c 'import re,sys; text=open(sys.argv[1],errors="replace").read(); found=re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens",text,re.I); print(int(found[-1].replace(",","")) if found else "")' "$run_dir/server.log")
[[ -n $kv_tokens ]] || { echo "could not read KV cache tokens" >&2; exit 3; }
sample_gpu "服务就绪后（after_ready）"

set_phase sync_client
rsync -az -e "ssh -o BatchMode=yes" "$bench_src/" "$leader:$remote_root/benchmark/"
remote "cd $remote_root/benchmark && sha256sum -c -" <"$run_dir/source-hashes.log" >/dev/null

for mode in $modes; do
  set_phase "$mode"
  stop_samplers
  if [[ $mode == baseline ]]; then
    start_sampler 20
  else
    start_sampler 20
  fi
  mode_exit=0
  run_client "$mode" "results-$mode" "$run_dir/$mode-run.log" || mode_exit=$?
  mode_exits="$mode_exits $mode=$mode_exit"
  case $mode in
    smoke) smoke_exit=$mode_exit ;;
    baseline) baseline_exit=$mode_exit ;;
  esac
  rsync -az -e "ssh -o BatchMode=yes" "$leader:$remote_root/results-$mode" "$run_dir/remote-run/" >/dev/null 2>&1 || true
  if [[ $mode == smoke ]]; then
    smoke_status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' \
      "$run_dir/remote-run/results-smoke/smoke.json" 2>/dev/null || echo missing)
    if [[ $smoke_status == ok ]]; then
      smoke_ok=true
    else
      note "smoke 失败：status=$smoke_status"
      exit 1
    fi
  fi
  if ((mode_exit != 0)); then
    work_exit=1
    note "模式 $mode 退出码 $mode_exit"
  fi
done
stop_samplers
if ! grep -q during_test "$run_dir/gpu-memory.log"; then
  sample_gpu "测试进行中（during_test，补采）"
fi

set_phase collect
rsync -az --exclude benchmark -e "ssh -o BatchMode=yes" "$leader:$remote_root/" "$run_dir/remote-run/" >/dev/null
set_phase cleanup
teardown_service
cleaned=true
sample_gpu "测试结束且容器清理后（after_cleanup）"
set_phase done
exit "$work_exit"
