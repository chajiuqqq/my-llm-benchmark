#!/usr/bin/env bash
set -euo pipefail
# Delegate to the shared benchmark runnable (benchmark/run.py).
# Run on the server host with the benchmark dir present at the
# repo-relative path. run.py writes to the specified local directory.
#
#   CONCURRENCY=1,2,4 ROUNDS=1 \
#     bash bench.sh results/ds4-vision-quick KV_BUDGET MODEL_CONTEXT_LIMIT
#
# KV_BUDGET must come from the actual startup log (shared logical KV tokens);
# MODEL_CONTEXT_LIMIT from the served max-model-len. Omit both to use the
# orchestration defaults (they will under-estimate for a 1M-limit service).
#
# Default concurrency caps at 4 because the ds4-vision profile runs
# MAX_NUM_SEQS=4: a C8 warmup can never reach running_reqs>=8 and would time
# out as an invalid cell (the reference vision benchmark also used C4 as top).

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
result_dir="${1:?Usage: bash bench.sh LOCAL_RESULT_DIR [KV_BUDGET] [MODEL_CONTEXT_LIMIT]}"
kv_budget="${2:-}"
model_ctx="${3:-}"

exec python3 "$script_dir/../../benchmark/run.py" "${LOCAL_DIR:-$result_dir}" \
  --model DeepSeek-V4-Flash-Vision-Exp \
  --host http://127.0.0.1:48010 \
  --concurrency "${CONCURRENCY:-1,2,4}" \
  --rounds "${ROUNDS:-1}" \
  --kv-budget "${kv_budget:-814460}" \
  --model-context-limit "${model_ctx:-814336}"
