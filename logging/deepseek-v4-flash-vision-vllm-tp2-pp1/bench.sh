#!/usr/bin/env bash
set -euo pipefail
# Delegate to the shared benchmark runnable (benchmark/run.py).
#
#   bash bench.sh results/ds4-vision-v2-quick KV_BUDGET MODEL_CONTEXT_LIMIT
#
# v2 serves MAX_NUM_SEQS=8, so the concurrency ladder now includes C8 (v1 was
# capped at C4). Going past 8 would starve the warmup and mark the cell INVALID.
# Pass the KV budget and context limit printed by this startup's log.

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
result_dir="${1:?Usage: bash bench.sh LOCAL_RESULT_DIR KV_BUDGET MODEL_CONTEXT_LIMIT}"
kv_budget="${2:-}"
model_ctx="${3:-}"

exec python3 "$script_dir/../../benchmark/run.py" "${LOCAL_DIR:-$result_dir}" \
  --model DeepSeek-V4-Flash-Vision-Exp \
  --host http://127.0.0.1:48000 \
  --concurrency "${CONCURRENCY:-1,2,4,8}" \
  --rounds "${ROUNDS:-1}" \
  --kv-budget "${kv_budget:?KV_BUDGET is required; read it from the startup log}" \
  --model-context-limit "${model_ctx:?MODEL_CONTEXT_LIMIT is required; read it from /v1/models}"
