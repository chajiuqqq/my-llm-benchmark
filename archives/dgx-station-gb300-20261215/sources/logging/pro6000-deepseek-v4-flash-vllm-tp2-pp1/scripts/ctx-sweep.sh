#!/usr/bin/env bash
set -euo pipefail
# Decode throughput as a function of filled context length, plus cold prefill
# across lengths. Same protocol shape as sweep.sh so cells stay comparable.
#
#   KV_BUDGET=<tokens> ./ctx-sweep.sh <bench_client> <result_dir>
bench_client="${1:-/tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py}"
result_dir="${2:?usage: ctx-sweep.sh <bench_client> <result_dir>}"
kv_budget="${KV_BUDGET:?Set KV_BUDGET to the KV cache size reported by this server}"
bench_host="${BENCH_HOST:-http://10.10.80.30:48000}"
mkdir -p "$result_dir"

smoke="$(dirname "$0")/smoke.py"
if [ -f "$smoke" ]; then
  python3 "$smoke" --host "$bench_host" --quiet 2>&1 | tee "$result_dir/smoke.log"
  if [ "${PIPESTATUS[0]}" -ne 0 ]; then
    printf 'Smoke test failed; refusing to benchmark %s\n' "$bench_host" >&2
    exit 1
  fi
fi

common=(python3 "$bench_client"
  --host "$bench_host" --model DeepSeek-V4-Flash-0731
  --display-mode plain --no-hw-monitor --no-resume --respect-eos
  --temperature 1 --token-targeting exact --max-tokens 8192
  --decode-warmup-seconds 15 --kv-budget "$kv_budget")

# Short/mid contexts at two concurrencies.
"${common[@]}" --skip-prefill --concurrency 1,4 --contexts 0,8k,32k,128k \
  --duration 30 --output "$result_dir/decode-ctx-mid.json"

# Long contexts; single stream only, since C4 x 256K would exceed the KV pool.
"${common[@]}" --skip-prefill --concurrency 1 --contexts 256k,512k \
  --duration 20 --output "$result_dir/decode-ctx-long.json"

# Cold prefill (client TTFT metric) across lengths.
"${common[@]}" --prefill-only --prefill-contexts 8k,32k,64k,128k \
  --prefill-duration 30 --prefill-metric client \
  --output "$result_dir/prefill-ctx.json"
