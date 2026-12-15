#!/usr/bin/env bash
set -euo pipefail

# Reproducible 2x NVIDIA DGX Spark (GB10 sm_121) Launcher for Qwen4-35B-A3B
# Stack:
#   - Target:  Tier-1 FP8_BLOCK_SCALES [128,128] + FP8 lm_head + exact BF16 KV / FP32 GDN
#   - Draft:   RadixArk/Qwen4-35B-A3B-Dflash2 (block_size=8, bf16 draft KV, block verify) +
#              in-place W4A16_NVFP4 draft quantization (3.56x smaller), replicated aux fc,
#              packed single-shot draft AllGather, optional 50/50 TP-balanced 40,960-vocab pruned head
#   - Kernels: Block-wise symmetric INT8 split-K hc_mix (K=256/R=64), lossless fused
#              hc_combine + grouped_gemma_rmsnorm, lossless SM121 small-M BF16 GEMM,
#              fused GDN gated RMSNorm+FP8, and QSA (32,2,2) chunk prefill
#   - RoCE:    Dual-rail IB HCA, NCCL_PROTO=LL,Simple (^LL128), 2..4 channels, 2M buffsize,
#              QPS=2 + split-on-QPs + PCI relaxed ordering
#
# Usage:
#   cp .env.example .env && $EDITOR .env
#   ./serve.sh {start|stop|status|logs [head|worker|both] [lines]}

ACTION="${1:-status}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-${SCRIPT_DIR}/.env}"

# Remember whether the caller explicitly passed DRAFT_VOCAB_IDS in the environment
DRAFT_VOCAB_EXPLICIT=0
if [[ -n "${DRAFT_VOCAB_IDS+x}" ]]; then
  DRAFT_VOCAB_EXPLICIT=1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Missing config file: ${ENV_FILE}" >&2
  echo "Run: cp ${SCRIPT_DIR}/.env.example ${SCRIPT_DIR}/.env && \$EDITOR ${SCRIPT_DIR}/.env" >&2
  exit 2
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

# Fallbacks for all optional knobs so partial .env files never trip `set -u`
HEAD_SSH="${HEAD_SSH:-}"
WORKER_SSH="${WORKER_SSH:?ERROR: WORKER_SSH must be set in ${ENV_FILE}}"
HEAD_SCP_HOST="${HEAD_SCP_HOST:-spark-node0}"
HEAD_SCP_OPTS="${HEAD_SCP_OPTS:-}"
WORKER_SCP_HOST="${WORKER_SCP_HOST:-spark-node1}"
WORKER_SCP_OPTS="${WORKER_SCP_OPTS:-}"

HEAD_IP="${HEAD_IP:?ERROR: HEAD_IP must be set in ${ENV_FILE}}"
WORKER_IP="${WORKER_IP:?ERROR: WORKER_IP must be set in ${ENV_FILE}}"
ROCE_IFACE="${ROCE_IFACE:-enp1s0f0np0}"
ROCE_SUBNET="${ROCE_SUBNET:-192.168.100.0/24}"
NCCL_IB_HCA="${NCCL_IB_HCA:-rocep1s0f0,roceP2p1s0f0}"
NCCL_IB_GID_INDEX="${NCCL_IB_GID_INDEX:-3}"

DIST_PORT="${DIST_PORT:-25000}"
BIND_HOST="${BIND_HOST:-0.0.0.0}"
HTTP_PORT="${HTTP_PORT:-8888}"
PUBLIC_URL="${PUBLIC_URL:-http://${HEAD_IP}:${HTTP_PORT}}"
API_KEY="${API_KEY:-}"
ADMIN_API_KEY="${ADMIN_API_KEY:-}"

MODEL_DIR="${MODEL_DIR:?ERROR: MODEL_DIR must be set in ${ENV_FILE}}"
DRAFT_MODEL_DIR="${DRAFT_MODEL_DIR:?ERROR: DRAFT_MODEL_DIR must be set in ${ENV_FILE}}"
DEFAULT_DRAFT_VOCAB_IDS="${MODEL_DIR}/draft_vocab_ids.json"
DRAFT_VOCAB_IDS="${DRAFT_VOCAB_IDS:-${DEFAULT_DRAFT_VOCAB_IDS}}"
CACHE_ROOT="${CACHE_ROOT:-/var/tmp/qwen4-2xspark-cache}"

