#!/usr/bin/env bash
set -euo pipefail
# Run on gb3admin (GB300 single card, aarch64). Start Qwen3.6-35B-A3B-NVFP4
# on the single NVIDIA GB300 with TP1 / PP1, MTP-3 speculative decoding and
# prefix caching disabled.
#
# Weights live in /data/Qwen3.6-35B-A3B-NVFP4 (22G, modelopt MIXED_PRECISION,
# hf_quant_config declares kv_cache_quant_algo=FP8).
#
#   * max_model_len 262144       checkpoint max_position_embeddings is 262144,
#                                so the 256K decode cell is in scope
#   * max_num_seqs 128           the base matrix runs C1..C32 and the peak
#                                ladder goes to C128, so slots must exceed the
#                                highest concurrency or cells fail as
#                                "insufficient concurrency"
#   * gpu_memory_utilization 0.9 dedicated 256 GB card, no desktop sharing
#   * kv_cache_dtype fp8         hf_quant_config.json declares
#                                kv_cache_quant_algo FP8 for this checkpoint
#   * MTP 3                      requested for this round
#   * prefix caching disabled    requested for this round

gpus="${GPUS:-all}"
port="${PORT:-48170}"
util="${GPU_MEMORY_UTILIZATION:-0.9}"
max_num_seqs="${MAX_NUM_SEQS:-128}"
max_num_batched_tokens="${MAX_NUM_BATCHED_TOKENS:-8192}"
max_model_len="${MAX_MODEL_LEN:-262144}"
mtp_tokens="${MTP_TOKENS:-3}"
name="${SERVER_NAME:-${NAME:-qwen36-35b-a3b-nvfp4-tp1-gb300}}"
volume="${VOLUME:-qwen36-35b-a3b-nvfp4-tp1-gb300-runtime}"
model_src="${MODEL_SRC:-/data/Qwen3.6-35B-A3B-NVFP4}"
served_name="${SERVED_MODEL_NAME:-Qwen3.6-35B-A3B}"
image="${IMAGE:-docker.1ms.run/vllm/vllm-openai:latest}"
# With MTP the runtime's decode_query_len is num_speculative_tokens + 1, and
# vLLM derives num_reqs = num_tokens // decode_query_len for its uniform-decode
# CUDA graphs. Keep the capture ceiling at slots x query_len so high concurrency
# does not silently fall back to eager.
max_cudagraph_capture_size="${MAX_CUDAGRAPH_CAPTURE_SIZE:-$((max_num_seqs * (mtp_tokens + 1)))}"

docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 1; }
[ -f "$model_src/config.json" ] || { echo "weights missing: $model_src" >&2; exit 1; }
if docker container inspect "$name" >/dev/null 2>&1; then
  echo "container already exists: $name" >&2
  exit 2
fi

docker run -d --name "$name" --label "qwen36.run=${RUN_LABEL:-$name}" --init --ipc=host --shm-size 32g \
  --gpus "$gpus" -p 127.0.0.1:"$port":8000 \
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
  --no-enable-prefix-caching \
  --max-cudagraph-capture-size "$max_cudagraph_capture_size" \
  --speculative-config "{\"method\":\"mtp\",\"num_speculative_tokens\":${mtp_tokens}}" \
  --trust-remote-code

printf 'Started %s (tp=1 gpus=%s util=%s seqs=%s batched=%s len=%s mtp=%s cgbs=%s port=%s)\n' \
  "$name" "$gpus" "$util" "$max_num_seqs" "$max_num_batched_tokens" \
  "$max_model_len" "$mtp_tokens" "$max_cudagraph_capture_size" "$port"
