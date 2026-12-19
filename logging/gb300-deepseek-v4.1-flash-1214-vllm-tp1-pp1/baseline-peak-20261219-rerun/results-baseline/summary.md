# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 115.80 | 0.00 | 487.94 | 77.61 | 80.70 | 12.39 | 12.41 | 12.41 | — | — | ok |
| 0 | 0 | 2 | 3 | 115.67 | 0.00 | 359.09 | 101.35 | 52.57 | 19.02 | 19.03 | 19.36 | — | — | ok |
| 0 | 0 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 3 | 115.50 | 0.00 | 116.97 | 220.62 | 14.43 | 69.31 | 69.25 | 69.25 | — | — | ok |
| 0 | 0 | 24 | 3 | 115.29 | 0.00 | 123.57 | 262.12 | 11.57 | 86.46 | 86.47 | 86.47 | — | — | ok |
| 4k | 4096 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 3 | 4120.56 | 0.00 | 858.80 | 219.98 | 13.16 | 76.16 | 76.06 | 81.19 | -0.3% | +9.9% | ok |
| 4k | 4096 | 24 | 3 | 4120.17 | 0.00 | 631.96 | 260.56 | 10.04 | 100.15 | 99.72 | 109.27 | -0.6% | +15.8% | ok |
| 32k | 32768 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | 32792.00 | 0.00 | 1090.92 | 217.87 | 9.12 | 116.18 | 117.00 | 150.58 | -1.2% | +67.6% | ok |
| 32k | 32768 | 24 | 3 | 32792.58 | 0.00 | 756.82 | 252.67 | 6.22 | 173.86 | 176.95 | 231.82 | -3.6% | +101.1% | ok |
| 128k | 131072 | 1 | 3 | 131097.00 | 0.00 | 10162.58 | 33.09 | 78.73 | 12.70 | 12.70 | 12.70 | -57.4% | +2.5% | ok |
| 128k | 131072 | 2 | 3 | 131095.50 | 0.00 | 7302.59 | 23.97 | 19.58 | 235.45 | 35.86 | 516.27 | -76.4% | +1137.6% | ok |
| 128k | 131072 | 4 | 3 | 131097.00 | 0.00 | 4404.18 | 47.98 | 9.97 | 195.20 | 88.22 | 421.23 | — | — | ok |
| 128k | 131072 | 8 | 3 | 131095.00 | 0.00 | 2092.30 | 95.18 | 7.38 | 151.50 | 157.33 | 203.71 | — | — | ok |
| 128k | 131072 | 16 | 3 | 131096.00 | 0.00 | 1134.38 | 130.07 | 3.92 | 296.04 | 313.63 | 407.53 | -41.0% | +327.1% | ok |
| 128k | 131072 | 24 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- baseline-1.json / ctx=0 / C4: underfilled=True
- baseline-1.json / ctx=0 / C8: underfilled=True
- baseline-4k-1.json / ctx=4096 / C2: underfilled=True
- baseline-4k-1.json / ctx=4096 / C4: underfilled=True
- baseline-4k-1.json / ctx=4096 / C8: underfilled=True
- baseline-32k-1.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C2: underfilled=True
- baseline-32k-1.json / ctx=32768 / C4: underfilled=True
- baseline-128k-1.json / ctx=131072 / C24: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-2.json / ctx=0 / C4: underfilled=True
- baseline-4k-2.json / ctx=4096 / C1: effective concurrency <95% of target
- baseline-4k-2.json / ctx=4096 / C2: underfilled=True
- baseline-4k-2.json / ctx=4096 / C4: underfilled=True
- baseline-4k-2.json / ctx=4096 / C8: underfilled=True
- baseline-32k-2.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C2: capacity_limited=True; underfilled=True
- baseline-32k-2.json / ctx=32768 / C4: underfilled=True
- baseline-32k-2.json / ctx=32768 / C8: underfilled=True
- baseline-128k-2.json / ctx=131072 / C24: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-3.json / ctx=0 / C4: underfilled=True
- baseline-3.json / ctx=0 / C8: underfilled=True
- baseline-4k-3.json / ctx=4096 / C1: effective concurrency <95% of target
- baseline-4k-3.json / ctx=4096 / C4: capacity_limited=True; underfilled=True
- baseline-4k-3.json / ctx=4096 / C8: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C2: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C4: underfilled=True
- baseline-32k-3.json / ctx=32768 / C8: underfilled=True
- baseline-128k-3.json / ctx=131072 / C24: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
