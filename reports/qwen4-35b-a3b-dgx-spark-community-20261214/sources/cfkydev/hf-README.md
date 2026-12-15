---
license: apache-2.0
language:
  - en
  - zh
base_model: Qwen/Qwen4-35B-A3B
base_model_relation: quantized
library_name: sglang
pipeline_tag: text-generation
tags:
  - qwen4
  - qwen4-moe
  - dgx-spark
  - gb10
  - sm121
  - blackwell
  - nvfp4
  - fp8
  - quantized
  - modelopt
  - sglang
  - dflash2
  - speculative-decoding
  - 1m-context
  - roce
  - rocenante
---

# Qwen4-35B-A3B-NVFP4-DGX-Spark

Mixed-precision NVFP4 + Tier-1 FP8 checkpoint of [`Qwen/Qwen4-35B-A3B`](https://huggingface.co/Qwen/Qwen4-35B-A3B) (derived from [`RadixArk/Qwen4-35B-A3B-NVFP4`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-NVFP4)) packaged with SM121 (`GB10`) CUDA/Triton kernels, a strictly lossless SGLang decode/verify optimization pack, **RoCEnante** one-shot RoCE v2 AllReduce (`TP=2`), lossless DFlash2 speculation, and 1× / 2× NVIDIA DGX Spark launchers — verified up to **full 1M context (`1,048,576`) on both 1× and 2× Spark** with exact **BF16 KV cache** and **FP32 GDN state**.

## Summary (v2 Lossless Pack + RoCEnante)

| Setup | 768-tok Decode (Code / Math / JSON / Prose) | Sampled `T=0.7` (`SS1`, Code / Prose) | Concurrency (Code, 512 tok/req) | Verified SWE-Trace Context | Free RAM / Node @ 1M |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2× Spark Stock FP8 (no spec) | ~46 tok/s | ~46 tok/s | 137 @ C=4 / 203 @ C=8 / 200 @ C=16 | 64K | 74.7 / 13.4 GiB *(64K)* |
| **1× Spark (TP=1, this repo)** | **219.5 / 169.0 / 144.0 / 93.1 tok/s** | **197.9 / 100.3 tok/s** | **317.1 @ C=4 / 503.3 @ C=8** | **1M** (`999,635` tok, `2,586` prefill, **`100.4` decode**, 5/5 PASS) | **33.5 GiB** |
| **2× Spark (TP=2, RoCEnante)** | **280.6 / 254.4 / 201.0 / 142.8 tok/s** | **244.8 / 127.3 tok/s** | **469.5 @ C=4 / 847.9 @ C=8 / 1,111.5 @ C=16** | **1M** (`999,636` tok, **`3,636`** prefill, **`103.8` decode**, 5/5 PASS) | **48.6 / 50.2 GiB** |

- **Long-context cold SWE-trace prefill (`2× Spark`):** **`5,968 tok/s`** at 64K (`11.8s`), **`6,028 tok/s`** at 128K (`22.9s`), **`5,686 tok/s`** at 256K (`49.3s`), **`4,775 tok/s`** at 512K (`114.8s`), and **`3,636 tok/s`** at ~1M (`999,636` tokens in `275.0s`, `5/5` needle+port recall PASS, **`103.8 tok/s`** post-TTFT decode).
- **Long-context cold SWE-trace prefill (`1× Spark`):** **`3,827 tok/s`** at 64K (`18.5s`), **`3,979 tok/s`** at 128K (`34.7s`), **`3,770 tok/s`** at 256K (`74.3s`), **`3,259 tok/s`** at 512K (`168.2s`), and **`2,586 tok/s`** at ~1M (`999,635` tokens in `386.5s`, `5/5` recall PASS, **`100.4 tok/s`** post-TTFT decode).
- **Teacher-forced fidelity vs. unmodified `RadixArk/Qwen4-35B-A3B-NVFP4`:**
  - **Decode (`256` M=1 steps):** median KLD **`0.00278`** (mean `0.0297`), **`94.53%`** top-1 / **`99.22%`** top-5 agreement, perplexity ratio **`0.979×`** (`1.970` vs `2.011`).
  - **Prefill (`3,723` tokens, hybrid CUTLASS NVFP4 W4A4 MoE):** median KLD **`0.00890`**, **`97.90%`** top-5 agreement, perplexity ratio **`0.99975×`** (`4.3072` vs `4.3083`).

## What's in this checkpoint vs. runtime patches

Checkpoint weights (~43 GB, 11 shards):
- Keeps NVFP4 routed MoE experts and FP8 PLE from `RadixArk/Qwen4-35B-A3B-NVFP4`.
- Quantizes 131 large dense linears (`linear_attn.{in_proj_qkv,in_proj_z,out_proj}`, `self_attn.{q,k,v,o}_proj`, and `lm_head`) from `3.58 GB` BF16 to `1.79 GB` `FP8_BLOCK_SCALES [128,128]`.
- Leaves `shared_expert.*`, hyper-connections, GDN `in_proj_a/b`/`conv1d`, routers, QSA indexer, norms, embeddings, **BF16 KV cache**, and **FP32 GDN state** untouched.

Runtime patches (`kernels/`, `patches/`, mounted automatically by `serve.sh` and `serve_1x_spark.sh`):
- **Bitwise-Exact 4-Bit Tensor Core Screened Verify `lm_head` (`TP=1`, `patches/screened_lm_head.py`):** Streams a 4-bit group-128 shadow with exact per-row L2 Cauchy-Schwarz upper bounds (`mma.sync.aligned.m16n8k16`) and evaluates exact FP8 weights on surviving rows (`0.00–0.12%`), delivering **100.00% bitwise-identical `argmax_id` and `max_logit`** (`1.82×` faster `lm_head`, `-1.05 ms/step` on 1× Spark greedy verify; exact FP8 fallback on `T > 0` sampled requests).
- **RoCEnante One-Shot RoCE AllReduce (`TP=2`, `patches/b12x_roce_ar.py`):** Routes small/medium TP=2 AllReduces (`≤ 2 MB`) through `flashinfer.experimental.b12x.comm.roce` directly over dual-rail ConnectX-7 RDMA (`rocep1s0f0,roceP2p1s0f0`), with automatic NCCL fallback above `2 MB`.
- **Strictly Lossless SGLang Runtime Pack (`patches/lossless/`):**
  - **ReplaySSM + `GV1`/`GR1`:** `--enable-linear-replayssm-spec --linear-replayssm-cache-len 32`, tuned verify warps/stages (`2/3`), and deferred FP32 GDN state folds (`fold_every_commit=False`).
  - **`PE1` + `EG1`:** Early sequence-length publish + post-verify Mamba/GDN/PLE state commit CUDA graph.
  - **`SP1` + `GA1` + `SMP2`:** Sync-free SWA `fast_prefill_plan`, in-place Triton flash-decoding QSA decode/verify gather (eliminating 10-layer scratch KV copies and keeping `>100 tok/s` decode at 1M context), and high-priority QSA indexer stream.
  - **`MS1` + `SK1`:** Fused routed-expert sum + shared-expert sigmoid gate, fast single-CTA `moe_align`, and persistent Marlin MoE workspace.
  - **`SS1` + `VL1`/`VL3`:** Top-k sparse sampled verification (`temp > 0`), plus learned GPU-side adaptive verify length (`tau=0.11`, automatically guarded to `TP=1` only).
- **SM121 Prefill & Decode Kernels (`kernels/`, `patches/`):**
  - Hybrid NVFP4 W4A4 FlashInfer CUTLASS prefill MoE (`M ≥ 256`) + Marlin W4A16 decode MoE (`M < 256`), fused 4-accumulator lossless BF16 Triton prefill `hc_mix` (`-5.37 GB/4K chunk`), QSA SMEM-split `(16, 2, 1)` chunk prefill, block-wise symmetric INT8 split-K decode `hc_mix` (`K=256/R=64`), fused `hc_combine + grouped_gemma_rmsnorm`, 16-warp GDN gated RMSNorm+FP8, and lossless small-M BF16 GEMM.
  - Lossless DFlash2 (`block_size=8`) with runtime W4A16_NVFP4 draft quantization, single-shot packed draft AllGather, and optional 40,960-token pruned draft head (`draft_vocab_ids.json`; target verification still runs full 248,320 vocab).
  - Cortex-X925 P-core pinning (`--cpuset-cpus=5-9,15-19`), `--hybrid-cache-checkpoints-level 3`, `--mamba-track-interval 1024`, `--sleep-on-idle`.

> Launching the checkpoint with plain `sglang.launch_server` works for the FP8 weights, but requires the included launchers (or bind-mounting `kernels/` and `patches/`) to activate the SM121 kernels, lossless SGLang pack, RoCEnante, and DFlash2 optimizations.

## Benchmarks

![Streaming Workloads 1x vs 2x DGX Spark](assets/streaming_workloads_1x_vs_2x.png)

![Concurrency Scaling C=1 to C=16](assets/concurrency_scaling_c1_c16.png)

![Context Scaling 64K to 1M](assets/context_scaling_8k_to_1m.png)

![Teacher-Forced KLD Fidelity](assets/kld_fidelity_per_domain.png)

## Requirements

- 1× or 2× NVIDIA DGX Spark (`GB10`, `sm_121`, 128 GB unified memory per node; 200GbE RoCE v2 for 2×)
- Tested on NVIDIA driver `580.178.04` with `docker pull lmsysorg/sglang:qwen4`
- `huggingface_hub` CLI (`pip install -U huggingface_hub` or `uv tool install huggingface_hub`)

## Quick Start

### 1. Download checkpoint and draft model

```bash
hf download cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark \
  --local-dir /models/Qwen4-35B-A3B-NVFP4-DGX-Spark

hf download RadixArk/Qwen4-35B-A3B-Dflash2 \
  --local-dir /models/Qwen4-35B-A3B-Dflash2
```

### 2. Serve on 1× DGX Spark (up to full 1M context)

```bash
cd /models/Qwen4-35B-A3B-NVFP4-DGX-Spark
MODEL_DIR=/models/Qwen4-35B-A3B-NVFP4-DGX-Spark \
DRAFT_MODEL_DIR=/models/Qwen4-35B-A3B-Dflash2 \
./serve_1x_spark.sh start
```

For full **1M context on a single DGX Spark** (`~34 GiB` free RAM):

```bash
CONTEXT_LENGTH=1048576 MAX_TOTAL_TOKENS=1064960 MAX_MAMBA_CACHE_SIZE=64 \
MEM_FRACTION_STATIC=0.80 ./serve_1x_spark.sh start
```

### 3. Serve on 2× DGX Spark (TP=2 over 200GbE RoCE v2 + RoCEnante)

Place both model directories at the same absolute Linux path on both nodes (e.g., NFSv4.2 or local copies):

```bash
cd /models/Qwen4-35B-A3B-NVFP4-DGX-Spark
cp .env.example .env
$EDITOR .env
./serve.sh start
```

For full **1M context on 2× Spark** (`~47–49 GiB` free/node with hybrid prefill MoE + RoCEnante):

```bash
CONTEXT_LENGTH=1048576 MAX_TOTAL_TOKENS=1179648 MAX_MAMBA_CACHE_SIZE=256 ./serve.sh start
```

### 4. Test the OpenAI endpoint

Both launchers enable `--reasoning-parser qwen4`, `--tool-call-parser qwen4`, `--enable-metrics`, `--enable-cache-report`, and `--stream-response-default-include-usage`.

```bash
curl -s http://127.0.0.1:8888/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen4-35B-A3B-NVFP4",
    "messages": [{"role": "user", "content": "Compute 17 * 23 and return only the integer."}],
    "max_tokens": 32,
    "temperature": 0.0,
    "chat_template_kwargs": {"enable_thinking": false}
  }'
```

## Repo Layout

- `model-*.safetensors`, `config.json`, `hf_quant_config.json`, `tokenizer*` — mixed-precision checkpoint
- `draft_vocab_ids.json` — optional 40,960-token draft vocab subset (`99.86%` coverage)
- [`serve.sh`](./serve.sh), [`.env.example`](./.env.example), [`serve_1x_spark.sh`](./serve_1x_spark.sh) — 2× and 1× DGX Spark launchers
- [`kernels/`](./kernels/), [`patches/`](./patches/) — SM121 CUDA/Triton kernels, `b12x_roce_ar.py` (RoCEnante adapter), and `patches/lossless/` SGLang runtime patches

## License & Credits

Apache-2.0 (see [`LICENSE`](./LICENSE) and [`NOTICE`](./NOTICE)). Built on [`Qwen/Qwen4-35B-A3B`](https://huggingface.co/Qwen/Qwen4-35B-A3B), [`RadixArk/Qwen4-35B-A3B-NVFP4`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-NVFP4), [`RadixArk/Qwen4-35B-A3B-Dflash2`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2), [SGLang](https://github.com/sgl-project/sglang), [`flashinfer.experimental.b12x`](https://github.com/local-inference-lab/b12x) (RoCEnante), lossless SGLang campaign patches adapted from [`Alssndr0/qwen4-35b-a3b-spark`](https://github.com/Alssndr0/qwen4-35b-a3b-spark) & [`sojufx/Qwen4-35B-A3B-NVFP4-DGX-Spark-Recipe`](https://github.com/sojufx/Qwen4-35B-A3B-NVFP4-DGX-Spark-Recipe), and `draft_vocab_ids.json` from [`lxe/q4x`](https://github.com/lxe/q4x).
