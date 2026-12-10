#!/usr/bin/env bash
set -euo pipefail
# Run on aiserver03 (10.10.80.30). Start Qwen4-35B-A3B on a single
# RTX PRO 6000 Blackwell (96 GB, PCIe, no NVLink) with TP1 / PP1 and MTP
# speculative decoding. Prefix caching is off by default.
#
# Prefix caching must be turned off explicitly: this vLLM build defaults
# enable_prefix_caching to the model's `is_prefix_caching_supported` (True for
# Qwen4), and omitting `--enable-prefix-caching` leaves it on. The flag is a
# BooleanOptionalAction, so `--no-enable-prefix-caching` is the only way to
# disable it.
#
# Follows https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B with two deviations that
# are required by this host:
#
#   * image vllm/vllm-openai:qwen4 — the pinned v0.29.0 image only registers
#     Qwen4Exp* architectures and cannot load `Qwen4MoeForConditionalGeneration`.
#   * --max-model-len is pinned instead of `auto` so the benchmark client can
#     be told the real limit; `auto` would size it from the KV cache instead.
#
# The BF16 checkpoint at /data/Qwen4-35B-A3B is 113.6 GB on disk but only
# ~72.7 GB is GPU resident: the 20B N-gram table is offloaded to host RAM by
# default (~41 GB). That is what makes a single 96 GB card viable. Set
# MODEL_SRC=/data/Qwen4-35B-A3B-FP8 to serve the FP8 checkpoint instead
# (~39.7 GB resident, ~20.5 GB host).

gpus="${GPUS:-1}"
port="${PORT:-48180}"
util="${GPU_MEMORY_UTILIZATION:-0.92}"
max_num_seqs="${MAX_NUM_SEQS:-64}"
max_num_batched_tokens="${MAX_NUM_BATCHED_TOKENS:-8192}"
max_model_len="${MAX_MODEL_LEN:-262144}"
mtp_tokens="${MTP_TOKENS:-3}"
kv_cache_dtype="${KV_CACHE_DTYPE:-nvfp4}"
# The QSA indexer keeps a ring of `round_up(compress_ratio + num_speculative_tokens,
# compress_ratio)` rows and asserts the attention block size is a multiple of it.
# With indexer_compress_ratio=4, MTP <= 4 gives capacity 8 and MTP 5..8 gives 12.
# The auto-derived block size (2240 here) is a multiple of 8, so MTP <= 4 works
# with no override; MTP 5..8 needs an explicit BLOCK_SIZE that is a multiple of
# 12, 16 (QSA kernel) and 64 (FlashInfer GDN prefill checkpoint alignment).
block_size="${BLOCK_SIZE:-}"
name="${NAME:-qwen4-35b-a3b-tp1-20261208}"
volume="${VOLUME:-qwen4-35b-a3b-tp1-runtime}"
model_src="${MODEL_SRC:-/data/Qwen4-35B-A3B}"
served_name="${SERVED_MODEL_NAME:-Qwen4-35B-A3B}"
image=vllm/vllm-openai:qwen4

docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 1; }
[ -d "$model_src" ] || { echo "weights missing: $model_src" >&2; exit 1; }
if docker container inspect "$name" >/dev/null 2>&1; then
  echo "container already exists: $name" >&2
  exit 2
fi

# `--block-size` is passed only when explicitly requested; MTP <= 4 needs no
# override because the auto-derived size already divides the QSA ring capacity.
block_args=()
[[ -n $block_size ]] && block_args=(--block-size "$block_size")

docker run -d --name "$name" --label "qwen4.run=${RUN_LABEL:-$name}" --init --ipc=host --shm-size 32g \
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
  "${block_args[@]}" \
  --gpu-memory-utilization "$util" \
  --kv-cache-dtype "$kv_cache_dtype" \
  --attention-config.indexer_kv_dtype fp8 \
  --no-enable-prefix-caching \
  --disable-flashinfer-autotune \
  --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 \
  --speculative-config "{\"method\":\"mtp\",\"num_speculative_tokens\":${mtp_tokens},\"index_share_for_mtp_iteration\":true}" \
  --trust-remote-code

printf 'Started %s (tp=1 gpus=%s util=%s seqs=%s batched=%s len=%s mtp=%s kv=%s block=%s prefix_caching=off port=%s)\n' \
  "$name" "$gpus" "$util" "$max_num_seqs" "$max_num_batched_tokens" \
  "$max_model_len" "$mtp_tokens" "$kv_cache_dtype" "${block_size:-auto}" "$port"
