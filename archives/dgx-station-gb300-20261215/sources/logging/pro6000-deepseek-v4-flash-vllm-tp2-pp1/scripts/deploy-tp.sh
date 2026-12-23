#!/usr/bin/env bash
set -euo pipefail
# Run on aiserver03. Start the document-profile DeepSeek-V4-Flash-0731 server at a
# chosen tensor-parallel size. Every other ds4 container must be stopped first.
tp="${1:?usage: deploy-tp.sh <2|3|4>}"
case "$tp" in
  2) gpus='0,1' ;;
  3) gpus='0,1,2' ;;
  4) gpus='0,1,2,3' ;;
  *) printf 'tp must be 2, 3 or 4\n' >&2; exit 1 ;;
esac

image=ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522
container="ds4-0731-kk-tp${tp}-20261011"
volume="${container}-runtime"

docker image inspect "$image" >/dev/null
if docker container inspect "$container" >/dev/null 2>&1; then
  printf 'Container already exists: %s\n' "$container" >&2
  exit 1
fi
for name in ds4-0731-r27 ds4-0731-kk-tp2-20261010 "$container"; do
  state="$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null || printf 'missing')"
  if [ "$state" = true ]; then
    printf 'Cannot start %s: %s is still running.\n' "$container" "$name" >&2
    exit 1
  fi
done

docker run -d --name "$container" --init --restart unless-stopped \
  --gpus "\"device=${gpus}\"" --network host --ipc host --shm-size 32g \
  --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  --mount type=bind,src=/data2/DeepSeek-V4-Flash-0731,dst=/model,readonly \
  --mount type=bind,src=/root/.cache/huggingface,dst=/root/.cache/huggingface \
  --mount type=volume,src="$volume",dst=/cache \
  -e PROFILE=ds4-flash -e HARDWARE_PROFILE=rtx-pro-6000-pcie \
  -e TP="$tp" -e DCP=1 -e PORT=48000 \
  -e MAX_NUM_SEQS=8 -e MAX_NUM_BATCHED_TOKENS=4096 \
  -e MAX_MODEL_LEN=1048576 -e GPU_MEMORY_UTILIZATION=0.975 \
  "$image" --model /model --served-model-name DeepSeek-V4-Flash-0731 \
  --mode dspark --draft-tokens 5 \
  --override-generation-config '{"temperature":1.0,"top_p":1.0}'
