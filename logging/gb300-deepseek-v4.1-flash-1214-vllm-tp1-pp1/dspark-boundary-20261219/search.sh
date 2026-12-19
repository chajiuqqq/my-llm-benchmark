#!/usr/bin/env bash
# DSpark 可部署上下文长度边界扫描：从高到低依次尝试 MAX_MODEL_LEN，
# 首个能就绪（/v1/models 通）的值即为边界，成功后保留容器运行供后续
# smoke+quick 复用。每个候选的启动日志、显存采样、耗时全部落盘。
#
# 用法：sg docker -c "bash search.sh"（CANDIDATES 空格分隔覆盖）。
# 多次调用会追加到同一 attempts.tsv；EXTRACT_ONLY=1 只回填 deployment.md/json。
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
run_dir=$PWD
record=gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1
round_dir=$(basename "$run_dir")

image=ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram
container=ds41-flash-1214-gb300-tp1-dspark
api=http://127.0.0.1:8000
weights=/data/DeepSeek-V4.1-Flash-1214
log=/tmp/ds41-1214-gb300-tp1-dspark.log
start_script=deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh
candidates=${CANDIDATES:-"262144 196608 131072 98304 65536"}
spec_tokens=${SPEC_TOKENS:-2}
offload_gb=${OFFLOAD_GB:-160}
boot_timeout_s=${BOOT_TIMEOUT_S:-1200}
retries=${RETRIES:-2}

script_start=${SCRIPT_START:-$(date -Is)}
attempts=$run_dir/attempts.tsv
touch "$attempts"

sample_gpu() {
  {
    echo "### $(date -Is) $1"
    nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
      --format=csv
  } >>"$run_dir/gpu-memory.log"
}

stop_container() {
  if docker inspect "$container" >/dev/null 2>&1; then
    if [[ $(docker inspect -f '{{.State.Running}}' "$container") == true ]]; then
      docker stop -t 30 "$container" >/dev/null 2>&1 || true
    fi
    docker rm "$container" >/dev/null 2>&1 || true
  fi
}

