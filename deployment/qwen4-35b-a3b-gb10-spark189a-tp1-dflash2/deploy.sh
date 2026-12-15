#!/usr/bin/env bash
set -euo pipefail
tools_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
model_src=/model
dflash_src=/dflash-model
serve_script="$tools_dir/serve.sh"
patch_script="$tools_dir/apply_dflash2_taps.py"

[ -f "$model_src/config.json" ] || { echo "target weights missing: $model_src" >&2; exit 1; }
[ -f "$dflash_src/config.json" ] || { echo "drafter weights missing: $dflash_src" >&2; exit 1; }
[ -f "$tools_dir/serve.sh" ] || { echo "serve script missing: $tools_dir/serve.sh" >&2; exit 1; }
[ -f "$tools_dir/apply_dflash2_taps.py" ] || { echo "patch script missing" >&2; exit 1; }

export MODEL_PATH=/model
export DFLASH_MODEL_PATH=/dflash-model
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export VLLM_USE_RUST_FRONTEND="${VLLM_USE_RUST_FRONTEND:-1}"
export VLLM_DISABLED_KERNELS="${VLLM_DISABLED_KERNELS:-FlashInferFp8DeepGEMMDynamicBlockScaledKernel,DeepGemmFp8BlockScaledMMKernel,CutlassFp8BlockScaledMMKernel,B12xFp8BlockScaledMMKernel,MarlinFP8ScaledMMLinearKernel}"
printf 'qwen4-dflash2 env VLLM_USE_RUST_FRONTEND=%s VLLM_DISABLED_KERNELS=%s QWEN4_DFLASH_TRIM_VOCAB=%s QWEN4_DFLASH_TRIM_QUANT=%s VLLM_MARLIN_USE_ATOMIC_ADD=%s\n' \
  "$VLLM_USE_RUST_FRONTEND" "$VLLM_DISABLED_KERNELS" "${QWEN4_DFLASH_TRIM_VOCAB:-}" \
  "${QWEN4_DFLASH_TRIM_QUANT:-}" "${VLLM_MARLIN_USE_ATOMIC_ADD:-}"

exec bash "$serve_script"
