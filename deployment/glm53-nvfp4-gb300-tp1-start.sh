#!/usr/bin/env bash
# GLM-5.3-NVFP4 (nvidia/GLM-5.3-NVFP4, GlmMoeDsaForCausalLM) on a single GB300.
#
# The checkpoint is 433 GiB (50 shards) and the GB300 exposes ~250.7 GiB of HBM,
# so the routed experts must live partly in host RAM. This uses vLLM's UVA CPU
# offload, the same mechanism as deployment/ds41-flash-1214-gb300-tp1-start.sh.
#
# Adapted from the community recipe reference/catid-glm5.3-dgx-station-2026-09-10
# (two DGX Station GB300, SGLang TP2/EP2 and vLLM PP2). That recipe needs two
# hosts; this single-card script keeps the target-only path (no DFlash2 draft)
# and pins TP1.
#
# Image verified: docker.1ms.run/vllm/vllm-openai:latest ships vLLM 0.34.0 and
# registers GlmMoeDsaForCausalLM (vllm.models.deepseek_v32 -> DeepseekV32),
# quant method modelopt_fp4 is present, and the model config auto-selects an
# fp8_e4m3 KV cache on SM10x (GB300). See the record README for the audit.
set -euo pipefail

IMAGE="${IMAGE:-docker.1ms.run/vllm/vllm-openai:latest}"
CONTAINER="${CONTAINER:-glm53-nvfp4-gb300-tp1}"
MODEL_DIR="${MODEL_DIR:-/data/GLM-5.3-NVFP4}"
SERVED_NAME="${SERVED_NAME:-GLM-5.3-NVFP4}"
PORT="${PORT:-8000}"
CACHE_DIR="${CACHE_DIR:-/home/gb3admin/.cache/glm53-nvfp4-gb300-tp1}"

# Hosted context. The checkpoint declares 1,048,576 but the offload budget
# leaves little room for KV; start conservative and raise only if the KV pool
# log line proves headroom.
MAX_MODEL_LEN="${MAX_MODEL_LEN:-131072}"
MAX_NUM_SEQS="${MAX_NUM_SEQS:-16}"
MAX_NUM_BATCHED_TOKENS="${MAX_NUM_BATCHED_TOKENS:-8192}"

# KV cache is pinned explicitly instead of derived from --gpu-memory-utilization.
# Attempt 1 used util=0.95, which caps the instance at 237.03 GiB; after 223.0 GiB
# of weights+non-torch, 2.15 GiB peak activation, 4.70 GiB of CUDA graphs and
# 3.23 GiB of transient reservation only 5.5 GiB was left for KV, short of the
# 5.82 GiB needed for a single 131072-token sequence (see
# smoke-quick-20261221/evidence-attempt1-kv-oom/server.log). An explicit byte
# budget ignores gpu_memory_utilization for KV sizing, so the pool no longer
# depends on how much the weights happen to leave over.
KV_CACHE_MEMORY="${KV_CACHE_MEMORY:-8G}"

# The startup check compares free device memory against
# gpu_memory_utilization * total even when --kv-cache-memory-bytes is set, and
# the 0.92 default asks for 229.54 GiB. Attempt 2 aborted at 222.48 GiB free
# (see evidence-attempt2-util-check/server.log), so the ratio is pinned below
# what the leaked memory leaves: 0.88 * 249.5 = 219.56 GiB.
GPU_MEM_UTIL="${GPU_MEM_UTIL:-0.88}"

# Checkpoint is 432.3 GiB (50 shards). Attempt 1 offloaded 215 GB and kept
# 196.83 GiB of weights resident. That container leaked ~26 GiB of device
# memory on exit (no process holds it), so only 222.69 GiB is free now and the
# resident weights have to come down to leave room for non-torch overhead,
# activations, CUDA graphs and the pinned KV pool. Offloading 245 GB keeps
# roughly 167 GiB resident, leaving ~11 GiB of headroom under the 222.69 GiB
# that are actually free. The routed experts total ~362 GiB, so 245 GB is well
# within what can be offloaded.
OFFLOAD_GB="${OFFLOAD_GB:-245}"
OFFLOAD_PARAMS="${OFFLOAD_PARAMS:-}"

LOG="${LOG:-/tmp/glm53-nvfp4-gb300-tp1-server.log}"

mkdir -p "$CACHE_DIR"

offload_args=()
if [[ -n "$OFFLOAD_PARAMS" ]]; then
  # shellcheck disable=SC2206
  offload_args=(--cpu-offload-params $OFFLOAD_PARAMS)
fi

# Reuse the FlashInfer autotune winners rescued from the failed attempt
# (smoke-quick-20261221/evidence-attempt1-kv-oom): its 80-minute sweep covered
# all 21 MoE token buckets. Without this the restart re-tunes from scratch.
# The cache dir hash is derived from library versions and GPU name, which are
# unchanged, so the entries are still valid. The host side of the mount is
# $CACHE_DIR/flashinfer/autotune.

exec docker run -d --name "$CONTAINER" \
  --gpus all --privileged --ipc=host \
  --network host \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --shm-size 64g \
  -v "$MODEL_DIR:/model:ro" \
  -v "$CACHE_DIR:/cache" \
  -e VLLM_ENGINE_READY_TIMEOUT_S=3600 \
  -e VLLM_ENGINE_INPUT_REGISTRATION_TIMEOUT_S=14400 \
  -e HF_HUB_OFFLINE=1 \
  -e TRANSFORMERS_OFFLINE=1 \
  -e VLLM_CACHE_ROOT=/cache \
  -e FLASHINFER_AUTOTUNE_CACHE_DIR=/cache/flashinfer/autotune \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  "$IMAGE" \
  /model \
  --served-model-name "$SERVED_NAME" \
  --trust-remote-code \
  --dtype bfloat16 \
  --quantization modelopt_fp4 \
  --kv-cache-dtype fp8_e4m3 \
  --tensor-parallel-size 1 \
  --offload-backend uva \
  --cpu-offload-gb "$OFFLOAD_GB" \
  "${offload_args[@]}" \
  --gpu-memory-utilization "$GPU_MEM_UTIL" \
  --kv-cache-memory-bytes "$KV_CACHE_MEMORY" \
  --max-model-len "$MAX_MODEL_LEN" \
  --max-num-seqs "$MAX_NUM_SEQS" \
  --max-num-batched-tokens "$MAX_NUM_BATCHED_TOKENS" \
  --moe-backend flashinfer_trtllm \
  --attention-backend FLASHINFER_MLA_SPARSE \
  --block-size 64 \
  --no-enable-prefix-caching \
  --reasoning-parser glm45 \
  --tool-call-parser glm47 \
  --enable-auto-tool-choice \
  --port "$PORT" > "$LOG" 2>&1