IMAGE="${IMAGE:-lmsysorg/sglang:qwen4}"
SERVED_NAME="${SERVED_NAME:-Qwen4-35B-A3B-NVFP4}"
HEAD_CONTAINER="${HEAD_CONTAINER:-qwen4-2xspark-head}"
WORKER_CONTAINER="${WORKER_CONTAINER:-qwen4-2xspark-worker}"

MEM_FRACTION_STATIC="${MEM_FRACTION_STATIC:-0.86}"
MAX_TOTAL_TOKENS="${MAX_TOTAL_TOKENS:-786432}"
MAX_MAMBA_CACHE_SIZE="${MAX_MAMBA_CACHE_SIZE:-256}"
MAX_RUNNING_REQUESTS="${MAX_RUNNING_REQUESTS:-32}"
CUDA_GRAPH_MAX_BS_DECODE="${CUDA_GRAPH_MAX_BS_DECODE:-32}"
CUDA_GRAPH_MAX_BS_PREFILL="${CUDA_GRAPH_MAX_BS_PREFILL:-128}"
CONTEXT_LENGTH="${CONTEXT_LENGTH:-65536}"
CHUNKED_PREFILL_SIZE="${CHUNKED_PREFILL_SIZE:-4096}"
CPUSET_CPUS="${CPUSET_CPUS:-5-9,15-19}"

MIN_DISK_GB="${MIN_DISK_GB:-35}"
MIN_HEAD_AVAIL_PRE_GIB="${MIN_HEAD_AVAIL_PRE_GIB:-38}"
MIN_WORKER_AVAIL_PRE_GIB="${MIN_WORKER_AVAIL_PRE_GIB:-38}"
MIN_HEAD_AVAIL_POST_GIB="${MIN_HEAD_AVAIL_POST_GIB:-10}"
MIN_WORKER_AVAIL_POST_GIB="${MIN_WORKER_AVAIL_POST_GIB:-10}"
READY_TIMEOUT_S="${READY_TIMEOUT_S:-900}"

NCCL_PROTO="${NCCL_PROTO:-LL,Simple}"
NCCL_MIN_NCHANNELS="${NCCL_MIN_NCHANNELS:-2}"
NCCL_MAX_NCHANNELS="${NCCL_MAX_NCHANNELS:-4}"
NCCL_BUFFSIZE="${NCCL_BUFFSIZE:-2097152}"

# Optional kernel toggles (all enabled by default for the verified SM121 stack)
QWEN4_QUANTIZE_DFLASH_W4A16="${QWEN4_QUANTIZE_DFLASH_W4A16:-1}"
QWEN4_INT8_HC_MIX="${QWEN4_INT8_HC_MIX:-1}"
QWEN4_FP8_HC_MIX="${QWEN4_FP8_HC_MIX:-0}"
QWEN4_BF16_SPLITK_HC_MIX="${QWEN4_BF16_SPLITK_HC_MIX:-1}"
QWEN4_SM121_SMALL_GEMM="${QWEN4_SM121_SMALL_GEMM:-1}"
QWEN4_SM121_HC_COMBINE_NORM="${QWEN4_SM121_HC_COMBINE_NORM:-1}"
QWEN4_SM121_GDN_NORM_FP8="${QWEN4_SM121_GDN_NORM_FP8:-1}"
QWEN4_HYBRID_CUTLASS_PREFILL_MOE="${QWEN4_HYBRID_CUTLASS_PREFILL_MOE:-1}"
QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M="${QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M:-256}"
QWEN4_B12X_ROCE_AR="${QWEN4_B12X_ROCE_AR:-1}"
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

PROBE_HOST="${BIND_HOST}"
if [[ "$PROBE_HOST" == "0.0.0.0" || "$PROBE_HOST" == "::" ]]; then
  PROBE_HOST="127.0.0.1"
fi

USE_DRAFT_VOCAB=0

