#!/usr/bin/env bash
set -euo pipefail
# Run on aiserver03. Start the document-profile DeepSeek-V4-Flash-0731 server for
# an arbitrary TP size / GPU set, with the B12X PCIe all-reduce switch exposed so
# "which all-reduce backend handles the TP group" can be varied in isolation.
#
#   ALLREDUCE_MODE=default  -> document profile (B12X PCIe all-reduce on)
#   ALLREDUCE_MODE=off      -> VLLM_ENABLE_PCIE_ALLREDUCE=0 (also disables the
#                              fused all-reduce+RMSNorm pass; TP2 previously
#                              crashed here via the legacy custom all-reduce)
#   ALLREDUCE_MODE=band0    -> keep B12X enabled (so the legacy custom
#                              all-reduce stays out of the dispatch list) but
#                              zero BOTH size bands, so every TP all-reduce
#                              falls through to PYNCCL / NCCL.
#
# Examples:
#   TP=2 GPUS=0,1 PORT=48000 UTIL=0.975 ALLREDUCE_MODE=band0 \
#     NAME=ds4-0731-kk-tp2-band0-20261011 ./deploy-tp-mode.sh
#   TP=4 GPUS=3,4,5,6 PORT=48001 UTIL=0.96 ./deploy-tp-mode.sh
#
# RESTART_POLICY (default "no") is passed straight to --restart. Keep the
# default for sweeps: a config that fails to start (bad utilization, busy card)
# would otherwise restart-loop and keep holding GPU memory. For the container
# that is meant to stay up, pass RESTART_POLICY=unless-stopped (that is what
# ds4-0731-kk-tp2-u965-20261011 runs with: survive a host reboot, but stay down
# after an explicit `docker stop`).

mode="${ALLREDUCE_MODE:-default}"
tp="${TP:-4}"
gpus="${GPUS:-3,4,5,6}"
util="${UTIL:-0.975}"
port="${PORT:-48001}"
restart_policy="${RESTART_POLICY:-no}"
image=ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522
name="${NAME:-ds4-0731-kk-tp${tp}-20261011}"
# Reuse the warm per-configuration JIT cache; a fresh volume costs ~35 min.
volume="${VOLUME:-ds4-0731-kk-tp${tp}-20261011-runtime}"

case "$mode" in
  default) allreduce_env=() ;;
  off)     allreduce_env=(-e VLLM_ENABLE_PCIE_ALLREDUCE=0) ;;
  band0)   allreduce_env=(-e VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0KB
                          -e VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0KB) ;;
  *) printf 'ALLREDUCE_MODE must be default, off or band0\n' >&2; exit 1 ;;
esac

docker image inspect "$image" >/dev/null
if docker container inspect "$name" >/dev/null 2>&1; then
  # Keep the previous attempt (and its log) instead of deleting it; a failed
  # start must not block a retry at a corrected utilization.
  stale="${name}-prev-$(date -u +%Y%m%dT%H%M%SZ)"
  docker rename "$name" "$stale"
  printf 'Renamed existing container to %s\n' "$stale" >&2
fi

docker run -d --name "$name" --init --restart "$restart_policy" \
  --gpus "\"device=${gpus}\"" --network host --ipc host --shm-size 32g \
  --ulimit memlock=-1 --ulimit stack=67108864:67108864 \
  --mount type=bind,src=/data2/DeepSeek-V4-Flash-0731,dst=/model,readonly \
  --mount type=bind,src=/root/.cache/huggingface,dst=/root/.cache/huggingface \
  --mount type=volume,src="$volume",dst=/cache \
  -e PROFILE=ds4-flash -e HARDWARE_PROFILE=rtx-pro-6000-pcie \
  -e TP="$tp" -e DCP=1 -e PORT="$port" \
  -e MAX_NUM_SEQS=8 -e MAX_NUM_BATCHED_TOKENS=4096 \
  -e MAX_MODEL_LEN=1048576 -e GPU_MEMORY_UTILIZATION="$util" \
  "${allreduce_env[@]}" \
  "$image" --model /model --served-model-name DeepSeek-V4-Flash-0731 \
  --mode dspark --draft-tokens 5 \
  --override-generation-config '{"temperature":1.0,"top_p":1.0}'

printf 'Started %s (tp=%s mode=%s util=%s port=%s gpus=%s volume=%s restart=%s)\n' \
  "$name" "$tp" "$mode" "$util" "$port" "$gpus" "$volume" "$restart_policy"
