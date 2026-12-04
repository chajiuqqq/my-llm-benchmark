#!/usr/bin/env bash
set -euo pipefail
# Per-context decode throughput, one ISOLATED cell per process invocation.
#
# Why isolated: running several large-context cells back to back in one
# invocation (the --no-resume batching in ctx-sweep.sh) produced cells that
# disagree with their own re-runs by 5x (C4@32k 76.8 vs 393.0, C1@512k 1.9 vs
# 160.5). One cell per invocation reproduces every time, so the table is built
# that way even though it costs an extra prefill per cell.
#
#   KV_BUDGET=<tokens> ./ctx-cells.sh <bench_client> <result_dir> [cell ...]
#   cell = <context>:<concurrency>   e.g. 32k:4
bench_client="${1:-/tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py}"
result_dir="${2:?usage: ctx-cells.sh <bench_client> <result_dir> [cell ...]}"
shift 2 || true
kv_budget="${KV_BUDGET:?Set KV_BUDGET to the KV cache size reported by this server}"
bench_host="${BENCH_HOST:-http://10.10.80.30:48000}"
mkdir -p "$result_dir"

# Default grid. C8 only up to 32K and C4 up to 256K because the KV pool at
# util 0.965 holds 1,145,270 tokens: 4x256K = 1M fits, 8x256K = 2M does not.
cells=("$@")
if [ "${#cells[@]}" -eq 0 ]; then
  cells=(
    0:1 8k:1 32k:1 128k:1 256k:1 512k:1
    0:2 8k:2 32k:2 128k:2
    0:4 8k:4 32k:4 128k:4 256k:4
    0:8 8k:8 32k:8
  )
fi

for cell in "${cells[@]}"; do
  context="${cell%%:*}"
  concurrency="${cell##*:}"
  out="$result_dir/ctx-${context}-C${concurrency}.json"
  printf '=== %s C%s -> %s\n' "$context" "$concurrency" "$out"
  python3 "$bench_client" \
    --host "$bench_host" --model DeepSeek-V4-Flash-0731 \
    --display-mode plain --no-hw-monitor --no-resume --respect-eos \
    --temperature 1 --token-targeting exact --max-tokens 8192 \
    --decode-warmup-seconds 15 --kv-budget "$kv_budget" \
    --skip-prefill --concurrency "$concurrency" --contexts "$context" \
    --duration 30 --output "$out"
done
