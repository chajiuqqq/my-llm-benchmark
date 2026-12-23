#!/usr/bin/env bash
# GLM-5.3-NVFP4 (nvidia/GLM-5.3-NVFP4, GlmMoeDsaForCausalLM) on a single GB300,
# SGLang with MoE expert offload.
#
# The checkpoint is 432.3 GiB (50 shards) and the GB300 exposes ~250.7 GiB of HBM,
# so the routed experts must live partly in host RAM. SGLang's OffloaderV2 binds
# offloading to layer.mlp.experts and only moves the w13_weight / w2_weight
# whitelist, so attention, shared experts, dense MLP and expert scales all stay
# resident. Unlike vLLM's UVA zero-copy path it prefetches on a separate stream,
# so the transfer overlaps with compute.
#
# The offload parameters are derived in
# logging/gb300-glm5.3-nvfp4-vllm-tp1-pp1/sglang-offload-params.md. The short
# version: --offload-group-size 8 --offload-num-in-group 2 was the first
# proposal and needs 329.16 GiB resident against 222.69 GiB available, so it
# cannot start. 8/6 offloads 58 of 78 layers (256.50 GiB) and keeps 153.66 GiB
# resident. layer 78 is the NextN head and is not loaded without speculative
# decoding.
#
# Adapted from the community recipe reference/catid-glm5.3-dgx-station-2026-09-10
# (two DGX Station GB300, SGLang TP2/EP2 + DFlash2). That recipe needs two
# hosts, so this script drops to TP1/EP1, removes the RoCE/NCCL transport
# variables, disables speculative decoding and lowers the advertised context.
set -euo pipefail

IMAGE="${IMAGE:-lmsysorg/sglang:v1.0.1}"
CONTAINER="${CONTAINER:-glm53-nvfp4-gb300-tp1-sglang}"
MODEL_DIR="${MODEL_DIR:-/data/GLM-5.3-NVFP4}"
SERVED_NAME="${SERVED_NAME:-GLM-5.3-NVFP4}"
PORT="${PORT:-8000}"
CACHE_DIR="${CACHE_DIR:-/home/gb3admin/.cache/glm53-nvfp4-gb300-tp1-sglang}"

# OffloaderV2 selects layers by module_index % group_size >= group_size - num_in_group,
# so the last num_in_group layers of every group move their experts to CPU.
OFFLOAD_GROUP_SIZE="${OFFLOAD_GROUP_SIZE:-8}"
OFFLOAD_NUM_IN_GROUP="${OFFLOAD_NUM_IN_GROUP:-6}"
OFFLOAD_PREFETCH_STEP="${OFFLOAD_PREFETCH_STEP:-1}"
OFFLOAD_MODE="${OFFLOAD_MODE:-cpu}"

# Two failed vLLM containers leaked ~27 GiB of device memory that no process
# holds, leaving 222.69 GiB usable. Resident weights at 8/6 are 153.66 GiB, so
# 0.85 of 249.5 GiB (212.08 GiB) leaves room for activations and CUDA graphs
# on top of the weights. Raise only after the leak is reclaimed.
MEM_FRACTION_STATIC="${MEM_FRACTION_STATIC:-0.85}"

# The checkpoint declares 1,048,576 and the community recipe advertises
# 500,000, but that was two hosts with full KV on each. Single card keeps
# 131072 so quick/baseline stay comparable with the vLLM record.
CONTEXT_LENGTH="${CONTEXT_LENGTH:-131072}"
MAX_RUNNING_REQUESTS="${MAX_RUNNING_REQUESTS:-16}"
MAX_PREFILL_TOKENS="${MAX_PREFILL_TOKENS:-65536}"
CHUNKED_PREFILL_SIZE="${CHUNKED_PREFILL_SIZE:-8192}"
CUDA_GRAPH_MAX_BS_DECODE="${CUDA_GRAPH_MAX_BS_DECODE:-16}"

LOG="${LOG:-/tmp/glm53-nvfp4-gb300-tp1-sglang-server.log}"

mkdir -p "$CACHE_DIR"

exec docker run -d --name "$CONTAINER" \
  --gpus all --privileged --ipc=host \
  --network host \
  --ulimit memlock=-1:-1 --ulimit stack=67108864 \
  --shm-size 64g \
  --cap-add IPC_LOCK --cap-add SYS_NICE \
  -v "$MODEL_DIR:/model:ro" \
  -v "$CACHE_DIR:/cache" \
  -e HF_HOME=/cache \
  -e HUGGINGFACE_HUB_CACHE=/cache/hub \
  -e TRANSFORMERS_CACHE=/cache/hub \
  -e HF_HUB_OFFLINE=1 \
  -e TRANSFORMERS_OFFLINE=1 \
  -e SGLANG_CACHE_DIR=/cache \
  -e SGLANG_FLASHINFER_NVFP4_PER_TOKEN_ACTIVATION=0 \
  --entrypoint python3 \
  "$IMAGE" -m sglang.launch_server \
  --model-path /model \
  --served-model-name "$SERVED_NAME" \
  --trust-remote-code \
  --model-impl sglang \
  --dtype bfloat16 \
  --quantization modelopt_fp4 \
  --kv-cache-dtype fp8_e4m3 \
  --tp-size 1 --pp-size 1 --ep-size 1 \
  --moe-a2a-backend none \
  --offload-group-size "$OFFLOAD_GROUP_SIZE" \
  --offload-num-in-group "$OFFLOAD_NUM_IN_GROUP" \
  --offload-prefetch-step "$OFFLOAD_PREFETCH_STEP" \
  --offload-mode "$OFFLOAD_MODE" \
  --mem-fraction-static "$MEM_FRACTION_STATIC" \
  --context-length "$CONTEXT_LENGTH" \
  --max-running-requests "$MAX_RUNNING_REQUESTS" \
  --max-prefill-tokens "$MAX_PREFILL_TOKENS" \
  --chunked-prefill-size "$CHUNKED_PREFILL_SIZE" \
  --cuda-graph-max-bs-decode "$CUDA_GRAPH_MAX_BS_DECODE" \
  --disable-prefill-cuda-graph \
  --enable-metrics \
  --moe-runner-backend flashinfer_trtllm \
  --dsa-prefill-backend trtllm \
  --dsa-decode-backend trtllm \
  --page-size 64 \
  --disable-shared-experts-fusion \
  --weight-loader-drop-cache-after-load \
  --disable-custom-all-reduce \
  --enforce-disable-flashinfer-allreduce-fusion \
  --reasoning-parser glm45 \
  --tool-call-parser glm47 \
  --host 0.0.0.0 --port "$PORT" > "$LOG" 2>&1
