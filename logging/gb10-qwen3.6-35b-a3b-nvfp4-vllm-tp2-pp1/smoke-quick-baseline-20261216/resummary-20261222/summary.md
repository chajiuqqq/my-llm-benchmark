# Decode 上下文基准

Decode 与 TTFT 分别取各轮中位数，各自要求全部轮次有效。C1 不应用 95% 并发门槛。原始值见 samples.csv。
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
| 32k | 32768 | 1 | 3 | 32803.00 | 0.00 | 9345.09 | 24.36 | 27.58 | 36.26 | 36.26 | 36.26 | -11.5% | +0.0% | ok |
| 32k | 32768 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 3 | 32801.06 | 0.00 | 549.82 | 384.38 | 5.78 | 202.65 | 205.02 | 296.92 | -47.3% | +369.2% | ok |
| 128k | 131072 | 1 | 3 | 131105.00 | 0.00 | 6153.42 | 26.66 | 26.91 | 37.16 | 37.16 | 37.16 | -3.1% | +2.5% | ok |
| 128k | 131072 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 16 | 3 | 131105.00 | 0.00 | 697.85 | 135.49 | 2.37 | 618.21 | 639.70 | 977.74 | — | — | ok |
| 128k | 131072 | 32 | 3 | 131105.34 | 0.00 | 358.92 | 145.83 | 0.82 | 1800.54 | 1966.74 | 2644.01 | -80.0% | +4068.6% | ok |

## 首字延迟

TTFT 统计已生成 token 的请求，包含排队时间。Decode 未通过时，仅供观察，不能代表目标并发下的稳态表现。

| 场景 | 目标输入 | 并发 | 有效轮次 | TTFT p50 ms | TTFT 状态 | Decode 状态 |
|---|---:|---:|---:|---:|---|---|
| 0 | 0 | 1 | 3/3 | 63.99 | ok | ok |
| 0 | 0 | 2 | 3/3 | 91.31 | ok | ok |
| 0 | 0 | 4 | 3/3 | 171.31 | ok | ok |
| 0 | 0 | 8 | 3/3 | 192.33 | ok | ok |
| 0 | 0 | 16 | 3/3 | 263.05 | ok | INVALID |
| 0 | 0 | 32 | 3/3 | 456.55 | ok | ok |
| 4k | 4096 | 1 | 3/3 | 401.46 | ok | ok |
| 4k | 4096 | 2 | 3/3 | 612.65 | ok | ok |
| 4k | 4096 | 4 | 3/3 | 1454.62 | ok | INVALID |
| 4k | 4096 | 8 | 3/3 | 2921.01 | ok | INVALID |
| 4k | 4096 | 16 | 3/3 | 4343.93 | ok | INVALID |
| 4k | 4096 | 32 | 3/3 | 6142.17 | ok | INVALID |
| 32k | 32768 | 1 | 3/3 | 3510.08 | ok | ok |
| 32k | 32768 | 2 | 3/3 | 5215.87 | ok | INVALID |
| 32k | 32768 | 4 | 3/3 | 10253.42 | ok | INVALID |
| 32k | 32768 | 8 | 3/3 | 13639.36 | ok | INVALID |
| 32k | 32768 | 16 | 3/3 | 30502.59 | ok | INVALID |
| 32k | 32768 | 32 | 3/3 | 59708.00 | ok | ok |
| 128k | 131072 | 1 | 3/3 | 21305.87 | ok | ok |
| 128k | 131072 | 2 | 3/3 | 33405.33 | ok | INVALID |
| 128k | 131072 | 4 | 3/3 | 56183.53 | ok | INVALID |
| 128k | 131072 | 8 | 3/3 | 100400.59 | ok | INVALID |
| 128k | 131072 | 16 | 3/3 | 188495.11 | ok | ok |
| 128k | 131072 | 32 | 3/3 | 365654.04 | ok | ok |

无效／缺失样本：

- baseline-4k-1.json / ctx=4096 / C4: underfilled=True
- baseline-4k-1.json / ctx=4096 / C16: underfilled=True
- baseline-4k-1.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C2: capacity_limited=True; underfilled=True
- baseline-32k-1.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- baseline-128k-1.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-1.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-4k-2.json / ctx=4096 / C4: underfilled=True
- baseline-4k-2.json / ctx=4096 / C8: underfilled=True
- baseline-4k-2.json / ctx=4096 / C16: underfilled=True
- baseline-4k-2.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C2: underfilled=True
- baseline-32k-2.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-3.json / ctx=0 / C16: underfilled=True
- baseline-4k-3.json / ctx=4096 / C4: underfilled=True
- baseline-4k-3.json / ctx=4096 / C16: underfilled=True
- baseline-4k-3.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C2: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