extract() {
  python3 - "$run_dir" "$record" "$round_dir" "$script_start" "$(date -Is)" \
    "$candidates" "$spec_tokens" "$offload_gb" "$image" "$container" "$api" \
    "$start_script" "$attempts" "$weights" <<'PY'
import json, pathlib, subprocess, sys
(run_dir, record, round_dir, start, end, candidates, spec_tokens, offload_gb,
 image, container, api, start_script, attempts_path, weights) = sys.argv[1:15]
run_path = pathlib.Path(run_dir)

def sh(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return ""

rows = []
for line in pathlib.Path(attempts_path).read_text(errors="replace").splitlines():
    parts = (line.split("\t") + ["", "", "", ""])[:4]
    if not parts[0]:
        continue
    rows.append({"max_model_len": int(parts[0]), "result": parts[1],
                 "seconds": int(parts[2]) if parts[2] else None, "detail": parts[3]})
ready = [r["max_model_len"] for r in rows if r["result"] == "ready"]
boundary = max(ready) if ready else None

payload = {
    "record": record, "round_dir": round_dir, "sub_run": "dspark_boundary_search",
    "status": "complete" if boundary else "incomplete",
    "test_start_time": start, "test_end_time": end,
    "deployment": {"method": "docker run", "container": container, "image": image,
                   "image_id": sh("docker", "image", "inspect", image, "--format", "{{.Id}}"),
                   "network": "host", "port": 8000, "api": api, "start_script": start_script},
    "host": {"hostname": sh("hostname"), "arch": "aarch64",
             "gpus": "1 x %s (%s)" % (sh("nvidia-smi", "--query-gpu=name", "--format=csv,noheader"),
                                       sh("nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader")),
             "driver": sh("nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"),
             "nvlink": False},
    "weights": {"path": weights, "repo": "deepseek-ai/DeepSeek-V4.1-Flash-1214",
                "mount": "bind, read-only", "hf_hub_offline": True,
                "engram_embed_quant": "fp8", "expert_dtype": "fp4"},
    "speculative_config": {"method": "dspark", "num_speculative_tokens": int(spec_tokens)},
    "cpu_offload_gb": str(offload_gb),
    "candidates_tried": candidates.split(),
    "boundary_max_model_len": boundary,
    "attempts": rows,
    "gpu_memory": {"four_phase_snapshots": "gpu-memory.log",
                   "phases": ["before_test", "before_attempt", "ready/after_attempt", "after_search"]},
    "sources": ["attempts.tsv", "gpu-memory.log", "evidence/server-*.log"],
}
(run_path / "deployment.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

lines = [
    "# 部署记录：DeepSeek-V4.1-Flash-1214 / DSpark 上下文长度边界扫描 / GB300 TP1 PP1 / " + round_dir,
    "",
    "本文件由 `search.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。",
    "",
    "## 测试时间",
    "",
    "- 测试开始时间：`" + start + "`",
    "- 测试结束时间：`" + end + "`",
    "- 状态：`" + payload["status"] + "`",
    "",
    "## 方法",
    "",
    "- 从高到低尝试 `max_model_len`，首个 `/v1/models` 就绪者即边界；本轮累计候选：" + candidates + "。",
    "- 参数：TP1 / PP1、`max_num_seqs=24`、`gpu_memory_utilization=0.97`、KV `fp8_ds_mla`、",
    "  UVA offload `" + str(offload_gb) + " GB`、推测解码 `dspark`（`num_speculative_tokens=" + str(spec_tokens) + "`）。",
    "- 镜像 `" + image + "`（ID `" + payload["deployment"]["image_id"] + "`），启动脚本 `" + start_script + "`。",
    "- 加载期 CUDA OOM（`convert_weight_to_mxfp4_moe_kernel_format` 分配 4.22 GiB 失败）视为残留毛刺，同一候选最多重试 `RETRIES` 次。",
    "",
    "## 结果",
    "",
    "- 可部署边界 `max_model_len`：**" + (str(boundary) if boundary else "未找到") + "**",
    "",
    "| max_model_len | 结果 | 耗时(s) | 备注 |",
    "|---|---|---:|---|",
]
for row in rows:
    lines.append("| `%s` | `%s` | %s | %s |" % (
        row["max_model_len"], row["result"], row["seconds"] or "—", row["detail"] or "—"))
lines += [
    "",
    "## 显存占用",
    "",
    "每次尝试前后与收尾的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`。",
    "",
    "## 备注",
    "",
    "- 成功后容器保留运行，供 `smoke+quick` 轮复用。",
    "- 各候选启动日志见 `evidence/server-<max_model_len>.log`。",
]
(run_path / "deployment.md").write_text("\n".join(lines) + "\n")
print("boundary=%s attempts=%s" % (boundary or "none", len(rows)))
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
  docker logs "$container" >"$run_dir/evidence/server-final.log" 2>&1 || true
  docker inspect "$container" >"$run_dir/evidence/container-inspect.json" 2>&1 || true
  sample_gpu "扫描结束（after_search）"
  extract
  echo "Finished $(date -Is) status_exit=$original_exit"
}

if [[ "${EXTRACT_ONLY:-0}" == "1" ]]; then
  extract
  echo "re-extracted at $(date -Is)"
  exit 0
fi

trap cleanup EXIT
trap 'exit 130' INT TERM

mkdir -p "$run_dir/evidence"
sample_gpu "测试前（before_test）"

try_boot() {
  local L=$1
  stop_container
  sample_gpu "尝试前（before_attempt_$L）"
  MAX_MODEL_LEN=$L SPEC_TOKENS=$spec_tokens OFFLOAD_GB=$offload_gb LOG=$log \
    bash "/home/gb3admin/my-llm-benchmark/$start_script"
  local started=$(date +%s)
  if ! docker inspect "$container" >/dev/null 2>&1; then
    echo "$L	failed_startup	0	container_not_created" >>"$attempts"
    return 1
  fi
  local result=exited
  for ((attempt=0; attempt<boot_timeout_s/5; attempt++)); do
    if curl -fsS --max-time 5 "$api/v1/models" >"$run_dir/evidence/models-$L.json" 2>/dev/null; then
      result=ready; break
    fi
    if [[ $(docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null) == false ]]; then
      result=exited; break
    fi
    sleep 5
  done
  local elapsed=$(( $(date +%s) - started ))
  docker logs "$container" >"$run_dir/evidence/server-$L.log" 2>&1 || true
  local detail
  detail=$(python3 - "$run_dir/evidence/server-$L.log" <<'PY'
import re, sys
try:
    text = open(sys.argv[1], errors="replace").read()
except OSError:
    text = ""
kv = re.findall(r"Available KV cache memory:\s*([\d.]+)", text, re.I)
err = re.findall(r"ValueError:\s*([^\n]+)", text, re.I)
oom = "load_oom" if "OutOfMemoryError" in text else ""
bits = []
if kv:
    bits.append("kv=" + kv[-1] + "GiB")
if err:
    bits.append(err[-1][:60])
if oom:
    bits.append(oom)
print("; ".join(bits))
PY
)
  if [[ $result == ready ]]; then
    echo "$L	ready	$elapsed	$detail" >>"$attempts"
    sample_gpu "就绪（ready_$L）"
    return 0
  fi
  echo "$L	$result	$elapsed	$detail" >>"$attempts"
  sample_gpu "失败后（after_attempt_$L）"
  [[ $detail == *load_oom* ]] && return 2
  return 1
}

for L in $candidates; do
  echo "=== trying MAX_MODEL_LEN=$L ==="
  for ((r=0; r<=retries; r++)); do
    try_boot "$L"
    rc=$?
    [[ $rc -ne 2 ]] && break
    echo "load-time OOM on $L, retry $((r+1))/$retries"
    sleep 10
  done
  if [[ $rc -eq 0 ]]; then
    echo "boundary found: $L"
    break
  fi
done

exit 0
