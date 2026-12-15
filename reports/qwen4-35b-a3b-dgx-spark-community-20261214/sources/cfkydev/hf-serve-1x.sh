#!/usr/bin/env bash
set -euo pipefail

# Reproducible 1x NVIDIA DGX Spark (GB10 sm_121) Launcher for Qwen4-35B-A3B
# Runs the exact same mixed-precision checkpoint, SM121 CUDA/Triton kernels, and
# DFlash2 speculative stack on a single DGX Spark (TP=1, zero NCCL/RoCE needed).
#
# Usage:
#   MODEL_DIR=/path/to/Qwen4-35B-A3B-NVFP4-DGX-Spark \
#   DRAFT_MODEL_DIR=/path/to/Qwen4-35B-A3B-Dflash2 \
#   ./serve_1x_spark.sh {start|stop|status|logs [lines]}
#
# Optional config file: create `.env.1x` next to this script or pass `ENV_FILE=/path/to/file`.
# (Does NOT auto-source the 2x Spark `.env` so 2x memory settings do not OOM a 1x node.)

ACTION="${1:-status}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

DRAFT_VOCAB_EXPLICIT=0
if [[ -n "${DRAFT_VOCAB_IDS+x}" ]]; then
  DRAFT_VOCAB_EXPLICIT=1
fi

if [[ -n "${ENV_FILE:-}" ]]; then
  if [[ ! -f "${ENV_FILE}" ]]; then
    echo "ERROR: Missing ENV_FILE: ${ENV_FILE}" >&2
    exit 2
  fi
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
elif [[ -f "${SCRIPT_DIR}/.env.1x" ]]; then
  # shellcheck disable=SC1090
  source "${SCRIPT_DIR}/.env.1x"
fi

CONTAINER_NAME="${CONTAINER_NAME:-qwen4-1xspark}"
IMAGE="${IMAGE:-lmsysorg/sglang:qwen4}"
SERVED_NAME="${SERVED_NAME:-Qwen4-35B-A3B-NVFP4}"
BIND_HOST="${BIND_HOST:-0.0.0.0}"
HTTP_PORT="${HTTP_PORT:-8888}"
API_KEY="${API_KEY:-}"
ADMIN_API_KEY="${ADMIN_API_KEY:-}"

MODEL_DIR="${MODEL_DIR:-${SCRIPT_DIR}}"
DRAFT_MODEL_DIR="${DRAFT_MODEL_DIR:-${SCRIPT_DIR}/../Qwen4-35B-A3B-Dflash2}"
DEFAULT_DRAFT_VOCAB_IDS="${MODEL_DIR}/draft_vocab_ids.json"
DRAFT_VOCAB_IDS="${DRAFT_VOCAB_IDS:-${DEFAULT_DRAFT_VOCAB_IDS}}"
CACHE_ROOT="${CACHE_ROOT:-/var/tmp/qwen4-1xspark-cache}"

MEM_FRACTION_STATIC="${MEM_FRACTION_STATIC:-0.82}"
MAX_TOTAL_TOKENS="${MAX_TOTAL_TOKENS:-524288}"
MAX_MAMBA_CACHE_SIZE="${MAX_MAMBA_CACHE_SIZE:-128}"
MAX_RUNNING_REQUESTS="${MAX_RUNNING_REQUESTS:-16}"
CUDA_GRAPH_MAX_BS_DECODE="${CUDA_GRAPH_MAX_BS_DECODE:-16}"
CUDA_GRAPH_MAX_BS_PREFILL="${CUDA_GRAPH_MAX_BS_PREFILL:-64}"
CONTEXT_LENGTH="${CONTEXT_LENGTH:-65536}"
CHUNKED_PREFILL_SIZE="${CHUNKED_PREFILL_SIZE:-4096}"
CPUSET_CPUS="${CPUSET_CPUS:-5-9,15-19}"
READY_TIMEOUT_S="${READY_TIMEOUT_S:-600}"

