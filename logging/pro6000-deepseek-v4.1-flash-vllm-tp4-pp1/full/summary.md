# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 91.00 | 209.04 | 205.48 | 4.87 | 4.87 | 4.87 | — | — | ok |
| 0 | 0 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 4 | 5 | 91.00 | 445.38 | 111.62 | 8.97 | 8.92 | 9.19 | — | — | ok |
| 0 | 0 | 8 | 5 | 91.00 | 620.54 | 78.18 | 12.83 | 12.74 | 13.32 | — | — | ok |
| 0 | 0 | 16 | 5 | 91.00 | 929.16 | 58.97 | 16.98 | 17.04 | 17.75 | — | — | ok |
| 0 | 0 | 32 | 5 | 91.00 | 1298.04 | 41.70 | 24.00 | 24.01 | 25.00 | — | — | ok |
| 4k | 4096 | 1 | 5 | 4096.00 | 214.62 | 214.03 | 4.67 | 4.67 | 4.67 | +2.7% | -4.0% | ok |
| 4k | 4096 | 2 | 5 | 4096.00 | 348.62 | 171.36 | 5.84 | 5.84 | 5.87 | — | — | ok |
| 4k | 4096 | 4 | 5 | 4096.00 | 445.56 | 111.71 | 8.96 | 8.95 | 9.24 | +0.0% | -0.2% | ok |
| 4k | 4096 | 8 | 5 | 4096.00 | 631.22 | 79.11 | 12.67 | 12.70 | 13.28 | +1.7% | -1.2% | ok |
| 4k | 4096 | 16 | 5 | 4096.00 | 953.23 | 60.16 | 16.65 | 16.73 | 17.41 | +2.6% | -1.9% | ok |
| 4k | 4096 | 32 | 5 | 4096.00 | 1308.53 | 41.67 | 24.04 | 23.83 | 25.43 | +0.8% | +0.2% | ok |
| 32k | 32768 | 1 | 5 | 32768.00 | 202.63 | 201.12 | 4.97 | 4.97 | 4.97 | -3.1% | +2.2% | ok |
| 32k | 32768 | 2 | 5 | 32768.00 | 342.12 | 168.60 | 5.93 | 5.93 | 6.05 | — | — | ok |
| 32k | 32768 | 4 | 5 | 32768.00 | 443.45 | 111.22 | 8.99 | 9.02 | 9.36 | -0.4% | +0.2% | ok |
| 32k | 32768 | 8 | 5 | 32768.00 | 620.56 | 78.40 | 12.82 | 12.67 | 13.65 | +0.0% | -0.1% | ok |
| 32k | 32768 | 16 | 5 | 32768.00 | 936.52 | 59.27 | 16.91 | 16.88 | 17.87 | +0.8% | -0.4% | ok |
| 32k | 32768 | 32 | 5 | 32768.00 | 1295.24 | 41.20 | 24.33 | 24.33 | 25.62 | -0.2% | +1.4% | ok |
| 128k | 121856 | 1 | 5 | 121856.00 | 211.81 | 209.20 | 4.78 | 4.78 | 4.78 | +1.3% | -1.8% | ok |
| 128k | 121856 | 2 | 5 | 121856.00 | 329.96 | 164.89 | 6.07 | 6.03 | 6.17 | — | — | ok |
| 128k | 121856 | 4 | 5 | 121856.00 | 439.65 | 109.15 | 9.17 | 9.11 | 9.57 | -1.3% | +2.3% | ok |
| 128k | 121856 | 8 | 5 | 121856.00 | 613.48 | 77.46 | 12.92 | 12.89 | 13.58 | -1.1% | +0.7% | ok |
| 128k | 121856 | 16 | 5 | 121856.00 | 913.07 | 57.31 | 17.47 | 17.48 | 18.34 | -1.7% | +2.9% | ok |
| 128k | 121856 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |

128K 为总上下文上限场景，已为输出预留空间；输入目标为 121856 tokens，不是完整 131072-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-128k-1.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-2.json / ctx=0 / C2: num_errors=2; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-128k-2.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
