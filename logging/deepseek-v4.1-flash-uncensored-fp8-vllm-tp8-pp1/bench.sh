#!/usr/bin/env bash
set -euo pipefail
CONTAINER=ds41-uncensored-tp8
OUT=/cache/bench-20261111
MODEL=DeepSeek-V4.1-Flash-UNCENSORED
docker exec "$CONTAINER" mkdir -p "$OUT"
# Warmup is separate from the saved measurements.
docker exec "$CONTAINER" vllm bench serve --backend vllm --base-url http://127.0.0.1:8000 --endpoint /v1/completions --model "$MODEL" --tokenizer /models/DeepSeek-V4.1-Flash --dataset-name random --random-input-len 128 --random-output-len 64 --num-prompts 2 --max-concurrency 1 --ignore-eos
for concurrency in 1 8 32; do
  docker exec "$CONTAINER" vllm bench serve --backend vllm --base-url http://127.0.0.1:8000 --endpoint /v1/completions --model "$MODEL" --tokenizer /models/DeepSeek-V4.1-Flash --dataset-name random --random-input-len 128 --random-output-len 512 --num-prompts "$((concurrency * 4))" --max-concurrency "$concurrency" --request-rate inf --ignore-eos --seed 42 --save-result --save-detailed --result-dir "$OUT" --result-filename "decode-c${concurrency}.json"
done
for input_len in 8192 32768; do
  docker exec "$CONTAINER" vllm bench serve --backend vllm --base-url http://127.0.0.1:8000 --endpoint /v1/completions --model "$MODEL" --tokenizer /models/DeepSeek-V4.1-Flash --dataset-name random --random-input-len "$input_len" --random-output-len 16 --num-prompts 4 --max-concurrency 1 --request-rate inf --ignore-eos --seed "$input_len" --save-result --save-detailed --result-dir "$OUT" --result-filename "prefill-${input_len}.json"
done
