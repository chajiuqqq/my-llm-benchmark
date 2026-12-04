#!/usr/bin/env bash
set -euo pipefail
bench_client="${1:-/tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py}"
result_dir="${2:-$(cd -- "$(dirname -- "$0")" && pwd)}"
mkdir -p "$result_dir"
kv_budget="${KV_BUDGET:?Set KV_BUDGET to the reported kv_cache_size_tokens of the new server}"
common=(python3 "$bench_client"
  --host http://10.10.80.30:48000 --model DeepSeek-V4-Flash-0731
  --display-mode plain --no-hw-monitor --no-resume --respect-eos
  --temperature 1 --token-targeting exact --max-tokens 8192
  --decode-warmup-seconds 15 --kv-budget "$kv_budget")
for round in 1 2 3 4 5; do
  if [ -e "$result_dir/decode-$round.json" ] || [ -e "$result_dir/prefill-$round.json" ]; then
    printf 'Existing round %s; select a new result directory.\n' "$round" >&2
    exit 1
  fi
  "${common[@]}" --skip-prefill --concurrency 1,8 --contexts 0 \
    --duration 30 --output "$result_dir/decode-$round.json"
  "${common[@]}" --prefill-only --prefill-contexts 32k \
    --prefill-duration 30 --prefill-metric client \
    --output "$result_dir/prefill-$round.json"
done
