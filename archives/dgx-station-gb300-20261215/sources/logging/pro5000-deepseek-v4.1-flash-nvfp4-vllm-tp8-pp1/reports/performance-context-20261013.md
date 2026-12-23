# DeepSeek V4.1 Flash NVFP4 / TP8 RTX PRO 5000: context sweep

Measured 2026-10-13 on eight RTX PRO 5000 72GB Blackwell GPUs, using the running NVFP4 service at `100.91.163.25:8000`. All 24 context/concurrency windows passed the shared validity checks.

The 121856-token input reduces C32 aggregate throughput by 4.5% relative to this suite's short-prompt window, while TTFT p50 rises from 0.869 to 3.289 seconds. High-concurrency throughput is close to the historical original-checkpoint sweep. C2 remains weak and is materially below that historical sweep; its different historical short-prompt results are discussed below.

## Configuration and method

Pinned image `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`, with the native NVFP4 dispatch overlay documented in [README.md](../README.md). Checkpoint revision `3431dde3247c13b5957f682b1e3c6fcae2566079`. vLLM `0.1.dev21823+g19f2c20ed`; driver 595.99.02; 300 W GPU power limit.

TP8/DCP1, B12X autotune, adaptive DSpark K7 with cost-scale 0.5, RAM Engram, 131072 total context, 32 request slots, 4096 prefill budget, GPU-only prefix cache, and measured shared logical KV budget 7,442,674 tokens. These settings match the short-prompt comparison.

`llm_decode_bench.py` v0.7.9, loopback client, one window per cell, 15-second initial warmup, 30-second steady measurement windows after full concurrency readiness, temperature 1/top-p 0.95, respect EOS, max output 8192, and exact token targeting. Context zero means zero extra padding; its actual input is 91 tokens. Other usage inputs exactly match 4096/32768/121856.

The nominal 128K scenario reserves output and calibration space within the 131072 total limit, so its actual input is 121856 (119K), not 131072. Prefix-cache reuse is allowed inside a tool run; this measures warmed decode rather than cold long-prompt prefill or fully distinct-prefix capacity.

## Aggregate output TPS (tokens/s)

| Concurrency | Short prompt | 4K | 32K | 121856 | 121856 vs short |
|---:|---:|---:|---:|---:|---:|
| 1 | 46.11 | 45.45 | 45.15 | 44.77 | -2.9% |
| 2 | 57.66 | 55.78 | 54.56 | 55.57 | -3.6% |
| 4 | 319.42 | 292.69 | 301.33 | 302.58 | -5.3% |
| 8 | 430.73 | 434.44 | 421.55 | 421.48 | -2.1% |
| 16 | 781.21 | 799.04 | 770.67 | 739.59 | -5.3% |
| 32 | 1236.85 | 1250.60 | 1229.04 | 1180.90 | -4.5% |

## TPOT p50 (ms)

| Concurrency | Short prompt | 4K | 32K | 121856 |
|---:|---:|---:|---:|---:|
| 1 | 21.38 | 21.97 | 21.98 | 22.12 |
| 2 | 33.31 | 35.10 | 34.58 | 34.19 |
| 4 | 12.05 | 13.02 | 12.88 | 12.80 |
| 8 | 17.77 | 17.60 | 18.38 | 18.61 |
| 16 | 19.53 | 19.57 | 20.34 | 20.94 |
| 32 | 24.77 | 25.07 | 25.27 | 26.31 |

## TTFT p50 (seconds)

| Concurrency | Short prompt | 4K | 32K | 121856 |
|---:|---:|---:|---:|---:|
| 1 | 0.389 | 0.300 | 0.373 | 0.469 |
| 2 | 0.451 | 0.460 | 0.557 | 0.610 |
| 4 | 0.458 | 0.652 | 0.704 | 0.966 |
| 8 | 0.606 | 0.677 | 0.828 | 1.296 |
| 16 | 0.664 | 0.747 | 1.136 | 1.857 |
| 32 | 0.869 | 0.964 | 1.198 | 3.289 |

## Effective accepted length (tokens/verifier step)

| Concurrency | Short prompt | 4K | 32K | 121856 |
|---:|---:|---:|---:|---:|
| 1 | 1.69 | 1.67 | 1.67 | 1.68 |
| 2 | 1.25 | 1.29 | 1.27 | 1.37 |
| 4 | 2.48 | 2.30 | 2.35 | 2.43 |
| 8 | 2.43 | 2.45 | 2.40 | 2.48 |
| 16 | 2.40 | 2.46 | 2.41 | 2.43 |
| 32 | 2.27 | 2.29 | 2.31 | 2.33 |