# Optional kernel toggles (all enabled by default for the verified SM121 stack)
QWEN4_QUANTIZE_DFLASH_W4A16="${QWEN4_QUANTIZE_DFLASH_W4A16:-1}"
QWEN4_INT8_HC_MIX="${QWEN4_INT8_HC_MIX:-1}"
QWEN4_FP8_HC_MIX="${QWEN4_FP8_HC_MIX:-0}"
QWEN4_BF16_SPLITK_HC_MIX="${QWEN4_BF16_SPLITK_HC_MIX:-1}"
QWEN4_SM121_SMALL_GEMM="${QWEN4_SM121_SMALL_GEMM:-1}"
QWEN4_SM121_HC_COMBINE_NORM="${QWEN4_SM121_HC_COMBINE_NORM:-1}"
QWEN4_SM121_GDN_NORM_FP8="${QWEN4_SM121_GDN_NORM_FP8:-1}"
# Opt-in on 1x Spark (~18 GB extra weight view); 2x Spark defaults to 1 (~9 GB/rank)
QWEN4_HYBRID_CUTLASS_PREFILL_MOE="${QWEN4_HYBRID_CUTLASS_PREFILL_MOE:-0}"
QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M="${QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M:-256}"
SGLANG_GDN_REPLAYSSM_VERIFY_NUM_STAGES="${SGLANG_GDN_REPLAYSSM_VERIFY_NUM_STAGES:-3}"
SGLANG_CAMPAIGN_GDN_VERIFY_WARPS="${SGLANG_CAMPAIGN_GDN_VERIFY_WARPS:-2}"
SGLANG_CAMPAIGN_GDN_DEFER_FOLD="${SGLANG_CAMPAIGN_GDN_DEFER_FOLD:-1}"
SGLANG_CAMPAIGN_PUBLISH_EARLY="${SGLANG_CAMPAIGN_PUBLISH_EARLY:-1}"
SGLANG_CAMPAIGN_EG1_GRAPH_B="${SGLANG_CAMPAIGN_EG1_GRAPH_B:-1}"
SGLANG_CAMPAIGN_SWA_FAST_PLAN="${SGLANG_CAMPAIGN_SWA_FAST_PLAN:-1}"
SGLANG_CAMPAIGN_QSA_GATHER="${SGLANG_CAMPAIGN_QSA_GATHER:-1}"
SGLANG_CAMPAIGN_MS1="${SGLANG_CAMPAIGN_MS1:-1}"
SGLANG_CAMPAIGN_FAST_ALIGN="${SGLANG_CAMPAIGN_FAST_ALIGN:-1}"
SGLANG_CAMPAIGN_MOE_WS="${SGLANG_CAMPAIGN_MOE_WS:-1}"
SGLANG_CAMPAIGN_SPARSE_VERIFY="${SGLANG_CAMPAIGN_SPARSE_VERIFY:-1}"
SGLANG_CAMPAIGN_SMP2="${SGLANG_CAMPAIGN_SMP2:-1}"
SGLANG_CAMPAIGN_VL1_TAU="${SGLANG_CAMPAIGN_VL1_TAU:-0.11}"
QWEN4_SCREENED_LM_HEAD="${QWEN4_SCREENED_LM_HEAD:-1}"
QWEN4_SCREENED_LM_HEAD_BITS="${QWEN4_SCREENED_LM_HEAD_BITS:-4}"

PROBE_HOST="${BIND_HOST}"
if [[ "$PROBE_HOST" == "0.0.0.0" || "$PROBE_HOST" == "::" ]]; then
  PROBE_HOST="127.0.0.1"
fi

