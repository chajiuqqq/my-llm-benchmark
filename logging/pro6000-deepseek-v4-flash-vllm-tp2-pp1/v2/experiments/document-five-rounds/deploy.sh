#!/usr/bin/env bash
set -euo pipefail
# Run on aiserver03. The previous container is preserved for rollback.
# Digest actually resolved from the document's dated release tag on this run.
image=ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522
container=ds4-0731-kk-tp2-20261010
docker image inspect "$image" >/dev/null
if docker container inspect "$container" >/dev/null 2>&1; then
  printf 'Container already exists: %s; inspect it before rerunning.\n' "$container" >&2
  exit 1
fi
if [ "$(docker inspect ds4-0731-r27 --format '{{.State.Running}}')" != false ]; then
  printf 'Original ds4-0731-r27 must be stopped first.\n' >&2
  exit 1
fi
docker run -d --name "$container" --init --restart unless-stopped \
  --gpus '"device=0,1"' --network host --ipc host --shm-size 32g \
  --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  --mount type=bind,src=/data2/DeepSeek-V4-Flash-0731,dst=/model,readonly \
  --mount type=bind,src=/root/.cache/huggingface,dst=/root/.cache/huggingface \
  --mount type=volume,src=ds4-0731-kk-tp2-20261010-runtime,dst=/cache \
  -e PROFILE=ds4-flash -e HARDWARE_PROFILE=rtx-pro-6000-pcie \
  -e TP=2 -e DCP=1 -e PORT=48000 \
  -e MAX_NUM_SEQS=8 -e MAX_NUM_BATCHED_TOKENS=4096 \
  -e MAX_MODEL_LEN=1048576 -e GPU_MEMORY_UTILIZATION=0.975 \
  "$image" --model /model --served-model-name DeepSeek-V4-Flash-0731 \
  --mode dspark --draft-tokens 5 \
  --override-generation-config '{"temperature":1.0,"top_p":1.0}'