PATCH_SPECS=(
  "kernels/hc_mix_sm121.cu:/sgl-workspace/sglang/python/sglang/kernels/ops/gemm/hc_mix_sm121.cu"
  "kernels/qwen4_sm121_ops.cu:/sgl-workspace/sglang/python/sglang/kernels/ops/gemm/qwen4_sm121_ops.cu"
  "patches/hc_mix_sm121.py:/sgl-workspace/sglang/python/sglang/kernels/ops/gemm/hc_mix.py"
  "patches/qsa_sm121.py:/sgl-workspace/sglang/python/sglang/srt/layers/attention/qsa/sparse_attn.py"
  "patches/qwen4_sm121_sitecustomize.py:/opt/sglang/lib/python3.12/site-packages/sitecustomize.py"
  "patches/b12x_roce_ar.py:/opt/sglang/lib/python3.12/site-packages/b12x_roce_ar.py"
  "patches/lossless/lossless_sglang.patch:/patches/lossless_sglang.patch"
  "patches/lossless/data/vl3_models.pt:/patches/vl3_models.pt"
  "patches/lossless/sglang/srt/layers/attention/qsa/campaign_qsa_gather.py:/sgl-workspace/sglang/python/sglang/srt/layers/attention/qsa/campaign_qsa_gather.py"
  "patches/lossless/sglang/kernels/ops/speculative/campaign_sparse_verify.py:/sgl-workspace/sglang/python/sglang/kernels/ops/speculative/campaign_sparse_verify.py"
  "patches/lossless/sglang/srt/layers/moe/campaign_ms1.py:/sgl-workspace/sglang/python/sglang/srt/layers/moe/campaign_ms1.py"
  "patches/lossless/sglang/srt/layers/moe/campaign_vl1.py:/sgl-workspace/sglang/python/sglang/srt/layers/moe/campaign_vl1.py"
  "patches/lossless/sglang/srt/layers/moe/campaign_vl3.py:/sgl-workspace/sglang/python/sglang/srt/layers/moe/campaign_vl3.py"
  "patches/lossless/sglang/srt/speculative/campaign_eg1.py:/sgl-workspace/sglang/python/sglang/srt/speculative/campaign_eg1.py"
)

run_head() {
  if [[ -z "${HEAD_SSH:-}" ]]; then
    bash -lc "$1"
  else
    # shellcheck disable=SC2086
    ${HEAD_SSH} "$1"
  fi
}

run_worker() {
  # shellcheck disable=SC2086
  ${WORKER_SSH} "$1"
}

