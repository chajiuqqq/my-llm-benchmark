#!/usr/bin/env bash
# DeepSeek-V4.1-Flash-NVFP4 on a single GB300 (256 GB), vLLM upstream image.
# Params follow https://recipes.vllm.ai/deepseek-ai/DeepSeek-V4.1-Flash?hardware=dgx_station_gb300
# (TP1 + UVA CPU offload), adapted to the local NVFP4 checkpoint and local weights.
set -euo pipefail

# vllm/vllm-openai:latest (vLLM 0.34.0) lacks MXFP4 Engram table support, which
# nvidia/DeepSeek-V4.1-Flash-NVFP4 requires. The image below adds
# vllm-project/vllm#61530; see deployment/ds41-flash-nvfp4-gb300-tp1-overlays/.
IMAGE="${IMAGE:-ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram}"
CONTAINER="${CONTAINER:-ds41-flash-nvfp4-gb300-tp1}"
MODEL_DIR="${MODEL_DIR:-/data/DeepSeek-V4.1-Flash-NVFP4}"
SERVED_NAME="${SERVED_NAME:-DeepSeek-V4.1-Flash-NVFP4}"
PORT="${PORT:-8000}"
CACHE_DIR="${CACHE_DIR:-/home/gb3admin/.cache/ds41-nvfp4-gb300-tp1}"
# Recipe default is 60 GB, tuned for the FP8 (1017) checkpoint. The local NVFP4
# checkpoint keeps 292 GiB of routed experts, which does not fit a single 249.5 GiB
# GB300 with only 60 GB offloaded, so the offload budget is raised.
OFFLOAD_GB="${OFFLOAD_GB:-140}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-1048576}"
OVERLAY="${OVERLAY:-}"
LOG="${LOG:-/tmp/ds41-nvfp4-gb300-tp1-server.log}"

mkdir -p "$CACHE_DIR"

extra_mount=()
if [[ -n "$OVERLAY" ]]; then
  extra_mount=(-v "$OVERLAY:/opt/venv/lib/python3.12/site-packages/vllm/models/deepseek_v4_1/quant_config.py:ro")
fi

exec docker run -d --name "$CONTAINER" \
  --gpus all --privileged --ipc=host \
  --network host \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --shm-size 64g \
  -v "$MODEL_DIR:/models/DeepSeek-V4.1-Flash-NVFP4:ro" \
  -v "$CACHE_DIR:/cache" \
  "${extra_mount[@]}" \
  -e VLLM_ENGINE_READY_TIMEOUT_S=3600 \
  -e VLLM_ENGINE_INPUT_REGISTRATION_TIMEOUT_S=14400 \
  -e VLLM_USE_RUST_FRONTEND=1 \
  -e HF_HUB_OFFLINE=1 \
  -e TRANSFORMERS_OFFLINE=1 \
  -e VLLM_CACHE_ROOT=/cache \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  "$IMAGE" \
  /models/DeepSeek-V4.1-Flash-NVFP4 \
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
