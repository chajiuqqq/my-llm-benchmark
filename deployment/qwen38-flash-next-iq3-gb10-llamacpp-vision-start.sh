#!/usr/bin/env bash
# Run on spark-189a with the local UD-IQ3_XXS shards and F16 vision projector.
# An existing container is never stopped or replaced by this script.
# Set MTP_N=2 for the selected draft length. Leave unset for the no-MTP baseline.
# MTP_N=2 bash "$0" --256k-p24 selects the shared 262144-token pool for 24 slots.
# Add KV_TYPE=q8_0 to quantize both the target and draft KV caches.
# MTP_N=2 KV_TYPE=q8_0 bash "$0" --1m-p24 uses 1M shared tokens, at most 256K per slot.
set -euo pipefail

root="$HOME/models/Qwen3.8-Flash-Next-GGUF"
shards="$root/UD-IQ3_XXS"
projector="$root/mmproj-F16.gguf"
cache="$HOME/qwen38-nomtp/cuda-cache"
image=ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f
prefix=Qwen3.8-Flash-Next-UD-IQ3_XXS

for i in 1 2 3 4; do
    file="$shards/$prefix-0000$i-of-00004.gguf"
    [[ -s "$file" ]] || { echo "Missing $file" >&2; exit 1; }
done
# unsloth/Qwen3.8-Flash-Next-GGUF revision f5d175de2cf7f720d45d6064019a81fcf056e986
echo "1f7b7f0b984cf065c604360c29c8098362ed61b290db0ff12c6f360bb1a8a980  $projector" | sha256sum -c -
name=qwen38-iq3-nomtp
mounts=()
spec=(--spec-type none)
if [[ ${MTP_N:-0} != 0 ]]; then
    [[ $MTP_N =~ ^[1-9][0-9]*$ ]] || { echo "Invalid MTP_N" >&2; exit 1; }
    name="qwen38-iq3-mtp$MTP_N"
    draft="$root/MTP/mtp-Qwen3.8-Flash-Next-Q4_K_M.gguf"
    echo "8087dbb39fc73f79ac069b1debe4069a44b73ada900c8bd761569d43a5a90231  $draft" | sha256sum -c -
    mounts=(-v "$draft:/mtp.gguf:ro")
    spec=(--spec-type draft-mtp --spec-draft-model /mtp.gguf --spec-draft-ngl 999 --spec-draft-n-max "$MTP_N")
fi
context=(-c 8192 -np 1)
if [[ $# == 1 && $1 == --256k-p24 ]]; then
    name+=-256k-p24
    context=(-c 262144 -np 24 --kv-unified --metrics)
elif [[ $# == 1 && $1 == --1m-p24 ]]; then
    [[ ${KV_TYPE:-f16} == q8_0 ]] || { echo "Use KV_TYPE=q8_0 for the 1M pool on GB10" >&2; exit 1; }
    name+=-1048576-p24
    context=(-c 1048576 -np 24 --kv-unified --kv-unified-per-slot 262144
             --cache-ram 0 --ctx-checkpoints 0 --metrics)
elif (( $# )); then
    echo "Usage: $0 [--256k-p24|--1m-p24]" >&2
    exit 1
fi
case ${KV_TYPE:-f16} in
    f16) kv=(-ctk f16 -ctv f16) ;;
    q8_0)
        name+=-q8
        kv=(-ctk q8_0 -ctv q8_0)
        if [[ ${MTP_N:-0} != 0 ]]; then
            kv+=(-ctkd q8_0 -ctvd q8_0)
        fi
        ;;
    *) echo "KV_TYPE must be f16 or q8_0" >&2; exit 1 ;;
esac
mkdir -p "$cache"
exec docker run -d --name "$name" --gpus all \
    -p 127.0.0.1:18080:8080 --health-start-period=5m --health-interval=10s \
    -v "$cache:/root/.nv/ComputeCache" -e HF_HUB_OFFLINE=1 \
    -v "$shards:/models:ro" -v "$projector:/mmproj.gguf:ro" \
    "${mounts[@]}" "$image" --mmproj /mmproj.gguf -lv 4 \
    -m "/models/$prefix-00001-of-00004.gguf" -a qwen38-flash-next-iq3 \
    --host 0.0.0.0 --port 8080 -ngl 999 --split-mode none --fit off \
    --load-mode none --lazy-mode off "${context[@]}" -b 512 -ub 256 \
    "${kv[@]}" "${spec[@]}" --reasoning off
