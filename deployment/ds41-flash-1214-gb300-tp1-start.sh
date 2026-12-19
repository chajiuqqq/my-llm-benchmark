#!/usr/bin/env bash
# DeepSeek-V4.1-Flash-1214 (deepseek-ai 官方 checkpoint) on a single GB300
# (256 GB), vLLM upstream image + MXFP4 Engram patch. No speculative decoding.
#
# Adapted from deployment/ds41-flash-nvfp4-gb300-tp1-start.sh. Differences:
#   * MODEL_DIR points at /data/DeepSeek-V4.1-Flash-1214 (475.24 GiB) instead of
#     the 399.52 GiB nvidia/DeepSeek-V4.1-Flash-NVFP4 checkpoint.
#   * OFFLOAD_GB default raised 140 -> 160: this checkpoint's routed experts
#     total 276 GiB (vs 292 GiB NVFP4 routed experts, but the whole checkpoint
#     is 76 GiB larger because the Engram tables are FP8, 189 GiB, not MXFP4).
#     160 GB of UVA offload keeps roughly 143 GiB of weights resident so the
#     0.97 utilisation still leaves ~95 GiB for KV cache.
# Everything else is kept identical to the NVFP4 record so the two runs stay
# comparable.
set -euo pipefail

IMAGE="${IMAGE:-ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram}"
CONTAINER="${CONTAINER:-ds41-flash-1214-gb300-tp1}"
MODEL_DIR="${MODEL_DIR:-/data/DeepSeek-V4.1-Flash-1214}"
SERVED_NAME="${SERVED_NAME:-DeepSeek-V4.1-Flash-1214}"
PORT="${PORT:-8000}"
CACHE_DIR="${CACHE_DIR:-/home/gb3admin/.cache/ds41-1214-gb300-tp1}"
OFFLOAD_GB="${OFFLOAD_GB:-160}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-1048576}"
LOG="${LOG:-/tmp/ds41-1214-gb300-tp1-server.log}"

mkdir -p "$CACHE_DIR"

exec docker run -d --name "$CONTAINER" \
  --gpus all --privileged --ipc=host \
  --network host \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --shm-size 64g \
  -v "$MODEL_DIR:/models/DeepSeek-V4.1-Flash-1214:ro" \
  -v "$CACHE_DIR:/cache" \
  -e VLLM_ENGINE_READY_TIMEOUT_S=3600 \
  -e VLLM_ENGINE_INPUT_REGISTRATION_TIMEOUT_S=14400 \
  -e VLLM_USE_RUST_FRONTEND=1 \
  -e HF_HUB_OFFLINE=1 \
  -e TRANSFORMERS_OFFLINE=1 \
  -e VLLM_CACHE_ROOT=/cache \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  "$IMAGE" \
  /models/DeepSeek-V4.1-Flash-1214 \
  --served-model-name "$SERVED_NAME" \
  --tokenizer-mode deepseek_v41 \
  --offload-backend uva \
  --cpu-offload-gb "$OFFLOAD_GB" \
  --cpu-offload-params routed_experts.w13_weight routed_experts.w2_weight \
  --engram-config '{"cpu_offload":true}' \
  --gpu-memory-utilization 0.97 \
  --max-model-len "$MAX_MODEL_LEN" \
  --max-num-batched-tokens 8192 \
  --long-prefill-token-threshold 6144 \
  --compilation-config '{"cudagraph_capture_sizes":[1,2,4,6,8,12,16,18,24,32,40,48,64,96,128]}' \
  --tensor-parallel-size 1 \
  --attention-config '{"backend":"FLASHMLA_MEGA_ATTN_DSV41"}' \
  --kv-cache-dtype fp8_ds_mla \
  --max-num-seqs 24 \
  --disable-flashinfer-autotune \
  --port "$PORT" \
  --tool-call-parser deepseek_v41 \
  --enable-auto-tool-choice \
  --reasoning-parser deepseek_v41 \
  --mm-encoder-tp-mode data > "$LOG" 2>&1
