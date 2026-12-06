#!/usr/bin/env bash
set -euo pipefail
# Run on aiserver03 (10.10.80.30). Start DeepSeek-V4-Flash-Vision-Exp with
# TP2 / DCP1 / DSpark K3 on GPU0/1 — the slot previously used by the
# ds4-0731 text service (port 48000).
#
# v2 relative to v1 (v1 = GPU4/5, port 48010, 4 decode slots):
#   * GPU set 0,1            (NUMA0, same pair the ds4-0731 TP2 run used)
#   * PORT 48000             (takes over the ds4-0731 endpoint; that container
#                             is stopped, not removed — restore with
#                             `docker start ds4-0731-kk-tp2-u965-20261011`)
#   * MAX_NUM_SEQS 8         (was 4)
#   * MAX_CUDAGRAPH_CAPTURE_SIZE 32  (was 8). This knob counts *tokens per
#     forward*, not sequences: with DSpark K3 the runtime's decode_query_len is
#     num_speculative_tokens + 1 = 4, and vLLM's uniform-decode graph derives
#     num_reqs = num_tokens // decode_query_len (vllm/v1/worker/gpu/model_runner.py).
#     So 8 decode slots need 8 x 4 = 32, and cudagraph sizes must be multiples
#     of 4 (vllm/config/compilation.py). The first attempt used 8, which only
#     covered 2 sequences: C1/C2 stayed on graphs while C4/C8 fell back to eager
#     and dropped from ~323 to 26.9 tok/s at C4 (TPOT 12.6 -> 147 ms). The v1
#     run's "auto" resolved to 16 for 4 slots = 4 x 4, confirming the rule.
#   * GPU_MEMORY_UTILIZATION 0.965  (was 0.95; GPU0/1 are now dedicated)
#   * MAX_PARALLEL_PREFILLS=auto, PREFILL_COMPUTE_SHARE=auto,
#     PREFILL_POLICY=decode-aware   (same scheduling trio the ds4-0731 run used)
#   * OVERRIDE_GENERATION_CONFIG adds max_new_tokens=16384: per vLLM's
#     ModelConfig, `max_new_tokens` in the generation config is a server-wide
#     cap on output tokens for every request (16384 = "16k output limit").
#   * restart unless-stopped  (service deployment, survives host reboot)
#
# The JIT cache volume from v1 is reused deliberately: it is keyed by the
# ds4-vision profile, so the B12X kernel plans and inductor/triton caches are
# mostly hits and startup does not repeat the full ~16 min compile.

gpus="${GPUS:-0,1}"
port="${PORT:-48000}"
util="${GPU_MEMORY_UTILIZATION:-0.965}"
max_num_seqs="${MAX_NUM_SEQS:-8}"
max_cgbs="${MAX_CUDAGRAPH_CAPTURE_SIZE:-32}"
max_num_batched_tokens="${MAX_NUM_BATCHED_TOKENS:-4096}"
prefill_policy="${PREFILL_POLICY:-decode-aware}"
prefill_share="${PREFILL_COMPUTE_SHARE:-auto}"
max_parallel_prefills="${MAX_PARALLEL_PREFILLS:-auto}"
max_new_tokens="${MAX_NEW_TOKENS:-16384}"
restart_policy="${RESTART_POLICY:-unless-stopped}"
name="${NAME:-ds4-vision-tp2-01-20261103}"
volume="${VOLUME:-ds4-vision-tp2-45-runtime}"
model_src="${MODEL_SRC:-/data2/DeepSeek-V4-Flash-Vision-Exp}"
bench_src="${BENCH_SRC:-/home/pindev/bench-client}"
image=ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522

docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 1; }
[ -f "$bench_src/llm_decode_bench.py" ] || { echo "bench client missing: $bench_src" >&2; exit 1; }
if docker container inspect "$name" >/dev/null 2>&1; then
  stale="${name}-prev-$(date -u +%Y%m%dT%H%M%SZ)"
  docker rename "$name" "$stale"
  printf 'Renamed existing container to %s\n' "$stale" >&2
fi

docker run -d --name "$name" --init --restart "$restart_policy" \
  --gpus "\"device=${gpus}\"" --network host --ipc host --shm-size 32g \
  --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  --mount type=bind,src="$model_src",dst=/model,readonly \
  --mount type=bind,src=/root/.cache/huggingface,dst=/root/.cache/huggingface \
  --mount type=volume,src="$volume",dst=/cache \
  --mount type=bind,src="$bench_src",dst=/opt/lil/bench,readonly \
  -e PROFILE=ds4-vision -e HARDWARE_PROFILE=rtx-pro-6000-pcie \
  -e TP=2 -e DCP=1 -e PORT="$port" \
  -e MAX_NUM_SEQS="$max_num_seqs" \
  -e MAX_CUDAGRAPH_CAPTURE_SIZE="$max_cgbs" \
  -e MAX_NUM_BATCHED_TOKENS="$max_num_batched_tokens" \
  -e GPU_MEMORY_UTILIZATION="$util" \
  -e PREFILL_POLICY="$prefill_policy" \
  -e PREFILL_COMPUTE_SHARE="$prefill_share" \
  -e MAX_PARALLEL_PREFILLS="$max_parallel_prefills" \
  -e OVERRIDE_GENERATION_CONFIG="{\"temperature\":1.0,\"top_p\":0.95,\"max_new_tokens\":${max_new_tokens}}" \
  "$image" --model /model --served-model-name DeepSeek-V4-Flash-Vision-Exp \
  --mode dspark --draft-tokens 3

printf 'Started %s (tp=2 gpus=%s util=%s seqs=%s cgbs=%s port=%s prefill=%s/%s/%s max_output=%s restart=%s volume=%s)\n' \
  "$name" "$gpus" "$util" "$max_num_seqs" "$max_cgbs" "$port" \
  "$prefill_policy" "$prefill_share" "$max_parallel_prefills" "$max_new_tokens" \
  "$restart_policy" "$volume"