validate_abs_path() {
  local label="$1"
  local val="$2"
  if [[ "$val" != /* ]]; then
    echo "ERROR: ${label} must be an absolute Linux path (got: ${val})" >&2
    exit 2
  fi
}

mem_avail_gib() {
  local role="$1"
  local runner="run_head"
  [[ "$role" == "worker" ]] && runner="run_worker"
  "$runner" "LC_ALL=C awk '/^MemAvailable:/ {printf \"%.2f\", \$2/1024/1024}' /proc/meminfo"
}

lt_float() {
  LC_ALL=C awk -v a="$1" -v b="$2" 'BEGIN {exit !(a < b)}'
}

curl_auth_flag() {
  if [[ -n "${API_KEY:-}" ]]; then
    printf -- "-H 'Authorization: Bearer %s'" "$API_KEY"
  fi
}

stop_containers() {
  echo "=== Stopping Qwen4 serving containers on Rank 0 & Rank 1 ==="
  run_head "
    set -euo pipefail
    if docker inspect '${HEAD_CONTAINER}' >/dev/null 2>&1; then
      docker stop -t 15 '${HEAD_CONTAINER}' >/dev/null 2>&1 || docker kill '${HEAD_CONTAINER}' >/dev/null 2>&1 || true
      docker rm -f '${HEAD_CONTAINER}' >/dev/null 2>&1 || true
      echo 'Removed ${HEAD_CONTAINER} on Rank 0'
    fi
  "
  run_worker "
    set -euo pipefail
    if docker inspect '${WORKER_CONTAINER}' >/dev/null 2>&1; then
      docker stop -t 15 '${WORKER_CONTAINER}' >/dev/null 2>&1 || docker kill '${WORKER_CONTAINER}' >/dev/null 2>&1 || true
      docker rm -f '${WORKER_CONTAINER}' >/dev/null 2>&1 || true
      echo 'Removed ${WORKER_CONTAINER} on Rank 1'
    fi
  "
}

preflight_checks() {
  echo "=== [1/5] Preflight: Paths, Disk, RAM, Models, & Patches ==="
  validate_abs_path "MODEL_DIR" "$MODEL_DIR"
  validate_abs_path "DRAFT_MODEL_DIR" "$DRAFT_MODEL_DIR"
  validate_abs_path "CACHE_ROOT" "$CACHE_ROOT"
  [[ -n "${DRAFT_VOCAB_IDS}" ]] && validate_abs_path "DRAFT_VOCAB_IDS" "$DRAFT_VOCAB_IDS"

  local head_disk worker_disk head_mem worker_mem
  head_disk=$(run_head "df -BG --output=avail / | tail -n1 | tr -dc '0-9'")
  worker_disk=$(run_worker "df -BG --output=avail / | tail -n1 | tr -dc '0-9'")
  head_mem=$(mem_avail_gib head)
  worker_mem=$(mem_avail_gib worker)

  echo "Rank 0 (head):   disk_avail=${head_disk}G, MemAvailable=${head_mem} GiB"
  echo "Rank 1 (worker): disk_avail=${worker_disk}G, MemAvailable=${worker_mem} GiB"

  if [[ "$head_disk" -lt "$MIN_DISK_GB" || "$worker_disk" -lt "$MIN_DISK_GB" ]]; then
    echo "ERROR: Root disk below ${MIN_DISK_GB}G floor (head=${head_disk}G, worker=${worker_disk}G)" >&2
    exit 1
  fi
  if lt_float "$head_mem" "$MIN_HEAD_AVAIL_PRE_GIB"; then
    echo "ERROR: Rank 0 MemAvailable ${head_mem} GiB < ${MIN_HEAD_AVAIL_PRE_GIB} GiB pre-launch floor" >&2
    exit 1
  fi
  if lt_float "$worker_mem" "$MIN_WORKER_AVAIL_PRE_GIB"; then
    echo "ERROR: Rank 1 MemAvailable ${worker_mem} GiB < ${MIN_WORKER_AVAIL_PRE_GIB} GiB pre-launch floor" >&2
    exit 1
  fi

  for spec in "${PATCH_SPECS[@]}"; do
    local rel="${spec%%:*}"
    if [[ ! -f "${SCRIPT_DIR}/${rel}" ]]; then
      echo "ERROR: Missing kernel/patch file: ${SCRIPT_DIR}/${rel}" >&2
      exit 2
    fi
  done

  run_head "
    set -euo pipefail
    docker image inspect '${IMAGE}' >/dev/null
    test -f '${MODEL_DIR}/config.json'
    test -f '${DRAFT_MODEL_DIR}/config.json'
    mkdir -p '${CACHE_ROOT}/rank0/triton' '${CACHE_ROOT}/rank0/flashinfer' '${CACHE_ROOT}/rank0/sglang' '${CACHE_ROOT}/rank0/profile' '${CACHE_ROOT}/rank0/patches'
    ss -ltn | grep -q ':${HTTP_PORT} ' && { echo 'ERROR: HTTP_PORT ${HTTP_PORT} already in use on Rank 0' >&2; exit 1; } || true
    ss -ltn | grep -q ':${DIST_PORT} ' && { echo 'ERROR: DIST_PORT ${DIST_PORT} already in use on Rank 0' >&2; exit 1; } || true
  "
  run_worker "
    set -euo pipefail
    docker image inspect '${IMAGE}' >/dev/null
    test -f '${MODEL_DIR}/config.json'
    test -f '${DRAFT_MODEL_DIR}/config.json'
    mkdir -p '${CACHE_ROOT}/rank1/triton' '${CACHE_ROOT}/rank1/flashinfer' '${CACHE_ROOT}/rank1/sglang' '${CACHE_ROOT}/rank1/profile' '${CACHE_ROOT}/rank1/patches'
  "

  # Draft vocab pruning file is optional unless explicitly overridden to a missing path
  USE_DRAFT_VOCAB=0
  if [[ -n "${DRAFT_VOCAB_IDS}" ]]; then
    local head_has_vocab worker_has_vocab
    head_has_vocab=$(run_head "test -f '${DRAFT_VOCAB_IDS}' && echo yes || echo no")
    worker_has_vocab=$(run_worker "test -f '${DRAFT_VOCAB_IDS}' && echo yes || echo no")
    if [[ "$head_has_vocab" == "yes" && "$worker_has_vocab" == "yes" ]]; then
      USE_DRAFT_VOCAB=1
    elif [[ "$DRAFT_VOCAB_EXPLICIT" -eq 1 || "${DRAFT_VOCAB_IDS}" != "${DEFAULT_DRAFT_VOCAB_IDS}" ]]; then
      echo "ERROR: DRAFT_VOCAB_IDS=${DRAFT_VOCAB_IDS} missing on head=${head_has_vocab} or worker=${worker_has_vocab}" >&2
      exit 2
    else
      echo "WARN: ${DRAFT_VOCAB_IDS} not found on both nodes; launching without pruned draft vocab head."
    fi
  fi
}

build_env_flags() {
  local node_ip="$1"
  local flags=(
    -e "SGLANG_HOST_IP=${node_ip}"
    -e "HOST_IP=${node_ip}"
    -e "SGLANG_ENABLE_TP_MEMORY_INBALANCE_CHECK=0"
    -e "GLOO_SOCKET_IFNAME=${ROCE_IFACE}"
    -e "TP_SOCKET_IFNAME=${ROCE_IFACE}"
    -e "NCCL_SOCKET_IFNAME=${ROCE_IFACE}"
    -e "NCCL_NET=IB"
    -e "NCCL_IB_DISABLE=0"
    -e "NCCL_IB_HCA=${NCCL_IB_HCA}"
    -e "NCCL_IB_GID_INDEX=${NCCL_IB_GID_INDEX}"
    -e "NCCL_IB_ROCE_VERSION_NUM=2"
    -e "NCCL_IB_ADDR_FAMILY=AF_INET"
    -e "NCCL_IB_ADDR_RANGE=${ROCE_SUBNET}"
    -e "NCCL_NET_PLUGIN=none"
    -e "NCCL_NVLS_ENABLE=0"
    -e "NCCL_CROSS_NIC=0"
    -e "NCCL_IB_MERGE_NICS=0"
    -e "NCCL_CUMEM_ENABLE=0"
    -e "NCCL_CUMEM_HOST_ENABLE=0"
    -e "NCCL_IGNORE_CPU_AFFINITY=1"
    -e "NCCL_PROTO=${NCCL_PROTO}"
    -e "NCCL_MIN_NCHANNELS=${NCCL_MIN_NCHANNELS}"
    -e "NCCL_MAX_NCHANNELS=${NCCL_MAX_NCHANNELS}"
    -e "NCCL_BUFFSIZE=${NCCL_BUFFSIZE}"
    -e "NCCL_IB_QPS_PER_CONNECTION=2"
    -e "NCCL_IB_SPLIT_DATA_ON_QPS=1"
    -e "NCCL_IB_PCI_RELAXED_ORDERING=1"
    -e "NCCL_DEBUG=WARN"
    -e "TORCH_CUDA_ARCH_LIST=12.1a"
    -e "FLASHINFER_CUDA_ARCH_LIST=12.1a"
    -e "FLASHINFER_DISABLE_VERSION_CHECK=1"
    -e "MAX_JOBS=1"
    -e "FLASHINFER_NVCC_THREADS=1"
    -e "TORCHINDUCTOR_COMPILE_THREADS=1"
    -e "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True"
    -e "TRITON_CACHE_DIR=/cache/triton"
    -e "FLASHINFER_WORKSPACE_BASE=/cache/flashinfer"
    -e "SGLANG_TORCH_PROFILER_DIR=/cache/profile"
    -e "SGLANG_ENABLE_JIT_DEEPGEMM=false"
    -e "SGLANG_OPT_DFLASH_TP_AUX_FC=0"
    -e "QWEN4_QUANTIZE_DFLASH_W4A16=${QWEN4_QUANTIZE_DFLASH_W4A16}"
    -e "QWEN4_INT8_HC_MIX=${QWEN4_INT8_HC_MIX}"
    -e "QWEN4_FP8_HC_MIX=${QWEN4_FP8_HC_MIX}"
    -e "QWEN4_BF16_SPLITK_HC_MIX=${QWEN4_BF16_SPLITK_HC_MIX}"
    -e "QWEN4_SM121_SMALL_GEMM=${QWEN4_SM121_SMALL_GEMM}"
    -e "QWEN4_SM121_HC_COMBINE_NORM=${QWEN4_SM121_HC_COMBINE_NORM}"
    -e "QWEN4_SM121_GDN_NORM_FP8=${QWEN4_SM121_GDN_NORM_FP8}"
    -e "QWEN4_HYBRID_CUTLASS_PREFILL_MOE=${QWEN4_HYBRID_CUTLASS_PREFILL_MOE}"
    -e "QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M=${QWEN4_HYBRID_CUTLASS_PREFILL_MOE_MIN_M}"
    -e "QWEN4_B12X_ROCE_AR=${QWEN4_B12X_ROCE_AR}"
    -e "B12X_ROCE_CACHE_DIR=/cache/triton/b12x_roce"
    -e "SGLANG_GDN_REPLAYSSM_VERIFY_NUM_STAGES=${SGLANG_GDN_REPLAYSSM_VERIFY_NUM_STAGES}"
    -e "SGLANG_CAMPAIGN_GDN_VERIFY_WARPS=${SGLANG_CAMPAIGN_GDN_VERIFY_WARPS}"
    -e "SGLANG_CAMPAIGN_GDN_DEFER_FOLD=${SGLANG_CAMPAIGN_GDN_DEFER_FOLD}"
    -e "SGLANG_CAMPAIGN_PUBLISH_EARLY=${SGLANG_CAMPAIGN_PUBLISH_EARLY}"
    -e "SGLANG_CAMPAIGN_EG1_GRAPH_B=${SGLANG_CAMPAIGN_EG1_GRAPH_B}"
    -e "SGLANG_CAMPAIGN_SWA_FAST_PLAN=${SGLANG_CAMPAIGN_SWA_FAST_PLAN}"
    -e "SGLANG_CAMPAIGN_QSA_GATHER=${SGLANG_CAMPAIGN_QSA_GATHER}"
    -e "SGLANG_CAMPAIGN_MS1=${SGLANG_CAMPAIGN_MS1}"
    -e "SGLANG_CAMPAIGN_FAST_ALIGN=${SGLANG_CAMPAIGN_FAST_ALIGN}"
    -e "SGLANG_CAMPAIGN_MOE_WS=${SGLANG_CAMPAIGN_MOE_WS}"
    -e "SGLANG_CAMPAIGN_SPARSE_VERIFY=${SGLANG_CAMPAIGN_SPARSE_VERIFY}"
    -e "SGLANG_CAMPAIGN_SMP2=${SGLANG_CAMPAIGN_SMP2}"
    -e "HF_HUB_OFFLINE=1"
    -e "TRANSFORMERS_OFFLINE=1"
  )
  if [[ "$USE_DRAFT_VOCAB" -eq 1 ]]; then
    flags+=(-e "QWEN4_DFLASH_VOCAB_IDS=/draft_vocab_ids.json")
  fi
  printf '%q ' "${flags[@]}"
}

launch_rank() {
  local rank="$1"
  local cname="$2"
  local runner="run_head"
  local node_ip="$HEAD_IP"
  local oom_flag=""
  local rank_cache="${CACHE_ROOT}/rank${rank}"
  if [[ "$rank" -eq 1 ]]; then
    runner="run_worker"
    node_ip="$WORKER_IP"
    oom_flag="--oom-score-adj=500"
  fi

  local patch_mount_flags=""
  for spec in "${PATCH_SPECS[@]}"; do
    local local_rel="${spec%%:*}"
    local container_dst="${spec#*:}"
    local local_abs="${SCRIPT_DIR}/${local_rel}"
    local flat_name
    flat_name=$(echo "$local_rel" | tr '/' '_')
    local remote_patch="${rank_cache}/patches/${flat_name}"
    if [[ "$rank" -eq 0 ]]; then
      if [[ -z "${HEAD_SSH:-}" ]]; then
        cp -f "$local_abs" "$remote_patch"
      else
        # shellcheck disable=SC2086
        scp -q -o BatchMode=yes ${HEAD_SCP_OPTS:-} "$local_abs" "${HEAD_SCP_HOST}:${remote_patch}"
      fi
    else
      # shellcheck disable=SC2086
      scp -q -o BatchMode=yes ${WORKER_SCP_OPTS:-} "$local_abs" "${WORKER_SCP_HOST}:${remote_patch}"
    fi
    patch_mount_flags+=" -v '${remote_patch}:${container_dst}:ro'"
  done
  if [[ "$USE_DRAFT_VOCAB" -eq 1 ]]; then
    patch_mount_flags+=" -v '${DRAFT_VOCAB_IDS}:/draft_vocab_ids.json:ro'"
  fi

  local env_str
  env_str=$(build_env_flags "$node_ip")

  local cmd_args=(
    -m sglang.launch_server
    --model-path /model
    --served-model-name "$SERVED_NAME"
    --host "$BIND_HOST"
    --port "$HTTP_PORT"
    --tp-size 2
    --nnodes 2
    --node-rank "$rank"
    --dist-init-addr "${HEAD_IP}:${DIST_PORT}"
    --mem-fraction-static "$MEM_FRACTION_STATIC"
    --max-total-tokens "$MAX_TOTAL_TOKENS"
    --max-mamba-cache-size "$MAX_MAMBA_CACHE_SIZE"
    --max-running-requests "$MAX_RUNNING_REQUESTS"
    --cuda-graph-max-bs-decode "$CUDA_GRAPH_MAX_BS_DECODE"
    --cuda-graph-max-bs-prefill "$CUDA_GRAPH_MAX_BS_PREFILL"
    --context-length "$CONTEXT_LENGTH"
    --chunked-prefill-size "$CHUNKED_PREFILL_SIZE"
    --no-ple-offload-embedding
    --speculative-algorithm DFLASH
    --speculative-draft-model-path /draft_model
    --speculative-dflash-block-size 8
    --speculative-draft-kv-cache-dtype bf16
    --speculative-use-block-verification
    --enable-linear-replayssm-spec
    --linear-replayssm-cache-len 32
    --mamba-track-interval 1024
    --hybrid-cache-checkpoints-level 3
    --sleep-on-idle
    --trust-remote-code
    --reasoning-parser qwen4
    --tool-call-parser qwen4
    --enable-metrics
    --enable-cache-report
    --stream-response-default-include-usage
  )
  if [[ -n "${API_KEY:-}" ]]; then
    cmd_args+=(--api-key "$API_KEY")
  fi
  if [[ -n "${ADMIN_API_KEY:-}" ]]; then
    cmd_args+=(--admin-api-key "$ADMIN_API_KEY")
  fi
  local cmd_str
  cmd_str=$(printf '%q ' "${cmd_args[@]}")
  local cpuset_flag=""
  if [[ -n "$CPUSET_CPUS" ]]; then
    cpuset_flag="--cpuset-cpus=${CPUSET_CPUS}"
  fi

  "$runner" "
    set -euo pipefail
    docker run --gpus all -d --name '$cname' --restart no \
      --network host --ipc host --shm-size 16g \
      --ulimit memlock=-1:-1 --cap-add IPC_LOCK \
      --device /dev/infiniband:/dev/infiniband \
      $cpuset_flag $oom_flag \
      -v '${MODEL_DIR}:/model:ro' \
      -v '${DRAFT_MODEL_DIR}:/draft_model:ro' \
      -v '${rank_cache}/triton:/cache/triton' \
      -v '${rank_cache}/flashinfer:/cache/flashinfer' \
      -v '${rank_cache}/sglang:/root/.cache/sglang' \
      -v '${rank_cache}/profile:/cache/profile' \
      $patch_mount_flags \
      $env_str \
      --entrypoint bash '${IMAGE}' \
      -lc 'git -C /sgl-workspace/sglang/python apply /patches/lossless_sglang.patch && exec python3 \"\$@\"' _ \
      $cmd_str
  "
}

cmd_start() {
  stop_containers
  preflight_checks

  echo "=== [2/5] Starting Rank 0 Head (${HEAD_CONTAINER}) ==="
  launch_rank 0 "$HEAD_CONTAINER"
  sleep 3
  echo "=== [3/5] Starting Rank 1 Worker (${WORKER_CONTAINER}) ==="
  launch_rank 1 "$WORKER_CONTAINER"

  local auth_flag
  auth_flag=$(curl_auth_flag)

  echo "=== [4/5] Waiting for ${PUBLIC_URL}/health & /v1/models (timeout=${READY_TIMEOUT_S}s) ==="
  local deadline=$(( $(date +%s) + READY_TIMEOUT_S ))
  while true; do
    local head_up worker_up
    head_up=$(run_head "docker inspect -f '{{.State.Running}}' '${HEAD_CONTAINER}' 2>/dev/null || echo false")
    worker_up=$(run_worker "docker inspect -f '{{.State.Running}}' '${WORKER_CONTAINER}' 2>/dev/null || echo false")
    if [[ "$head_up" != "true" || "$worker_up" != "true" ]]; then
      echo "ERROR: Container exited during startup (head=${head_up}, worker=${worker_up})" >&2
      cmd_logs both 80 >&2 || true
      exit 1
    fi
    if run_head "curl -fsS -m 5 'http://${PROBE_HOST}:${HTTP_PORT}/health' >/dev/null 2>&1 && curl -fsS -m 5 ${auth_flag} 'http://${PROBE_HOST}:${HTTP_PORT}/v1/models' | grep -Fq '${SERVED_NAME}'"; then
      break
    fi
    if [[ "$(date +%s)" -ge "$deadline" ]]; then
      echo "ERROR: Timed out after ${READY_TIMEOUT_S}s waiting for /health" >&2
      cmd_logs both 80 >&2 || true
      exit 1
    fi
    sleep 5
  done

  echo "=== [5/5] Verifying Smoke Completion & Memory Headroom ==="
  local smoke_out
  smoke_out=$(run_head "curl -fsS -m 30 ${auth_flag} -H 'Content-Type: application/json' \
    -d '{\"model\":\"${SERVED_NAME}\",\"messages\":[{\"role\":\"user\",\"content\":\"Compute 17 * 23 and output ONLY the integer.\"}],\"max_tokens\":16,\"temperature\":0.0,\"chat_template_kwargs\":{\"enable_thinking\":false}}' \
    'http://${PROBE_HOST}:${HTTP_PORT}/v1/chat/completions'")
  echo "Smoke completion OK: $(echo "$smoke_out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(repr(d["choices"][0]["message"]["content"]), "usage=", d.get("usage"))')"

  local post_head_mem post_worker_mem
  post_head_mem=$(mem_avail_gib head)
  post_worker_mem=$(mem_avail_gib worker)
  echo "=== READY ==="
  echo "Endpoint: ${PUBLIC_URL}"
  echo "Rank 0 MemAvailable: ${post_head_mem} GiB"
  echo "Rank 1 MemAvailable: ${post_worker_mem} GiB"
  if lt_float "$post_head_mem" "$MIN_HEAD_AVAIL_POST_GIB"; then
    echo "ERROR: Rank 0 MemAvailable ${post_head_mem} GiB < ${MIN_HEAD_AVAIL_POST_GIB} GiB floor" >&2
    exit 1
  fi
  if lt_float "$post_worker_mem" "$MIN_WORKER_AVAIL_POST_GIB"; then
    echo "ERROR: Rank 1 MemAvailable ${post_worker_mem} GiB < ${MIN_WORKER_AVAIL_POST_GIB} GiB floor" >&2
    exit 1
  fi
}

cmd_status() {
  local auth_flag
  auth_flag=$(curl_auth_flag)
  echo "=== Rank 0 (head) ==="
  run_head "
    docker ps -a --filter 'name=${HEAD_CONTAINER}' --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
    LC_ALL=C awk '/^MemAvailable:/ {printf \"MemAvailable=%.2f GiB\n\", \$2/1024/1024}' /proc/meminfo
    curl -fsS -m 5 ${auth_flag} 'http://${PROBE_HOST}:${HTTP_PORT}/v1/models' 2>/dev/null || echo 'API not responding on :${HTTP_PORT}'
  "
  echo "=== Rank 1 (worker) ==="
  run_worker "
    docker ps -a --filter 'name=${WORKER_CONTAINER}' --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
    LC_ALL=C awk '/^MemAvailable:/ {printf \"MemAvailable=%.2f GiB\n\", \$2/1024/1024}' /proc/meminfo
  "
}

cmd_logs() {
  local target="${1:-both}"
  local lines="${2:-100}"
  if [[ "$target" == "head" || "$target" == "both" ]]; then
    echo "=== LOGS: ${HEAD_CONTAINER} (Rank 0) ==="
    run_head "docker logs --tail '${lines}' '${HEAD_CONTAINER}' 2>&1 || true"
  fi
  if [[ "$target" == "worker" || "$target" == "both" ]]; then
    echo "=== LOGS: ${WORKER_CONTAINER} (Rank 1) ==="
    run_worker "docker logs --tail '${lines}' '${WORKER_CONTAINER}' 2>&1 || true"
  fi
}

case "$ACTION" in
  start) cmd_start ;;
  stop) stop_containers ;;
  status) cmd_status ;;
  logs) cmd_logs "${2:-both}" "${3:-100}" ;;
  *)
    echo "Usage: $0 {start|stop|status|logs [head|worker|both] [lines]}" >&2
    exit 2
    ;;
esac
