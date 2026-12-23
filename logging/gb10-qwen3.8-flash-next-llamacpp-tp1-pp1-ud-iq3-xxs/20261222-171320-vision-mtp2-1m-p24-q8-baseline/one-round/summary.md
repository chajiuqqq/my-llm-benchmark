# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 1 | 113.00 | 0.00 | 402.78 | 43.23 | 44.14 | 22.67 | 22.47 | 23.21 | — | — | ok |
| 0 | 0 | 2 | 1 | 112.50 | 0.00 | 238.43 | 55.40 | 28.04 | 35.71 | 35.60 | 37.01 | — | — | ok |
| 0 | 0 | 4 | 1 | 112.25 | 0.00 | 76.91 | 74.20 | 19.05 | 52.90 | 52.28 | 57.84 | — | — | ok |
| 0 | 0 | 8 | 1 | 112.12 | 0.00 | 77.53 | 90.80 | 11.36 | 88.08 | 87.75 | 90.71 | — | — | ok |
| 0 | 0 | 16 | 1 | 111.38 | 0.00 | 39.45 | 136.59 | 8.31 | 120.76 | 121.86 | 129.11 | — | — | ok |
| 0 | 0 | 24 | 1 | 111.75 | 0.00 | 23.60 | 174.86 | 6.77 | 148.07 | 148.69 | 156.58 | — | — | ok |
| 4k | 4096 | 1 | 1 | 4127.00 | 0.00 | 611.28 | 29.00 | 42.37 | 23.61 | 23.61 | 23.92 | -32.9% | +4.2% | ok |
| 4k | 4096 | 2 | 1 | 4129.00 | 0.00 | 510.42 | 29.33 | 18.12 | 90.68 | 52.14 | 174.61 | -47.1% | +153.9% | ok |
| 4k | 4096 | 4 | 1 | 4129.00 | 0.00 | 260.97 | 54.13 | 14.06 | 75.65 | 80.00 | 91.03 | -27.0% | +43.0% | ok |
| 4k | 4096 | 8 | 1 | 4131.00 | 0.00 | 121.20 | 89.53 | 7.46 | 140.94 | 151.89 | 173.77 | -1.4% | +60.0% | ok |
| 4k | 4096 | 16 | 1 | 4129.50 | 0.00 | 58.03 | 120.26 | 4.24 | 251.96 | 269.24 | 310.81 | -12.0% | +108.6% | ok |
| 4k | 4096 | 24 | 1 | 4129.00 | 0.00 | 39.66 | 88.89 | 2.47 | 415.98 | 427.26 | 462.16 | -49.2% | +180.9% | ok |
| 32k | 32768 | 1 | 1 | 32802.00 | 0.00 | 561.64 | 12.60 | 40.86 | 24.47 | 24.47 | 24.47 | -70.9% | +8.0% | ok |
| 32k | 32768 | 2 | 1 | 32799.00 | 0.00 | 407.61 | 19.40 | 9.07 | 119.26 | 119.26 | 145.53 | -65.0% | +234.0% | ok |
| 32k | 32768 | 4 | 1 | 32799.00 | 0.00 | 211.26 | 14.17 | 3.53 | 316.62 | 337.31 | 400.79 | -80.9% | +498.6% | ok |
| 32k | 32768 | 8 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 24 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 1 | 1 | 131104.00 | 0.00 | 424.99 | 12.93 | 38.93 | 25.69 | 25.69 | 25.69 | -70.1% | +13.3% | ok |
| 128k | 131072 | 2 | 1 | 131103.00 | 0.00 | 306.75 | 1.43 | 1.55 | 648.77 | 648.77 | 681.14 | -97.4% | +1716.8% | ok |
| 128k | 131072 | 4 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- baseline-32k.json / ctx=32768 / C8: capacity_limited=True; warmup_timed_out=True
- baseline-32k.json / ctx=32768 / C16: num_errors=4; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- baseline-32k.json / ctx=32768 / C24: num_errors=17; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- baseline-128k.json / ctx=131072 / C4: capacity_limited=True; warmup_timed_out=True
