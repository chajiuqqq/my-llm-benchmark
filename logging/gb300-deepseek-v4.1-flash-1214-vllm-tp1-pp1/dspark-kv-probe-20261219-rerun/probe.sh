#!/usr/bin/env bash
# DSpark KV 容量探针：腾退无推测解码容器，用 SPEC_TOKENS=2 起 DSpark 实例，
# 抓 "Available KV cache memory" / "GPU KV cache size" 真实值，判断 KV 压缩幅度。
#
# 本脚本不跑 benchmark，只做启动 + 就绪探测 + 证据落盘（AGENTS.md 要求
# deployment.md/json 与四时点 gpu-memory.log，全部由 trap 收尾流程写出）。
#
# Docker 需要 docker 组，整脚本用 `sg docker -c "bash probe.sh"` 调用。
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1
round_dir=$(basename "$run_dir")

image=ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram
old_container=ds41-flash-1214-gb300-tp1
container=ds41-flash-1214-gb300-tp1-dspark
api=http://127.0.0.1:8000
model=DeepSeek-V4.1-Flash-1214
weights=/data/DeepSeek-V4.1-Flash-1214
max_model_len=${MAX_MODEL_LEN:-294912}
spec_tokens=${SPEC_TOKENS:-2}
offload_gb=${OFFLOAD_GB:-160}
log=/tmp/ds41-1214-gb300-tp1-dspark.log
start_script=deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh

script_start=$(date -Is)
script_end=""
ready_seconds=""
ready_ok=false

sample_gpu() {
  {
    echo "### $(date -Is) $1"
    nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
      --format=csv
  } >>"$run_dir/gpu-memory.log"
}

