#!/usr/bin/env bash
set -euo pipefail
# Run on aiserver03 (10.10.80.30). Start the document-profile
# DeepSeek-V4-Flash-Vision-Exp server with TP2 / DCP1 / DSpark K3 on GPU4/5.
#
# The repository's ds4-vision profile (models/deepseek-v4-flash-vision.md)
# documents TP2/DCP1/K3 as the supported topology for this model; this script
# pins the exact image digest already present on the host and overrides the
# model path / port / GPU set for the local checkpoint copy.
#
# Intentional deviations from the profile default, recorded in README.md:
#   * GPU set 4,5 (profile doc uses 0,1; host 0/1 belong to ds4-0731)
#   * PORT 48010, GPU_MEMORY_UTILIZATION 0.95 (profile default 0.975 lowered to
#     leave headroom for the co-located bge-m3 embedding service on GPU4)
#   * MAX_NUM_SEQS 4 is the profile default, kept as-is
#   * --restart no: test deployment, must not restart-loop or hold GPUs
#
# A fresh named volume is used: the B12X JIT cache is keyed per model profile,
# so the first start compiles the ds4-vision kernels (~30+ min).
#
# Defaults can be overridden (see deploy-tp-mode.sh in the ds4-0731 deployment).

gpus="${GPUS:-4,5}"
port="${PORT:-48010}"
util="${GPU_MEMORY_UTILIZATION:-0.95}"
max_num_seqs="${MAX_NUM_SEQS:-4}"
max_num_batched_tokens="${MAX_NUM_BATCHED_TOKENS:-4096}"
name="${NAME:-ds4-vision-tp2-45-20261103}"
volume="${VOLUME:-ds4-vision-tp2-45-runtime}"
model_src="${MODEL_SRC:-/data2/DeepSeek-V4-Flash-Vision-Exp}"
bench_src="${BENCH_SRC:-/home/pindev/bench-client}"
image=ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522

docker image inspect "$image" >/dev/null || { echo "image not found: $image" >&2; exit 1; }
if [ ! -f "$bench_src/llm_decode_bench.py" ]; then
  echo "bench client missing: $bench_src/llm_decode_bench.py" >&2
  exit 1
fi
if docker container inspect "$name" >/dev/null 2>&1; then
  stale="${name}-prev-$(date -u +%Y%m%dT%H%M%SZ)"
  docker rename "$name" "$stale"
  printf 'Renamed existing container to %s\n' "$stale" >&2
fi

docker run -d --name "$name" --init --restart no \
  --gpus "\"device=${gpus}\"" --network host --ipc host --shm-size 32g \
  --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  --mount type=bind,src="$model_src",dst=/model,readonly \
  --mount type=bind,src=/root/.cache/huggingface,dst=/root/.cache/huggingface \
  --mount type=volume,src="$volume",dst=/cache \
  --mount type=bind,src="$bench_src",dst=/opt/lil/bench,readonly \
  -e PROFILE=ds4-vision -e HARDWARE_PROFILE=rtx-pro-6000-pcie \
  -e TP=2 -e DCP=1 -e PORT="$port" \
  -e MAX_NUM_SEQS="$max_num_seqs" -e MAX_NUM_BATCHED_TOKENS="$max_num_batched_tokens" \
  -e GPU_MEMORY_UTILIZATION="$util" \
  "$image" --model /model --served-model-name DeepSeek-V4-Flash-Vision-Exp \
  --mode dspark --draft-tokens 3

printf 'Started %s (tp=2 gpus=%s util=%s port=%s model=%s volume=%s)\n' \
  "$name" "$gpus" "$util" "$port" "$model_src" "$volume"
