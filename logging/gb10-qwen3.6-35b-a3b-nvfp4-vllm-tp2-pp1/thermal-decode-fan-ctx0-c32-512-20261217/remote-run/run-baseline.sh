#!/usr/bin/env bash
cd /home/devv/spark-bench/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp2-pp1/thermal-decode-fan-ctx0-c32-512-20261217 || exit 97
docker run --rm --name spark-vllm-bench-client-decode-fan \
  --network host --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e LLM_BENCH_NO_UPDATE_CHECK=1 \
  -v /home/devv/spark-bench/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp2-pp1/thermal-decode-fan-ctx0-c32-512-20261217:/run-bench -w /run-bench --entrypoint /bin/sh vllm/vllm-openai:latest -c \
  "python3 benchmark/run.py /run-bench/results-baseline \
    --mode baseline --rounds 1 --max-tokens 512 --duration 7200 \
    --concurrency 32 --warmup 15 --cell-warmup-timeout 1800 \
    --request-timeout 800 --contexts 0 --kv-budget 4933632 \
    --model-context-limit 135168 --host http://127.0.0.1:18000 --model Qwen3.6-35B-A3B \
    --phase-file /run-bench/phase-baseline"
echo $? >/home/devv/spark-bench/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp2-pp1/thermal-decode-fan-ctx0-c32-512-20261217/baseline.exit
