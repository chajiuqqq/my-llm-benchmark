#!/usr/bin/env bash
set -euo pipefail
# Run on the benchmark client host. One warmed cell per concurrency plus a cold
# 32K prefill, so TP2/TP3/TP4 share one measurement shape.
bench_client="${1:-/tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py}"
result_dir="${2:?usage: sweep.sh <bench_client> <result_dir>}"
kv_budget="${KV_BUDGET:?Set KV_BUDGET to the KV cache size reported by this server}"
# Endpoint the sweep talks to. Defaults to the long-lived TP2 service on 48000;
# set BENCH_HOST when the target server listens elsewhere (e.g. ...:48001).
bench_host="${BENCH_HOST:-http://10.10.80.30:48000}"
mkdir -p "$result_dir"

# Gate every sweep behind a coherence smoke test: a silently corrupted engine
# still produces plausible tok/s numbers, so check an answer first.
smoke="$(dirname "$0")/smoke.py"
if [ -f "$smoke" ]; then
  python3 "$smoke" --host "$bench_host" --quiet 2>&1 | tee "$result_dir/smoke.log"
  if [ "${PIPESTATUS[0]}" -ne 0 ]; then
    printf 'Smoke test failed; refusing to benchmark %s\n' "$bench_host" >&2
    exit 1
  fi
fi

python3 "$bench_client" \
  --host "$bench_host" --model DeepSeek-V4-Flash-0731 \
  --display-mode plain --no-hw-monitor --no-resume --respect-eos \
  --temperature 1 --token-targeting exact --max-tokens 8192 \
  --decode-warmup-seconds 15 --kv-budget "$kv_budget" \
  --skip-prefill --concurrency 1,2,4,8 --contexts 0 \
  --duration 30 --output "$result_dir/decode.json"

python3 "$bench_client" \
  --host "$bench_host" --model DeepSeek-V4-Flash-0731 \
  --display-mode plain --no-hw-monitor --no-resume --respect-eos \
  --temperature 1 --token-targeting exact --max-tokens 8192 \
  --decode-warmup-seconds 15 --kv-budget "$kv_budget" \
  --prefill-only --prefill-contexts 32k \
  --prefill-duration 30 --prefill-metric client \
  --output "$result_dir/prefill.json"
