#!/usr/bin/env bash
set -euo pipefail
bench_client="${1:-/tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py}"
result_dir="${2:-$(cd -- "$(dirname -- "$0")" && pwd)}"
mkdir -p "$result_dir"
common=(python3 "$bench_client"
  --host http://10.10.80.30:48000 --model DeepSeek-V4-Flash-0731
  --display-mode plain --no-hw-monitor --no-resume --respect-eos
  --temperature 1 --token-targeting exact --max-tokens 8192
  --decode-warmup-seconds 15 --kv-budget 1658649)
"${common[@]}" --skip-prefill --concurrency 1,2,4,8,16,32 \
  --contexts 0 --duration 30 --output "$result_dir/decode.json"
"${common[@]}" --prefill-only --prefill-contexts 8k,32k \
  --prefill-duration 30 --prefill-metric client \
  --output "$result_dir/prefill.json"
