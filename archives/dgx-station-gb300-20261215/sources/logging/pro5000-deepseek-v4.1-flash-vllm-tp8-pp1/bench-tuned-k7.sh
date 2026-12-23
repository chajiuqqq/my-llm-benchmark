#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
result_dir="${1:?Usage: bash bench-tuned-k7.sh LOCAL_RESULT_DIR [kv-budget]}"
exec python3 "$script_dir/../../benchmark/run.py" "$result_dir" \
  --suite tuned --rounds 1 --kv-budget "${2:-5722954}"
