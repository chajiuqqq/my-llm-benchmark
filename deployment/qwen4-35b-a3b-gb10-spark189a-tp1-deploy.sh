#!/usr/bin/env bash
set -euo pipefail
# Run on spark-189a (10.10.20.79) as devv.
# Start Qwen4-35B-A3B (BF16 checkpoint) on the single NVIDIA GB10 with
# TP1 / PP1, prefix caching enabled and MTP-7 speculative decoding.
#
# Recipe follows the vLLM Qwen4-35B-A3B recipe with the deviations this host
# requires:
#
#   * weights are mounted from /home/devv/models/Qwen4-35B-A3B (there is no
#     /data on spark-189a); the BF16 checkpoint is 106G on disk and the 20B
#     N-gram table is offloaded to host RAM by vLLM.
#   * --max-model-len is pinned instead of `auto` so the benchmark client can
#     be told the real limit; `auto` would size it from the KV cache instead.
#   * --block-size 3360 as in the recipe: with indexer_compress_ratio=4 and
#     MTP 7 the QSA ring capacity is 12, and the auto-derived block size is
#     not a multiple of 12.
#   * gpu_memory_utilization 0.6 as in the earlier GB10 record: GB10 shares
#     unified memory with the GNOME desktop.

gpus="${GPUS:-all}"
port="${PORT:-48190}"
util="${GPU_MEMORY_UTILIZATION:-0.6}"
max_num_seqs="${MAX_NUM_SEQS:-64}"
max_num_batched_tokens="${MAX_NUM_BATCHED_TOKENS:-8192}"
max_model_len="${MAX_MODEL_LEN:-262144}"
mtp_tokens="${MTP_TOKENS:-7}"
kv_cache_dtype="${KV_CACHE_DTYPE:-nvfp4}"
block_size="${BLOCK_SIZE:-3360}"
name="${NAME:-qwen4-35b-a3b-tp1-spark189a}"
volume="${VOLUME:-qwen4-35b-a3b-tp1-runtime}"
model_src="${MODEL_SRC:-/home/devv/models/Qwen4-35B-A3B}"
served_name="${SERVED_MODEL_NAME:-Qwen4-35B-A3B}"
image="${IMAGE:-vllm/vllm-openai:qwen4}"

docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 1; }
[ -f "$model_src/config.json" ] || { echo "weights missing: $model_src" >&2; exit 1; }
if docker container inspect "$name" >/dev/null 2>&1; then
  echo "container already exists: $name" >&2
  exit 2
fi

docker run -d --name "$name" --label "qwen4.run=${RUN_LABEL:-$name}" --init --ipc=host --shm-size 32g \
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
  --block-size "$block_size" \
  --gpu-memory-utilization "$util" \
  --kv-cache-dtype "$kv_cache_dtype" \
  --attention-config.indexer_kv_dtype fp8 \
  --enable-prefix-caching \
  --disable-flashinfer-autotune \
  --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 \
  --speculative-config "{\"method\":\"mtp\",\"num_speculative_tokens\":${mtp_tokens},\"index_share_for_mtp_iteration\":true}" \
  --trust-remote-code

printf 'Started %s (tp=1 gpus=%s util=%s seqs=%s batched=%s len=%s mtp=%s kv=%s block=%s port=%s)\n' \
  "$name" "$gpus" "$util" "$max_num_seqs" "$max_num_batched_tokens" \
  "$max_model_len" "$mtp_tokens" "$kv_cache_dtype" "$block_size" "$port"
