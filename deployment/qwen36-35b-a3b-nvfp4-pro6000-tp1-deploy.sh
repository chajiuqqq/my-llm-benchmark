#!/usr/bin/env bash
set -euo pipefail
# Run on aiserver03 (10.10.80.30). Start Qwen3.6-35B-A3B-NVFP4 on a single
# RTX PRO 6000 Blackwell (96 GB, PCIe, no NVLink) with TP1 / PP1 and MTP-2
# speculative decoding.
#
# Baseline for cross-record comparison is the GB10 run
# logging/gb10-qwen3.6-35b-a3b-vllm-tp1-pp1 (NVFP4-Fast + MTP2, 262144 context,
# max_num_seqs 16, max_num_batched_tokens 8192, gpu_memory_utilization 0.6).
# The knobs below mirror that recipe where the hardware allows; deviations are
# noted inline.
#
#   * gpus default 5         (idle card; GPU0/2/3 are held by other services and
#                             GPU1/4 stay free as spare)
#   * max_model_len 262144   (same as GB10; checkpoint max_position_embeddings
#                             is 262144, so 256K decode is in scope)
#   * max_num_seqs 64        (GB10 had to raise this from the recipe default 1
#                             and only tested C1..C8. The base matrix here runs
#                             C1..C32 and the peak ladder goes higher, so the
#                             slot count must exceed the highest concurrency or
#                             cells fail as "insufficient concurrency" and the
#                             whole run exits non-zero. Override with
#                             MAX_NUM_SEQS for the peak ladder.)
#   * gpu_memory_utilization 0.85 (raised from GB10's 0.6: a dedicated 96 GB
#                             card has no desktop GUI sharing unified memory)
#   * kv_cache_dtype fp8     (hf_quant_config.json declares kv_cache_quant_algo
#                             FP8 for this checkpoint)

gpus="${GPUS:-5}"
port="${PORT:-48170}"
util="${GPU_MEMORY_UTILIZATION:-0.85}"
max_num_seqs="${MAX_NUM_SEQS:-64}"
max_num_batched_tokens="${MAX_NUM_BATCHED_TOKENS:-8192}"
max_model_len="${MAX_MODEL_LEN:-262144}"
mtp_tokens="${MTP_TOKENS:-2}"
# Prefix caching is on by default (vLLM default for this recipe). Set
# ENABLE_PREFIX_CACHING=0 to pass --no-enable-prefix-caching, which is what the
# 2026-12-07 GPU2 round asked for.
prefix_caching="${ENABLE_PREFIX_CACHING:-1}"
prefix_flag=()
[[ $prefix_caching == 0 ]] && prefix_flag=(--no-enable-prefix-caching)
# With MTP the runtime's decode_query_len is num_speculative_tokens + 1, and
# vLLM derives num_reqs = num_tokens // decode_query_len for its uniform-decode
# CUDA graphs. The default capture list tops out at 96 tokens, which only
# covers 32 concurrent sequences at decode_query_len=3, so higher concurrency
# silently falls back to eager. Keep the capture ceiling at slots x query_len.
max_cudagraph_capture_size="${MAX_CUDAGRAPH_CAPTURE_SIZE:-$((max_num_seqs * (mtp_tokens + 1)))}"
name="${NAME:-qwen36-35b-a3b-nvfp4-tp1-20261206}"
volume="${VOLUME:-qwen36-35b-a3b-nvfp4-tp1-runtime}"
model_src="${MODEL_SRC:-/data2/Qwen3.6-35B-A3B-NVFP4}"
served_name="${SERVED_MODEL_NAME:-Qwen3.6-35B-A3B}"
image=registry.pintechs.com/cg-img-base/vllm/vllm-openai:v0.29.0

docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 1; }
[ -d "$model_src" ] || { echo "weights missing: $model_src" >&2; exit 1; }
if docker container inspect "$name" >/dev/null 2>&1; then
  echo "container already exists: $name" >&2
  exit 2
fi

docker run -d --name "$name" --label "qwen36.run=${RUN_LABEL:-$name}" --init --ipc=host --shm-size 32g \
  --gpus "\"device=${gpus}\"" -p 127.0.0.1:"$port":8000 \
  --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  --mount type=bind,src="$model_src",dst=/model,readonly \
  --mount type=volume,src="$volume",dst=/root/.cache \
  -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1 \
  "$image" --model /model --served-model-name "$served_name" \
  --tensor-parallel-size 1 --pipeline-parallel-size 1 \
  --max-model-len "$max_model_len" \
  --max-num-seqs "$max_num_seqs" \
  --max-num-batched-tokens "$max_num_batched_tokens" \
  --gpu-memory-utilization "$util" \
  --kv-cache-dtype fp8 \
  --max-cudagraph-capture-size "$max_cudagraph_capture_size" \
  --speculative-config "{\"method\":\"mtp\",\"num_speculative_tokens\":${mtp_tokens}}" \
  $prefix_flag \
  --trust-remote-code

printf 'Started %s (tp=1 gpus=%s util=%s seqs=%s batched=%s len=%s mtp=%s cgbs=%s prefix_caching=%s port=%s)\n' \
  "$name" "$gpus" "$util" "$max_num_seqs" "$max_num_batched_tokens" \
  "$max_model_len" "$mtp_tokens" "$max_cudagraph_capture_size" "$prefix_caching" "$port"