extract() {
  python3 - "$run_dir" "$record" "$round_dir" "$script_start" "${script_end:-$(date -Is)}" \
    "$ready_ok" "$ready_seconds" "$container" "$old_container" "$image" "$api" "$model" "$weights" \
    "$max_model_len" "$spec_tokens" "$offload_gb" "$start_script" <<'PY'
import json, pathlib, re, subprocess, sys
(run_dir, record, round_dir, start, end, ready_ok, ready_seconds, container, old_container, image,
 api, model, weights, max_model_len, spec_tokens, offload_gb, start_script) = sys.argv[1:18]
run_path = pathlib.Path(run_dir)

def sh(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return ""

text = (run_path / "evidence" / "server.log").read_text(errors="replace") \
    if (run_path / "evidence" / "server.log").is_file() else ""

def find(pat):
    m = re.findall(pat, text, re.I)
    return m[-1] if m else None

kv_gib = find(r"Available KV cache memory:\s*([\d.]+)\s*GiB")
kv_tokens = find(r"GPU KV cache size:\s*([\d,]+)\s*tokens")
offloaded = find(r"Total CPU offloaded parameters:\s*([\d.]+)")
loading = find(r"Model loading took\s*([\d.]+)\s*GiB")
consumed = find(r"Actual usage is\s*([\d.]+)\s*GiB for consumed")
free_start = find(r"Free memory on device\s*\(([\d.]+)/[\d.]+ GiB\)")
value_err = find(r"ValueError:\s*(To serve at least one request[^\n]+|No available memory for the cache blocks[^\n]*)")
est_max = find(r"estimated maximum model length is\s*(\d+)")
blocks_fit = find(r"(\d+) KV cache blocks \([^)]*\) fit within the requested")
mem_after_warmup = find(r"Memory after warmup:([^\n]+)")
img_id = sh("docker", "image", "inspect", image, "--format", "{{.Id}}")
gpu_name = sh("nvidia-smi", "--query-gpu=name", "--format=csv,noheader")
gpu_total = sh("nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader")
driver = sh("nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader")
hostname = sh("hostname")

status = "ready" if ready_ok == "true" else ("failed_kv_allocation" if value_err else "failed_startup")
payload = {
    "record": record, "round_dir": round_dir, "sub_run": "dspark_kv_probe",
    "status": status, "test_start_time": start, "test_end_time": end,
    "deployment": {
        "method": "docker run", "container": container, "image": image,
        "image_id": img_id,
        "base_image": "docker.1ms.run/vllm/vllm-openai:latest",
        "base_image_digest": "sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1",
        "image_patch": "vllm-project/vllm#61530 (MXFP4 Engram tables)",
        "network": "host", "port": 8000, "api": api, "start_script": start_script,
    },
    "host": {"hostname": hostname, "arch": "aarch64",
             "gpus": "1 x %s (%s)" % (gpu_name, gpu_total), "driver": driver, "nvlink": False},
    "weights": {"path": weights, "repo": "deepseek-ai/DeepSeek-V4.1-Flash-1214",
                "mount": "bind, read-only", "hf_hub_offline": True,
                "engram_embed_quant": "fp8", "expert_dtype": "fp4"},
    "startup_args": {
        "tensor_parallel_size": "1", "pipeline_parallel_size": "1",
        "max_model_len": str(max_model_len), "max_num_seqs": "24",
        "max_num_batched_tokens": "8192", "gpu_memory_utilization": "0.97",
        "kv_cache_dtype": "fp8_ds_mla", "attention_backend": "FLASHMLA_MEGA_ATTN_DSV41",
        "cpu_offload_gb": str(offload_gb), "offload_backend": "uva",
        "speculative_config": json.dumps({"method": "dspark", "num_speculative_tokens": int(spec_tokens)}),
    },
    "readiness": {
        "startup_to_ready_seconds": int(ready_seconds) if ready_seconds else None,
        "models_check": ready_ok == "true",
        "kv_cache_gib": float(kv_gib) if kv_gib else None,
        "kv_cache_tokens": int(kv_tokens.replace(",", "")) if kv_tokens else None,
        "total_cpu_offloaded_gib": float(offloaded) if offloaded else None,
        "model_loading_gib": float(loading) if loading else None,
        "consumed_gib": float(consumed) if consumed else None,
        "device_free_at_start_gib": float(free_start) if free_start else None,
        "kv_error": value_err,
        "estimated_max_model_length": int(est_max) if est_max else None,
        "kv_blocks_fit": blocks_fit,
        "memory_after_warmup": mem_after_warmup,
    },
    "gpu_memory": {"four_phase_snapshots": "gpu-memory.log",
                   "phases": ["before_test", "after_evict", "after_ready", "after_cleanup"]},
    "sources": ["evidence/server.log", "gpu-memory.log", "maintenance.log"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

md = [
    "# 部署记录：DeepSeek-V4.1-Flash-1214 / DSpark KV 探针 / GB300 TP1 PP1 / " + round_dir,
    "",
    "本文件由 `probe.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。",
    "",
    "## 测试时间",
    "",
    "- 测试开始时间：`" + start + "`",
    "- 测试结束时间：`" + end + "`",
    "- 状态：`" + status + "`",
    "",
    "## 部署方式",
    "",
    "- `docker run`，`--network host`，容器 `" + container + "`，端口 8000",
    "- 镜像 `" + image + "`（ID `" + img_id + "`），补丁 vllm-project/vllm#61530",
    "- 启动脚本 `" + start_script + "`（`MAX_MODEL_LEN=" + str(max_model_len) + "`）",
    "",
    "## 关键启动参数",
    "",
    "- TP1 / PP1；`max_model_len=" + str(max_model_len) + "`；`max_num_seqs=24`；`max_num_batched_tokens=8192`",
    "- `gpu_memory_utilization=0.97`；KV `fp8_ds_mla`；`FLASHMLA_MEGA_ATTN_DSV41`",
    "- UVA offload `" + str(offload_gb) + " GB`；Engram CPU offload",
    "- 推测解码：`dspark`，`num_speculative_tokens=" + str(spec_tokens) + "`",
    "",
    "## KV cache 实测",
    "",
    "- `Available KV cache memory`：`" + str(kv_gib) + " GiB`",
    "- `GPU KV cache size`：`" + str(kv_tokens) + " tokens`",
    "- `Total CPU offloaded parameters`：`" + str(offloaded) + " GiB`",
    "- `Model loading took`：`" + str(loading) + " GiB`",
    "- `consumed`：`" + str(consumed) + " GiB`",
    "- 启动报错：" + (value_err or "无"),
    "- 估算最大 model length：" + str(est_max or "—"),
    "- warmup 后显存：" + (mem_after_warmup or "—"),
    "- 可放入的 KV blocks：" + (blocks_fit or "—"),
    "",
    "## 显存占用",
    "",
    "四个时点（测试前 / 腾退后 / 服务就绪后 / 清理后）完整 `nvidia-smi` 原始输出见 `gpu-memory.log`。",
    "",
    "## 腾退与恢复",
    "",
    "- 腾退无推测解码容器 `" + old_container + "`（优雅 `docker stop -t 30` + `docker rm`）。",
    "- 恢复方式见 `maintenance.log`。",
]
(run_path / "deployment.md").write_text("\n".join(md) + "\n")
print("status=%s kv_gib=%s kv_tokens=%s consumed=%s" % (status, kv_gib, kv_tokens, consumed))
PY
}

cleanup() {
  if [[ -n "${cleanup_done:-}" ]]; then
    return
  fi
  cleanup_done=1
  original_exit=$?
  trap - EXIT INT TERM
  set +e
  mkdir -p "$run_dir/evidence"
  docker logs "$container" >"$run_dir/evidence/server.log" 2>&1
  docker inspect "$container" >"$run_dir/evidence/container-inspect.json" 2>&1
  sample_gpu "清理后（after_cleanup）"
  extract
  echo "Finished $(date -Is) status_exit=$original_exit"
}
# 仅重跑收尾解析：EXTRACT_ONLY=1 时不开容器，从既有 evidence 重新生成
# deployment.md/json（用于修正解析规则后回填，不新增 gpu-memory.log 采样）。
if [[ "${EXTRACT_ONLY:-0}" == "1" ]]; then
  prev_json="$run_dir/deployment.json"
  script_start=$(python3 -c "import json;print(json.load(open('$prev_json'))['test_start_time'])")
  script_end=$(python3 -c "import json;print(json.load(open('$prev_json'))['test_end_time'])")
  ready_ok=$(python3 -c "import json;print(str(json.load(open('$prev_json'))['readiness']['models_check']).lower())")
  ready_seconds=$(python3 -c "import json;print(json.load(open('$prev_json'))['readiness']['startup_to_ready_seconds'] or '')")
  extract
  echo "re-extracted at $(date -Is)"
  exit 0
fi

trap cleanup EXIT
trap 'exit 130' INT TERM

mkdir -p "$run_dir/evidence"

# --- 1. 腾退旧容器 ---
sample_gpu "测试前（before_test）"
for c in "$old_container" "$container"; do
  if docker inspect "$c" >/dev/null 2>&1; then
    echo "evicting $c (state=$(docker inspect -f '{{.State.Status}}' "$c"))"
    if [[ $(docker inspect -f '{{.State.Running}}' "$c") == true ]]; then
      docker stop -t 30 "$c" >/dev/null
    fi
    docker rm "$c" >/dev/null
  fi
done
sample_gpu "腾退后（after_evict，DSpark 启动前）"

# --- 2. 启动 DSpark ---
MAX_MODEL_LEN="$max_model_len" SPEC_TOKENS="$spec_tokens" OFFLOAD_GB="$offload_gb" \
  LOG="$log" bash "/home/gb3admin/my-llm-benchmark/$start_script"
started_epoch=$(date +%s)

if ! docker inspect "$container" >/dev/null 2>&1; then
  echo "ERROR: container $container was not created; see $log" >&2
  exit 1
fi

# --- 3. 就绪 / 失败探测 ---
for ((attempt=0; attempt<240; attempt++)); do
  if curl -fsS --max-time 5 "$api/v1/models" >"$run_dir/evidence/models.json" 2>/dev/null; then
    ready_ok=true; break
  fi
  if [[ $(docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null) == false ]]; then
    echo "container exited early"; break
  fi
  sleep 5
done
ready_seconds=$(( $(date +%s) - started_epoch ))
docker logs "$container" >"$run_dir/evidence/server.log" 2>&1
sample_gpu "服务就绪后（after_ready，探测结束）"

{
  echo "=== $(date -Is) DSpark KV 探针（MAX_MODEL_LEN=$max_model_len, SPEC_TOKENS=$spec_tokens）==="
  echo "ready_ok=$ready_ok ready_seconds=$ready_seconds"
  status_line=$(docker inspect -f '{{.State.Status}}' "$container" 2>/dev/null)
  echo "容器运行状态：${status_line}"
  echo "容器列表："
  docker ps --format '{{.Names}} {{.Status}}'
} >>"$run_dir/maintenance.log"

exit 0
