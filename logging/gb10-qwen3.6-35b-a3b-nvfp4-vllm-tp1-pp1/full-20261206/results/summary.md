# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 77.00 | 105.49 | 106.94 | 9.35 | 9.35 | 9.35 | — | — | ok |
| 0 | 0 | 2 | 5 | 77.00 | 164.44 | 84.29 | 11.87 | 11.87 | 12.03 | — | — | ok |
| 0 | 0 | 4 | 5 | 77.00 | 243.77 | 62.38 | 16.04 | 16.18 | 16.32 | — | — | ok |
| 0 | 0 | 8 | 5 | 77.00 | 351.23 | 45.23 | 22.12 | 22.23 | 22.65 | — | — | ok |
| 0 | 0 | 16 | 5 | 77.00 | 490.51 | 32.06 | 31.23 | 31.42 | 32.41 | — | — | ok |
| 0 | 0 | 32 | 5 | 77.00 | 658.90 | 21.93 | 45.70 | 45.48 | 48.34 | — | — | ok |
| 4k | 4096 | 1 | 5 | 4096.00 | 99.47 | 100.70 | 9.93 | 9.93 | 9.93 | -5.7% | +6.2% | ok |
| 4k | 4096 | 2 | 5 | 4096.00 | 162.58 | 82.05 | 12.19 | 12.19 | 12.39 | -1.1% | +2.8% | ok |
| 4k | 4096 | 4 | 5 | 4096.00 | 229.71 | 58.06 | 17.23 | 17.31 | 17.66 | -5.8% | +7.4% | ok |
| 4k | 4096 | 8 | 5 | 4096.00 | 319.07 | 40.01 | 25.02 | 25.13 | 26.10 | -9.2% | +13.1% | ok |
| 4k | 4096 | 16 | 5 | 4096.00 | 400.06 | 24.28 | 41.36 | 41.09 | 45.10 | -18.4% | +32.4% | ok |
| 4k | 4096 | 32 | 5 | 4096.00 | 442.73 | 12.60 | 80.15 | 81.33 | 90.01 | -32.8% | +75.4% | ok |
| 32k | 32768 | 1 | 5 | 32768.00 | 65.70 | 66.01 | 15.15 | 15.15 | 15.15 | -37.7% | +62.0% | ok |
| 32k | 32768 | 2 | 5 | 32768.00 | 109.30 | 52.42 | 19.18 | 19.18 | 20.29 | -33.5% | +61.6% | ok |
| 32k | 32768 | 4 | 5 | 32768.00 | 138.67 | 30.42 | 33.36 | 33.01 | 37.93 | -43.1% | +108.0% | ok |
| 32k | 32768 | 8 | 5 | 32768.00 | 178.06 | 16.70 | 62.46 | 62.86 | 77.61 | -49.3% | +182.4% | ok |
| 32k | 32768 | 16 | 5 | 32768.00 | 153.56 | 6.21 | 172.83 | 175.47 | 217.04 | -68.7% | +453.4% | ok |
| 32k | 32768 | 32 | 5 | 32768.00 | 108.36 | 2.36 | 440.99 | 466.81 | 517.50 | -83.6% | +864.9% | ok |
| 128k | 131072 | 1 | 5 | 131072.00 | 31.62 | 32.18 | 31.07 | 31.07 | 31.07 | -70.0% | +232.3% | ok |
| 128k | 131072 | 2 | 5 | 131072.00 | 53.80 | 20.77 | 54.26 | 54.26 | 68.66 | -67.3% | +357.3% | ok |
| 128k | 131072 | 4 | 5 | 131072.00 | 58.14 | 8.39 | 150.23 | 151.98 | 215.98 | -76.1% | +836.7% | ok |
| 128k | 131072 | 8 | 5 | 131072.00 | 67.18 | 3.50 | 362.16 | 394.70 | 490.23 | -80.9% | +1537.2% | ok |
| 128k | 131072 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 1 | 5 | 252928.00 | 18.10 | 18.52 | 53.99 | 53.99 | 53.99 | -82.8% | +477.4% | ok |
| 256k | 252928 | 2 | 5 | 252928.00 | 31.34 | 10.39 | 142.36 | 142.36 | 210.00 | -80.9% | +1099.8% | ok |
| 256k | 252928 | 4 | 5 | 252928.00 | 34.52 | 3.76 | 428.73 | 474.46 | 631.14 | -85.8% | +2573.1% | ok |
| 256k | 252928 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 252928 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-128k-1.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
