# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 77.00 | 299.69 | 302.74 | 3.30 | 3.30 | 3.34 | — | — | ok |
| 0 | 0 | 2 | 3 | 77.00 | 575.34 | 287.83 | 3.47 | 3.48 | 3.53 | — | — | ok |
| 0 | 0 | 4 | 3 | 77.00 | 1007.05 | 255.09 | 3.93 | 3.97 | 4.11 | — | — | ok |
| 0 | 0 | 8 | 3 | 77.00 | 1595.88 | 201.85 | 4.96 | 5.02 | 5.08 | — | — | ok |
| 0 | 0 | 16 | 3 | 77.00 | 2470.35 | 157.22 | 6.36 | 6.36 | 6.55 | — | — | ok |
| 0 | 0 | 32 | 3 | 77.00 | 3473.97 | 110.82 | 9.03 | 9.03 | 9.26 | — | — | ok |
| 0 | 0 | 48 | 3 | 77.00 | 4250.94 | 90.55 | 11.05 | 11.06 | 11.25 | — | — | ok |
| 0 | 0 | 64 | 3 | 77.00 | 4880.87 | 77.88 | 12.84 | 12.82 | 13.15 | — | — | ok |
| 0 | 0 | 96 | 3 | 77.00 | 5416.62 | 57.75 | 17.32 | 17.34 | 17.66 | — | — | ok |
| 0 | 0 | 128 | 3 | 77.00 | 6171.47 | 49.37 | 20.26 | 20.28 | 20.75 | — | — | ok |
| 32k | 32768 | 1 | 3 | 32768.00 | 289.99 | 294.48 | 3.40 | 3.40 | 3.43 | -3.2% | +2.8% | ok |
| 32k | 32768 | 2 | 3 | 32768.00 | 550.57 | 280.48 | 3.57 | 3.58 | 3.63 | -4.3% | +2.7% | ok |
| 32k | 32768 | 4 | 3 | 32768.00 | 940.34 | 236.60 | 4.23 | 4.23 | 4.24 | -6.6% | +7.7% | ok |
| 32k | 32768 | 8 | 3 | 32768.00 | 1498.30 | 188.19 | 5.31 | 5.32 | 5.41 | -6.1% | +7.2% | ok |
| 32k | 32768 | 16 | 3 | 32768.00 | 2212.51 | 137.04 | 7.30 | 7.32 | 7.56 | -10.4% | +14.7% | ok |
| 32k | 32768 | 32 | 3 | 32768.00 | 2886.37 | 86.53 | 11.58 | 11.55 | 12.30 | -16.9% | +28.3% | ok |
| 32k | 32768 | 48 | 3 | 32768.00 | 3227.62 | 62.67 | 16.01 | 15.93 | 17.34 | -24.1% | +44.9% | ok |
| 32k | 32768 | 64 | 3 | 32768.00 | 3784.31 | 53.48 | 18.79 | 18.69 | 20.37 | -22.5% | +46.2% | ok |
| 32k | 32768 | 96 | 3 | 32768.00 | 3737.59 | 33.92 | 29.74 | 29.79 | 33.30 | -31.0% | +71.7% | ok |
| 32k | 32768 | 128 | 3 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-32k-1.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-2.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
