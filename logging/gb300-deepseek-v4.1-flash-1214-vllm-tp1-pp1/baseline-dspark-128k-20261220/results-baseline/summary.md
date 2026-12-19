# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 116.00 | 0.00 | 471.64 | 81.17 | 84.45 | 11.85 | 11.85 | 12.25 | — | — | ok |
| 0 | 0 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 4 | 3 | 115.75 | 0.00 | 329.98 | 130.59 | 34.12 | 29.46 | 29.53 | 31.57 | — | — | ok |
| 0 | 0 | 8 | 3 | 116.00 | 0.00 | 157.32 | 167.29 | 22.29 | 45.04 | 45.05 | 48.34 | — | — | ok |
| 0 | 0 | 16 | 3 | 114.75 | 0.00 | 117.70 | 227.15 | 14.44 | 69.97 | 67.63 | 82.49 | — | — | ok |
| 0 | 0 | 24 | 3 | 115.29 | 0.00 | 130.79 | 287.94 | 12.48 | 80.25 | 80.25 | 83.76 | — | — | ok |
| 4k | 4096 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 3 | 4121.67 | 0.00 | 934.59 | 229.15 | 13.98 | 71.75 | 72.61 | 77.19 | +0.9% | +2.5% | ok |
| 4k | 4096 | 24 | 3 | 4120.04 | 0.00 | 631.51 | 281.47 | 11.08 | 90.68 | 91.63 | 98.11 | -2.2% | +13.0% | ok |
| 32k | 32768 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | 32791.67 | 0.00 | 1152.14 | 181.82 | 8.31 | 124.07 | 127.36 | 151.80 | -20.0% | +77.3% | ok |
| 32k | 32768 | 24 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 129536 | 1 | 3 | 129561.00 | 0.00 | 10268.69 | 32.54 | 88.67 | 11.28 | 11.28 | 11.29 | -59.9% | -4.8% | ok |
| 128k | 129536 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 129536 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 129536 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 129536 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 129536 | 24 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |

128K 为总上下文上限场景，已为输出预留空间；输入目标为 129536 tokens，不是完整 131072-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- baseline-4k-1.json / ctx=4096 / C1: effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C4: underfilled=True
- baseline-32k-1.json / ctx=32768 / C8: underfilled=True
- baseline-32k-1.json / ctx=32768 / C24: capacity_limited=True
- baseline-128k-1.json / ctx=129536 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-1.json / ctx=129536 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-1.json / ctx=129536 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-1.json / ctx=129536 / C24: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-4k-2.json / ctx=4096 / C1: effective concurrency <95% of target
- baseline-4k-2.json / ctx=4096 / C2: underfilled=True
- baseline-4k-2.json / ctx=4096 / C4: underfilled=True
- baseline-4k-2.json / ctx=4096 / C8: underfilled=True
- baseline-32k-2.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C4: underfilled=True
- baseline-32k-2.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- baseline-128k-2.json / ctx=129536 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-2.json / ctx=129536 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-2.json / ctx=129536 / C24: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-3.json / ctx=0 / C2: underfilled=True
- baseline-4k-3.json / ctx=4096 / C2: underfilled=True
- baseline-4k-3.json / ctx=4096 / C4: underfilled=True
- baseline-32k-3.json / ctx=32768 / C2: underfilled=True
- baseline-32k-3.json / ctx=32768 / C4: underfilled=True
- baseline-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C24: capacity_limited=True
- baseline-128k-3.json / ctx=129536 / C2: underfilled=True
- baseline-128k-3.json / ctx=129536 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-3.json / ctx=129536 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-3.json / ctx=129536 / C24: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
