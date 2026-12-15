#!/usr/bin/env bash
set -euo pipefail
# Run on spark-189a (10.10.20.79) as devv.
# Baseline variant of deployment/qwen4-35b-a3b-gb10-spark189a-tp1-deploy.sh:
# the same Qwen4-35B-A3B on the single NVIDIA GB10 with TP1 / PP1 and prefix
# caching, but with speculative decoding DISABLED and the attention block size
# left to vLLM's own derivation.
#
# Why this variant exists: the full-20261207 round ran MTP-7 with
# --block-size 3360 and measured ~94 ms per engine step at C1. Its
# server_spec_pos_accept averaged 0.70 / 0.29 / 0.08 / 0.02 / 0.003 / 0 / 0, so
# five of the seven draft forwards were wasted while still being paid for in
# step latency, and the engine rounded the requested 3360 block up to 6720 to
# match the mamba page, padding mamba pages by 204.35% and cutting the KV cache
# to 983,849 tokens. This round isolates both effects.
#
# Deviations from the user's recipe, unchanged from full-20261207:
#   * FP8 checkpoint at /home/devv/models/Qwen4-35B-A3B-FP8 (57G). The BF16
#     checkpoint at /home/devv/models/Qwen4-35B-A3B (106G) exhausted GB10
#     unified memory (NVRM NV_ERR_NO_MEMORY) and the host stopped answering
#     SSH. There is no /data on spark-189a.
#   * --kv-cache-dtype fp8 instead of nvfp4: GB10 is compute capability (12,1)
#     and the image's FlashInfer 0.7.6 only maps (12,0) to sm_120a, so
#     is_cake_qsa_available() is False and vLLM aborts KV init under nvfp4.
#   * --max-model-len is pinned instead of `auto` so the benchmark client can
#     be told the real limit.
#
# Omitted on purpose for this baseline:
#   * --speculative-config (MTP off: no draft forwards at all)
#   * --block-size (let vLLM derive the attention page size itself)

gpus="${GPUS:-all}"
port="${PORT:-48190}"
util="${GPU_MEMORY_UTILIZATION:-0.8}"
max_num_seqs="${MAX_NUM_SEQS:-64}"
max_num_batched_tokens="${MAX_NUM_BATCHED_TOKENS:-8192}"
max_model_len="${MAX_MODEL_LEN:-262144}"
kv_cache_dtype="${KV_CACHE_DTYPE:-fp8}"
name="${NAME:-qwen4-35b-a3b-tp1-nomtp-spark189a}"
volume="${VOLUME:-qwen4-35b-a3b-tp1-runtime}"
model_src="${MODEL_SRC:-/home/devv/models/Qwen4-35B-A3B-FP8}"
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
  --gpu-memory-utilization "$util" \
  --kv-cache-dtype "$kv_cache_dtype" \
  --attention-config.indexer_kv_dtype fp8 \
  --enable-prefix-caching \
  --disable-flashinfer-autotune \
  --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 \
  --trust-remote-code

printf 'Started %s (tp=1 gpus=%s util=%s seqs=%s batched=%s len=%s mtp=off block=auto kv=%s port=%s)\n' \
  "$name" "$gpus" "$util" "$max_num_seqs" "$max_num_batched_tokens" \
  "$max_model_len" "$kv_cache_dtype" "$port"
