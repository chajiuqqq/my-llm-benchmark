# DeepSeek V4.1 Flash NVFP4 / TP8 RTX PRO 5000: decode and prefill

Measured 2026-10-13 (America/New_York; server logs use UTC), on
`100.91.163.25:8000`, eight RTX PRO 5000 72GB Blackwell GPUs.

NVFP4 has similar throughput to the historical original-checkpoint deployment.
At C1/C2 it is about 5%/7.5% slower; C4 is about 4.7% higher and C8-C32 is
within about 2%. These are short benchmark windows, not statistical evidence
that the small differences generalize. The clearer benefit of this runtime
path is its larger measured logical KV capacity: 7,442,674 versus 5,263,024
tokens, about 41% more.

## Runtime and methodology

The image is pinned to
`sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`,
vLLM `0.1.dev21823+g19f2c20ed`, with driver 595.99.02. The
[required compatibility overlay](../README.md#required-compatibility-overlay)
corrects the image's native V4.1 MoE dispatch. The unmodified image failed
loading NVFP4 activation scales; the successful run uses the overlay.

The checkpoint is `nvidia/DeepSeek-V4.1-Flash-NVFP4`, revision
`3431dde3247c13b5957f682b1e3c6fcae2566079`. All 84 downloaded files matched
recorded sizes and all 48 indexed shards were present. No checkpoint tensors
were rewritten.

TP8/DCP1; RAM Engram; DSpark K7; adaptive verification with cost-scale 0.5;
`B12X_AUTOTUNE=1`; native B12X attention, linears and PCIe collectives;
131072 total context; 32 request slots; 4096 prefill budget; GPU memory
utilization 0.95; GPU prefix caching. Target experts use NVFP4, while the
three embedded DSpark layers keep their source MXFP4 precision.

`llm_decode_bench.py` v0.7.9, loopback client, 15-second initial warmup and
30-second fully occupied steady windows, temperature 1, default top-p 0.95,
respect EOS, max output 8192, exact token calibration. Short-prompt context
is zero extra padding, with about 91 actual input tokens. Aggregate TPS is
measured over the steady window; TPOT excludes TTFT.

The `tuned` suite provides two windows per concurrency: the full gradient,
the C1/C4/C8 repeat, and the C2/C16/C32 repeat. This report compares their
medians to the two-window medians in the historical
[original cost-scale 0.5 run](../../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/performance-adaptive-cost-scale-20261010.md).
It is a historical comparison; the original model was not rerun in this session.
The additional short-prompt window and context sweep are reported separately.

## Short-prompt decode

TPS is aggregate output tokens/second. TTFT is the median of each window's
request TTFT p50; its small sample count does not establish production
latency percentiles.

| Concurrency | Original TPS | NVFP4 TPS | Change | NVFP4 TTFT p50 (s) |
|---:|---:|---:|---:|---:|
| 1 | 47.92 | 45.48 | -5.1% | 0.347 |
| 2 | 61.26 | 56.68 | -7.5% | 0.518 |
| 4 | 311.18 | 325.72 | +4.7% | 0.593 |
| 8 | 414.14 | 422.88 | +2.1% | 0.651 |
| 16 | 765.60 | 773.65 | +1.1% | 0.665 |
| 32 | 1253.34 | 1250.15 | -0.3% | 0.759 |

All 12 formal windows passed the shared summary's validity checks: no request
errors, loops, capacity limits, underfilled concurrency, or warmup timeouts.
The short-prompt suite returned zero and retained the achieved concurrency,
queue, verifier-step, and acceptance statistics in its JSON and CSV.

## Cold prefill

Client prefill rate is actual input tokens divided by TTFT, including service
overhead before the first output token. It is not pure GPU kernel throughput.

| Nominal input | Actual input | Original tok/s | NVFP4 tok/s | Change | NVFP4 TTFT (s) | Samples |
|---:|---:|---:|---:|---:|---:|---:|
| 8K | 8194 | 9719 | 9611 | -1.1% | 0.853 | 29 |
| 32K | 32770 | 9992 | 9813 | -1.8% | 3.339 | 9 |

The small prefill changes are close to the previous run-to-run variation.
The full context suite includes a second prefill measurement; its raw data
is retained independently rather than substituted into this matched suite.

## Memory and startup

| Startup accounting | Original cost-scale 0.5 | NVFP4 |
|---|---:|---:|
| Model-loading allocation per GPU | 50.14 GiB | 44.87 GiB |
| Available KV memory per GPU | 12.81 GiB | 18.12 GiB |
| Logical shared KV tokens | 5,263,024 | 7,442,674 |

These are allocations reported by the two serving paths, not checkpoint
file sizes. At readiness NVFP4 used 70,131-70,195 MiB per GPU including
allocated KV and graphs. The power limit remained 300 W. No clock override
was introduced for this deployment.

The successful patched container started at 06:18:12 UTC; health was observed
at 06:54:34 UTC, about 36 minutes later. The new volume required first-time
B12X tuning. A cached restart has not been timed.

## Functional validation and artifacts

All eight smoke groups passed: health/discovery, nonstream arithmetic,
streaming without thinking, streaming with reasoning and the answer 391,
parsed tool calling, a red-image check, four concurrent arithmetic requests,
and final health. Tailscale client health/discovery also returned HTTP 200.
This does not measure quantization accuracy on a benchmark dataset.

Raw short-prompt data:
[bench-tuned-20261013T065442Z/](../benchmarks/bench-tuned-20261013T065442Z/):
`decode.json`, `decode-repeat.json`, `decode-repeat-high.json`, `prefill.json`,
complete tool logs, `manifest.json`, `samples.csv`, and `summary.md`.

Startup and smoke evidence: `../evidence/oneshot-on/server-startup.log`, `../evidence/oneshot-on/ready-gpu.csv`,
`../evidence/oneshot-on/ready-container.json`, `../evidence/oneshot-on/smoke.json`, `../evidence/oneshot-on/smoke.log`, `../evidence/oneshot-on/client-discovery.json`,
`../evidence/checkpoint/checkpoint-validation.json`, and `../evidence/compatibility/check-overlay.log`.

Remote artifacts are under `/home/devv/ds41-flash-nvfp4-tp8/`. The benchmark
also retains its container-side output at `/cache/bench-tuned-20261013T065442Z`.

Reproduce using a new result directory:

```bash
python3 /home/devv/benchmark/run.py /cache/bench-nvfp4-new \
  --container ds41-flash-nvfp4-tp8 --model DeepSeek-V4.1-Flash-NVFP4 \
  --suite tuned --rounds 1 --kv-budget 7442674 \
  --local-dir /home/devv/ds41-flash-nvfp4-tp8/bench-nvfp4-new
```

Use the actual KV budget from the current startup logs after changing settings.

## Additional context run

The [full context report](performance-context-20261013.md) retains the third
short-prompt window and all 4K/32K/121856-input windows. All 24 additional
decode cells passed, bringing the total to 36 valid formal windows.
At 121856 input tokens C32 delivered 1180.90 tok/s with TTFT p50 3.289 seconds.

C2 stays at 55-58 tok/s across this matrix. That is below the historical
original context sweep's roughly 83 tok/s, a larger gap than the matched
tuned-suite comparison above. The original suites themselves differed
substantially at C2, so these historical comparisons do not establish the
cause. No NVFP4-specific adaptive-cost sweep was performed.

The second cold prefill run measured 9706/10339 tok/s for 8K/32K. Together
with the first run, NVFP4's two-window medians are 9658.5/10076 tok/s.
The workflow finished at 07:24:00 UTC with the successful patched container
healthy, zero restarts, and no OOM. NVFP4 remains serving on port 8000.
