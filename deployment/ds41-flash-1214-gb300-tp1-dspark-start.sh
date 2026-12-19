#!/usr/bin/env bash
# DeepSeek-V4.1-Flash-1214 on a single GB300 with DSpark speculative decoding.
# Identical to deployment/ds41-flash-1214-gb300-tp1-start.sh except for the
# --speculative-config flag, so the two runs differ only by speculation.
#
# DSpark draft weights ship inside the target checkpoint (mtp.0/1/2), so no
# separate draft model is needed. num_speculative_tokens overrides the
# checkpoint default dspark_block_size=5. The NVFP4 record measured only
# MTP=2 as a net win (C1 +12.8%, C24 +7.4%); 4 and 6 were slower.
set -euo pipefail

IMAGE="${IMAGE:-ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram}"
CONTAINER="${CONTAINER:-ds41-flash-1214-gb300-tp1-dspark}"
MODEL_DIR="${MODEL_DIR:-/data/DeepSeek-V4.1-Flash-1214}"
SERVED_NAME="${SERVED_NAME:-DeepSeek-V4.1-Flash-1214}"
PORT="${PORT:-8000}"
CACHE_DIR="${CACHE_DIR:-/home/gb3admin/.cache/ds41-1214-gb300-tp1}"
OFFLOAD_GB="${OFFLOAD_GB:-160}"
SPEC_TOKENS="${SPEC_TOKENS:?set SPEC_TOKENS (e.g. 2)}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-1048576}"
LOG="${LOG:-/tmp/ds41-1214-gb300-tp1-dspark.log}"
# Prefix caching is on by default in this vLLM build, so it has to be turned
# off explicitly. Kept at the default (on) to match the NVFP4 dspark-20261207
# round, which is the comparable one for smoke+quick throughput.
prefix_caching="${ENABLE_PREFIX_CACHING:-1}"
prefix_flag=()
[[ $prefix_caching == 0 ]] && prefix_flag=(--no-enable-prefix-caching)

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
  --speculative-config "{\"method\":\"dspark\",\"num_speculative_tokens\":${SPEC_TOKENS}}" \
  "${prefix_flag[@]}" \
  --disable-flashinfer-autotune \
  --port "$PORT" \
  --tool-call-parser deepseek_v41 \
  --enable-auto-tool-choice \
  --reasoning-parser deepseek_v41 \
  --mm-encoder-tp-mode data > "$LOG" 2>&1
