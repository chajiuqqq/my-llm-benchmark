# Adds MXFP4-packed Engram table support (vllm-project/vllm#61530, merged
# 2026-11-11) to vllm/vllm-openai:latest, which ships vLLM 0.34.0 without it.
# Required by nvidia/DeepSeek-V4.1-Flash-NVFP4 (engram_embed_quant=mxfp4).
FROM docker.1ms.run/vllm/vllm-openai:latest
COPY engram.py.patched /usr/local/lib/python3.12/dist-packages/vllm/models/deepseek_v41/common/engram.py