PATCH_SPECS=(
  "kernels/hc_mix_sm121.cu:/sgl-workspace/sglang/python/sglang/kernels/ops/gemm/hc_mix_sm121.cu"
  "kernels/qwen4_sm121_ops.cu:/sgl-workspace/sglang/python/sglang/kernels/ops/gemm/qwen4_sm121_ops.cu"
  "patches/hc_mix_sm121.py:/sgl-workspace/sglang/python/sglang/kernels/ops/gemm/hc_mix.py"
  "patches/qsa_sm121.py:/sgl-workspace/sglang/python/sglang/srt/layers/attention/qsa/sparse_attn.py"
  "patches/qwen4_sm121_sitecustomize.py:/opt/sglang/lib/python3.12/site-packages/sitecustomize.py"
  "patches/screened_lm_head.py:/opt/sglang/lib/python3.12/site-packages/screened_lm_head.py"
  "patches/lossless/lossless_sglang.patch:/patches/lossless_sglang.patch"
  "patches/lossless/data/vl3_models.pt:/patches/vl3_models.pt"
  "patches/lossless/sglang/srt/layers/attention/qsa/campaign_qsa_gather.py:/sgl-workspace/sglang/python/sglang/srt/layers/attention/qsa/campaign_qsa_gather.py"
  "patches/lossless/sglang/kernels/ops/speculative/campaign_sparse_verify.py:/sgl-workspace/sglang/python/sglang/kernels/ops/speculative/campaign_sparse_verify.py"
  "patches/lossless/sglang/srt/layers/moe/campaign_ms1.py:/sgl-workspace/sglang/python/sglang/srt/layers/moe/campaign_ms1.py"
  "patches/lossless/sglang/srt/layers/moe/campaign_vl1.py:/sgl-workspace/sglang/python/sglang/srt/layers/moe/campaign_vl1.py"
  "patches/lossless/sglang/srt/layers/moe/campaign_vl3.py:/sgl-workspace/sglang/python/sglang/srt/layers/moe/campaign_vl3.py"
  "patches/lossless/sglang/srt/speculative/campaign_eg1.py:/sgl-workspace/sglang/python/sglang/srt/speculative/campaign_eg1.py"
)

cmd_stop() {
  if docker inspect "${CONTAINER_NAME}" >/dev/null 2>&1; then
    docker stop -t 15 "${CONTAINER_NAME}" >/dev/null 2>&1 || docker kill "${CONTAINER_NAME}" >/dev/null 2>&1 || true
    docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
    echo "Removed ${CONTAINER_NAME}"
  fi
}