TPOT p50 is the percentile of per-request average TPOT, excluding TTFT; it is not a percentile over all individual token intervals. Aggregate TPS and request TPOT cover different observation intervals. TTFT samples are small, especially C1/C2.

## Historical original-checkpoint comparison

The original context sweep is [performance-context-cs05-20261010.md](../../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/performance-context-cs05-20261010.md). It also used one window per cell. These are historical measurements, not a same-session A/B run.

| Scenario | Concurrency | Original TPS | NVFP4 TPS | Change |
|---|---:|---:|---:|---:|
| short | 1 | 48.25 | 46.11 | -4.4% |
| short | 2 | 82.71 | 57.66 | -30.3% |
| short | 8 | 422.01 | 430.73 | +2.1% |
| short | 16 | 764.76 | 781.21 | +2.2% |
| short | 32 | 1240.03 | 1236.85 | -0.3% |
| 4K | 1 | 48.34 | 45.45 | -6.0% |
| 4K | 2 | 83.40 | 55.78 | -33.1% |
| 4K | 4 | 311.68 | 292.69 | -6.1% |
| 4K | 8 | 423.86 | 434.44 | +2.5% |
| 4K | 16 | 773.63 | 799.04 | +3.3% |
| 4K | 32 | 1257.81 | 1250.60 | -0.6% |
| 32K | 1 | 48.22 | 45.15 | -6.4% |
| 32K | 2 | 83.56 | 54.56 | -34.7% |
| 32K | 4 | 306.17 | 301.33 | -1.6% |
| 32K | 8 | 412.91 | 421.55 | +2.1% |
| 32K | 16 | 767.61 | 770.67 | +0.4% |
| 32K | 32 | 1234.44 | 1229.04 | -0.4% |
| 121856 | 1 | 48.06 | 44.77 | -6.8% |
| 121856 | 2 | 82.90 | 55.57 | -33.0% |
| 121856 | 4 | 323.59 | 302.58 | -6.5% |
| 121856 | 8 | 410.56 | 421.48 | +2.7% |
| 121856 | 16 | 737.79 | 739.59 | +0.2% |
| 121856 | 32 | 1184.04 | 1180.90 | -0.3% |

The C4 cell of the original short-context sweep was invalid, so this comparison does not use it. All original C4 context-specific values and all current C4 values remain available in the respective raw files.

At C2 the historical context sweep recorded about 83 tok/s, while this NVFP4 sweep records 55-58 tok/s. The original matched short-prompt tuned suite instead recorded a two-window median of 61.26 tok/s, compared with 56.68 for NVFP4 (see [the matched short-prompt report](performance-20261013.md)). This large difference between original suites limits causal interpretation. No NVFP4-specific adaptive-cost scan or kernel profiling was performed. The reused cost-scale 0.5 has not been established as optimal for NVFP4.

## Cold prefill and final health

| Nominal input | Actual input | TPS | TTFT (s) | Samples |
|---:|---:|---:|---:|---:|
| 8192 | 8194 | 9706 | 0.844 | 28 |
| 32768 | 32770 | 10339 | 3.169 | 9 |

This second prefill run records 9706/10339 tok/s; the first was 9611/9813. Client prefill rate is input tokens divided by TTFT and includes service overhead. The variation is retained rather than selecting the faster run.

The successful patched container remained healthy and had zero restarts and no OOM. The complete validation workflow finished at 2026-10-13 07:24:00 UTC. Final GPU allocation was 70,161-70,207 MiB per GPU; see `../evidence/oneshot-on/final-gpu.csv`. The earlier unpatched loading failure is preserved separately and is not included in these successful-run claims.

## Artifacts and reproduction

[bench-full-20261013T070503Z/](../benchmarks/bench-full-20261013T070503Z/) contains all four decode JSONs, `prefill.json`, tool logs, `manifest.json`, `samples.csv`, and `summary.md`. Final service evidence is in `../evidence/oneshot-on/server-final.log`, `../evidence/oneshot-on/final-container.json`, `../evidence/oneshot-on/final-gpu.csv`, and `../evidence/oneshot-on/validation-status.json`.

Remote directory: `/home/devv/ds41-flash-nvfp4-tp8/bench-full-20261013T070503Z`. Container output: `/cache/bench-full-20261013T070503Z`.

```bash
python3 /home/devv/benchmark/run.py /cache/bench-nvfp4-context-new \
  --container ds41-flash-nvfp4-tp8 --model DeepSeek-V4.1-Flash-NVFP4 \
  --suite full --rounds 1 --kv-budget 7442674 \
  --local-dir /home/devv/ds41-flash-nvfp4-tp8/bench-nvfp4-context-new
```

Use the actual KV budget from startup logs if settings change. More rounds would be needed to characterize small differences and latency variability. These functional/throughput checks do not evaluate long-context answer accuracy.
