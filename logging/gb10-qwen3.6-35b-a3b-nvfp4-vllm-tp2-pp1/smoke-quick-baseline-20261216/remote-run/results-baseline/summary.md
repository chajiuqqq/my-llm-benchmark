# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 111.00 | 0.00 | 1727.60 | 27.52 | 27.59 | 36.25 | 36.25 | 36.32 | — | — | ok |
| 0 | 0 | 2 | 3 | 109.00 | 0.00 | 1182.76 | 54.30 | 27.21 | 36.75 | 36.76 | 36.76 | — | — | ok |
| 0 | 0 | 4 | 3 | 110.00 | 0.00 | 639.22 | 107.03 | 26.87 | 37.21 | 37.20 | 37.30 | — | — | ok |
| 0 | 0 | 8 | 3 | 109.12 | 0.00 | 569.32 | 209.87 | 26.37 | 37.92 | 37.94 | 37.98 | — | — | ok |
| 0 | 0 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 32 | 3 | 110.09 | 0.00 | 240.50 | 729.31 | 23.15 | 43.19 | 43.17 | 43.18 | — | — | ok |
| 4k | 4096 | 1 | 3 | 4128.00 | 0.00 | 10291.28 | 27.32 | 27.65 | 36.17 | 36.17 | 36.18 | -0.7% | -0.2% | ok |
| 4k | 4096 | 2 | 3 | 4129.50 | 0.00 | 7252.84 | 53.48 | 27.16 | 36.82 | 36.78 | 37.22 | -1.5% | +0.2% | ok |
| 4k | 4096 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 3 | 32801.06 | 0.00 | 549.82 | 384.38 | 5.78 | 202.65 | 205.02 | 296.92 | -47.3% | +369.2% | ok |
| 128k | 131072 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 16 | 3 | 131105.00 | 0.00 | 697.85 | 135.49 | 2.37 | 618.21 | 639.70 | 977.74 | — | — | ok |
| 128k | 131072 | 32 | 3 | 131105.34 | 0.00 | 358.92 | 145.83 | 0.82 | 1800.54 | 1966.74 | 2644.01 | -80.0% | +4068.6% | ok |

无效／缺失样本：

- baseline-4k-1.json / ctx=4096 / C4: underfilled=True
- baseline-4k-1.json / ctx=4096 / C16: underfilled=True
- baseline-4k-1.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C2: capacity_limited=True; underfilled=True
- baseline-32k-1.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- baseline-128k-1.json / ctx=131072 / C1: effective concurrency <95% of target
- baseline-128k-1.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-1.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-4k-2.json / ctx=4096 / C4: underfilled=True
- baseline-4k-2.json / ctx=4096 / C8: underfilled=True
- baseline-4k-2.json / ctx=4096 / C16: underfilled=True
- baseline-4k-2.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C2: underfilled=True
- baseline-32k-2.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C1: effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-3.json / ctx=0 / C16: underfilled=True
- baseline-4k-3.json / ctx=4096 / C4: underfilled=True
- baseline-4k-3.json / ctx=4096 / C16: underfilled=True
- baseline-4k-3.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C2: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C1: effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