cmd_start() {
  cmd_stop
  docker image inspect "${IMAGE}" >/dev/null
  test -f "${MODEL_DIR}/config.json" || { echo "ERROR: Missing ${MODEL_DIR}/config.json" >&2; exit 2; }
  test -f "${DRAFT_MODEL_DIR}/config.json" || { echo "ERROR: Missing ${DRAFT_MODEL_DIR}/config.json" >&2; exit 2; }
  if command -v ss >/dev/null 2>&1 && ss -ltn | grep -q ":${HTTP_PORT} "; then
    echo "ERROR: HTTP_PORT ${HTTP_PORT} already in use" >&2
    exit 1
  fi

  mkdir -p "${CACHE_ROOT}/triton" "${CACHE_ROOT}/flashinfer" "${CACHE_ROOT}/sglang" "${CACHE_ROOT}/profile"

  local patch_flags=()
  for spec in "${PATCH_SPECS[@]}"; do
    local rel="${spec%%:*}"
    local dst="${spec#*:}"
    test -f "${SCRIPT_DIR}/${rel}" || { echo "ERROR: Missing ${SCRIPT_DIR}/${rel}" >&2; exit 2; }
    patch_flags+=(-v "${SCRIPT_DIR}/${rel}:${dst}:ro")
  done

  local vocab_flags=()
  if [[ -n "${DRAFT_VOCAB_IDS}" ]]; then
    if [[ -f "${DRAFT_VOCAB_IDS}" ]]; then
      vocab_flags+=(-v "${DRAFT_VOCAB_IDS}:/draft_vocab_ids.json:ro" -e "QWEN4_DFLASH_VOCAB_IDS=/draft_vocab_ids.json")
    elif [[ "$DRAFT_VOCAB_EXPLICIT" -eq 1 || "${DRAFT_VOCAB_IDS}" != "${DEFAULT_DRAFT_VOCAB_IDS}" ]]; then
      echo "ERROR: Missing DRAFT_VOCAB_IDS=${DRAFT_VOCAB_IDS}" >&2
      exit 2
    else
      echo "WARN: ${DRAFT_VOCAB_IDS} not found; launching without pruned draft vocab head."
    fi
  fi

  local extra_server_args=()
  [[ -n "${API_KEY}" ]] && extra_server_args+=(--api-key "${API_KEY}")
  [[ -n "${ADMIN_API_KEY}" ]] && extra_server_args+=(--admin-api-key "${ADMIN_API_KEY}")

  local cpuset_flags=()
  [[ -n "${CPUSET_CPUS}" ]] && cpuset_flags=(--cpuset-cpus="${CPUSET_CPUS}")

  local vl_env_flags=()
  if [[ "${SGLANG_CAMPAIGN_VL1_TAU}" != "0" ]]; then
    vl_env_flags+=(-e "SGLANG_CAMPAIGN_VL1_TAU=${SGLANG_CAMPAIGN_VL1_TAU}" -e "SGLANG_CAMPAIGN_VL3_MODEL=/patches/vl3_models.pt")
  fi

  echo "=== Starting 1x DGX Spark Qwen4 server (${CONTAINER_NAME} on ${BIND_HOST}:${HTTP_PORT}) ==="
  docker run --gpus all -d --name "${CONTAINER_NAME}" --restart no \
    --network host --ipc host --shm-size 16g \
    --ulimit memlock=-1:-1 --cap-add IPC_LOCK \
    "${cpuset_flags[@]+"${cpuset_flags[@]}"}" \
    -v "${MODEL_DIR}:/model:ro" \
    -v "${DRAFT_MODEL_DIR}:/draft_model:ro" \
    -v "${CACHE_ROOT}/triton:/cache/triton" \
    -v "${CACHE_ROOT}/flashinfer:/cache/flashinfer" \
    -v "${CACHE_ROOT}/sglang:/root/.cache/sglang" \
    -v "${CACHE_ROOT}/profile:/cache/profile" \
    "${patch_flags[@]+"${patch_flags[@]}"}" \
    "${vocab_flags[@]+"${vocab_flags[@]}"}" \
    -e "TORCH_CUDA_ARCH_LIST=12.1a" \
    -e "FLASHINFER_CUDA_ARCH_LIST=12.1a" \
    -e "FLASHINFER_DISABLE_VERSION_CHECK=1" \
    -e "MAX_JOBS=1" \
    -e "FLASHINFER_NVCC_THREADS=1" \
    -e "TORCHINDUCTOR_COMPILE_THREADS=1" \
    -e "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True" \
    -e "TRITON_CACHE_DIR=/cache/triton" \
    -e "FLASHINFER_WORKSPACE_BASE=/cache/flashinfer" \
    -e "SGLANG_TORCH_PROFILER_DIR=/cache/profile" \
    -e "SGLANG_ENABLE_JIT_DEEPGEMM=false" \
    -e "QWEN4_QUANTIZE_DFLASH_W4A16=${QWEN4_QUANTIZE_DFLASH_W4A16}" \
    -e "QWEN4_INT8_HC_MIX=${QWEN4_INT8_HC_MIX}" \
    -e "QWEN4_FP8_HC_MIX=${QWEN4_FP8_HC_MIX}" \
    -e "QWEN4_BF16_SPLITK_HC_MIX=${QWEN4_BF16_SPLITK_HC_MIX}" \
    -e "QWEN4_SM121_SMALL_GEMM=${QWEN4_SM121_SMALL_GEMM}" \
    -e "QWEN4_SM121_HC_COMBINE_NORM=${QWEN4_SM121_HC_COMBINE_NORM}" \
    -e "QWEN4_SM121_GDN_NORM_FP8=${QWEN4_SM121_GDN_NORM_FP8}" \
    -e "QWEN4_HYBRID_CUTLASS_PREFILL_MOE=${QWEN4_HYBRID_CUTLASS_PREFILL_MOE}" \
    -e "QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M=${QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M}" \
    -e "SGLANG_GDN_REPLAYSSM_VERIFY_NUM_STAGES=${SGLANG_GDN_REPLAYSSM_VERIFY_NUM_STAGES}" \
    -e "SGLANG_CAMPAIGN_GDN_VERIFY_WARPS=${SGLANG_CAMPAIGN_GDN_VERIFY_WARPS}" \
    -e "SGLANG_CAMPAIGN_GDN_DEFER_FOLD=${SGLANG_CAMPAIGN_GDN_DEFER_FOLD}" \
    -e "SGLANG_CAMPAIGN_PUBLISH_EARLY=${SGLANG_CAMPAIGN_PUBLISH_EARLY}" \
    -e "SGLANG_CAMPAIGN_EG1_GRAPH_B=${SGLANG_CAMPAIGN_EG1_GRAPH_B}" \
    -e "SGLANG_CAMPAIGN_SWA_FAST_PLAN=${SGLANG_CAMPAIGN_SWA_FAST_PLAN}" \
    -e "SGLANG_CAMPAIGN_QSA_GATHER=${SGLANG_CAMPAIGN_QSA_GATHER}" \
    -e "SGLANG_CAMPAIGN_MS1=${SGLANG_CAMPAIGN_MS1}" \
    -e "SGLANG_CAMPAIGN_FAST_ALIGN=${SGLANG_CAMPAIGN_FAST_ALIGN}" \
    -e "SGLANG_CAMPAIGN_MOE_WS=${SGLANG_CAMPAIGN_MOE_WS}" \
    -e "SGLANG_CAMPAIGN_SPARSE_VERIFY=${SGLANG_CAMPAIGN_SPARSE_VERIFY}" \
    -e "SGLANG_CAMPAIGN_SMP2=${SGLANG_CAMPAIGN_SMP2}" \
    -e "QWEN4_SCREENED_LM_HEAD=${QWEN4_SCREENED_LM_HEAD}" \
    -e "QWEN4_SCREENED_LM_HEAD_BITS=${QWEN4_SCREENED_LM_HEAD_BITS}" \
    "${vl_env_flags[@]+"${vl_env_flags[@]}"}" \
    -e "HF_HUB_OFFLINE=1" \
    -e "TRANSFORMERS_OFFLINE=1" \
    --entrypoint bash "${IMAGE}" \
    -lc 'git -C /sgl-workspace/sglang/python apply /patches/lossless_sglang.patch && exec python3 "$@"' _ \
    -m sglang.launch_server \
    --model-path /model \
    --served-model-name "${SERVED_NAME}" \
    --host "${BIND_HOST}" \
    --port "${HTTP_PORT}" \
    --tp-size 1 \
    --mem-fraction-static "${MEM_FRACTION_STATIC}" \
    --max-total-tokens "${MAX_TOTAL_TOKENS}" \
    --max-mamba-cache-size "${MAX_MAMBA_CACHE_SIZE}" \
    --max-running-requests "${MAX_RUNNING_REQUESTS}" \
    --cuda-graph-max-bs-decode "${CUDA_GRAPH_MAX_BS_DECODE}" \
    --cuda-graph-max-bs-prefill "${CUDA_GRAPH_MAX_BS_PREFILL}" \
    --context-length "${CONTEXT_LENGTH}" \
    --chunked-prefill-size "${CHUNKED_PREFILL_SIZE}" \
    --no-ple-offload-embedding \
    --speculative-algorithm DFLASH \
    --speculative-draft-model-path /draft_model \
    --speculative-dflash-block-size 8 \
    --speculative-draft-kv-cache-dtype bf16 \
    --speculative-use-block-verification \
    --enable-linear-replayssm-spec \
    --linear-replayssm-cache-len 32 \
    --mamba-track-interval 1024 \
    --hybrid-cache-checkpoints-level 3 \
    --sleep-on-idle \
    --trust-remote-code \
    --reasoning-parser qwen4 \
    --tool-call-parser qwen4 \
    --enable-metrics \
    --enable-cache-report \
    --stream-response-default-include-usage \
    "${extra_server_args[@]+"${extra_server_args[@]}"}"

  local curl_auth=()
  [[ -n "${API_KEY}" ]] && curl_auth=(-H "Authorization: Bearer ${API_KEY}")

  echo "=== Waiting for http://${PROBE_HOST}:${HTTP_PORT}/health (timeout=${READY_TIMEOUT_S}s) ==="
  local deadline=$(( $(date +%s) + READY_TIMEOUT_S ))
  while true; do
    local up
    up=$(docker inspect -f '{{.State.Running}}' "${CONTAINER_NAME}" 2>/dev/null || echo false)
    if [[ "$up" != "true" ]]; then
      echo "ERROR: ${CONTAINER_NAME} exited during startup" >&2
      docker logs --tail 80 "${CONTAINER_NAME}" >&2 || true
      exit 1
    fi
    if curl -fsS -m 5 "http://${PROBE_HOST}:${HTTP_PORT}/health" >/dev/null 2>&1 \
      && curl -fsS -m 5 "${curl_auth[@]+"${curl_auth[@]}"}" "http://${PROBE_HOST}:${HTTP_PORT}/v1/models" | grep -Fq "${SERVED_NAME}"; then
      break
    fi
    if [[ "$(date +%s)" -ge "$deadline" ]]; then
      echo "ERROR: Timed out after ${READY_TIMEOUT_S}s" >&2
      docker logs --tail 80 "${CONTAINER_NAME}" >&2 || true
      exit 1
    fi
    sleep 5
  done

  local smoke_out
  smoke_out=$(curl -fsS -m 30 "${curl_auth[@]+"${curl_auth[@]}"}" -H "Content-Type: application/json" \
    -d "{\"model\":\"${SERVED_NAME}\",\"messages\":[{\"role\":\"user\",\"content\":\"Compute 17 * 23 and output ONLY the integer.\"}],\"max_tokens\":16,\"temperature\":0.0,\"chat_template_kwargs\":{\"enable_thinking\":false}}" \
    "http://${PROBE_HOST}:${HTTP_PORT}/v1/chat/completions")
  echo "Smoke completion OK: $(echo "$smoke_out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(repr(d["choices"][0]["message"]["content"]), "usage=", d.get("usage"))')"

  local avail_mem
  avail_mem=$(LC_ALL=C awk '/^MemAvailable:/ {printf "%.2f", $2/1024/1024}' /proc/meminfo)
  echo "=== READY (1x DGX Spark) | MemAvailable=${avail_mem} GiB | http://${PROBE_HOST}:${HTTP_PORT} ==="
}

cmd_status() {
  local curl_auth=()
  [[ -n "${API_KEY}" ]] && curl_auth=(-H "Authorization: Bearer ${API_KEY}")
  docker ps -a --filter "name=${CONTAINER_NAME}" --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
  LC_ALL=C awk '/^MemAvailable:/ {printf "MemAvailable=%.2f GiB\n", $2/1024/1024}' /proc/meminfo
  curl -fsS -m 5 "${curl_auth[@]+"${curl_auth[@]}"}" "http://${PROBE_HOST}:${HTTP_PORT}/v1/models" 2>/dev/null || echo "API not responding on :${HTTP_PORT}"
}

cmd_logs() {
  docker logs --tail "${1:-100}" "${CONTAINER_NAME}" 2>&1 || true
}

case "$ACTION" in
  start) cmd_start ;;
  stop) cmd_stop ;;
  status) cmd_status ;;
  logs) cmd_logs "${2:-100}" ;;
  *)
    echo "Usage: $0 {start|stop|status|logs [lines]}" >&2
    exit 2
    ;;
esac
