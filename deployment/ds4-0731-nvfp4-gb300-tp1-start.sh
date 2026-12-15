#!/usr/bin/env bash
# DeepSeek-V4-Flash-0731-NVFP4 on a single GB300 (249.5 GiB usable), vLLM 0.34.0
# upstream image (unmodified). Weights are 163.5 GiB, so unlike the
# DeepSeek-V4.1-Flash record there is no UVA CPU offload and no Engram table:
# everything fits on the card.
#
# Differences from logging/pro6000-deepseek-v4-flash-vllm-tp2-pp1 (pro6000
# archive): that run used 2 x RTX PRO 6000 96GB, the FP8 checkpoint, TP2 and a
# private KK image. B12X allreduce / moe_backend=b12x / block_size=256 are not
# carried over (TP1 has no TP collectives). FLASHMLA_MEGA_ATTN_DSV41 is a
# DeepSeek-V4.1-only backend and must not be passed here.
set -euo pipefail

IMAGE="${IMAGE:-docker.1ms.run/vllm/vllm-openai:latest}"
CONTAINER="${CONTAINER:-ds4-0731-nvfp4-gb300-tp1}"
MODEL_DIR="${MODEL_DIR:-/data/DeepSeek-V4-Flash-0731-NVFP4}"
SERVED_NAME="${SERVED_NAME:-DeepSeek-V4-Flash-0731-NVFP4}"
PORT="${PORT:-8000}"
CACHE_DIR="${CACHE_DIR:-/home/gb3admin/.cache/ds4-0731-nvfp4-gb300-tp1}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-1048576}"
MAX_NUM_SEQS="${MAX_NUM_SEQS:-24}"
MAX_NUM_BATCHED_TOKENS="${MAX_NUM_BATCHED_TOKENS:-8192}"
# ~9.5 GiB of the card is held by the desktop session (gnome-shell/Xorg) and is
# not reclaimable, so 0.97 (as used for the V4.1 record) is not safe here.
GPU_MEM_UTIL="${GPU_MEM_UTIL:-0.90}"
SPEC_TOKENS="${SPEC_TOKENS:-}"
LOG="${LOG:-/tmp/ds4-0731-nvfp4-gb300-tp1-server.log}"
# Prefix caching is on by default in this vLLM build (CacheConfig.enable_prefix_caching
# defaults to True and the CLI flag is a BooleanOptionalAction), so it has to be turned
# off explicitly with --no-enable-prefix-caching.
prefix_caching="${ENABLE_PREFIX_CACHING:-0}"
prefix_flag=()
[[ $prefix_caching == 0 ]] && prefix_flag=(--no-enable-prefix-caching)

mkdir -p "$CACHE_DIR"

spec_args=()
if [[ -n "$SPEC_TOKENS" ]]; then
  spec_args=(--speculative-config "{\"method\":\"dspark\",\"num_speculative_tokens\":${SPEC_TOKENS}}")
fi

exec docker run -d --name "$CONTAINER" \
  --gpus all --privileged --ipc=host \
  --network host \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --shm-size 64g \
  -v "$MODEL_DIR:/models/DeepSeek-V4-Flash-0731-NVFP4:ro" \
  -v "$CACHE_DIR:/cache" \
  -e VLLM_ENGINE_READY_TIMEOUT_S=3600 \
  -e VLLM_ENGINE_INPUT_REGISTRATION_TIMEOUT_S=14400 \
  -e VLLM_USE_RUST_FRONTEND=1 \
  -e HF_HUB_OFFLINE=1 \
  -e TRANSFORMERS_OFFLINE=1 \
  -e VLLM_CACHE_ROOT=/cache \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  "$IMAGE" \
  /models/DeepSeek-V4-Flash-0731-NVFP4 \
  --served-model-name "$SERVED_NAME" \
  --tokenizer-mode deepseek_v4 \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization "$GPU_MEM_UTIL" \
  --max-model-len "$MAX_MODEL_LEN" \
  --max-num-seqs "$MAX_NUM_SEQS" \
  --max-num-batched-tokens "$MAX_NUM_BATCHED_TOKENS" \
  --kv-cache-dtype fp8_ds_mla \
  "${spec_args[@]}" \
  "${prefix_flag[@]}" \
  --disable-flashinfer-autotune \
  --port "$PORT" \
  --tool-call-parser deepseek_v4 \
  --enable-auto-tool-choice \
  --reasoning-parser deepseek_v4 > "$LOG" 2>&1
