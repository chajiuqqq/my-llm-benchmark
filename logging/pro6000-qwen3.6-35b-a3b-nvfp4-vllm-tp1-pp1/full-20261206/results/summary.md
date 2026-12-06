# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 77.00 | 292.15 | 293.99 | 3.40 | 3.40 | 3.41 | — | — | ok |
| 0 | 0 | 2 | 5 | 77.00 | 570.37 | 286.45 | 3.49 | 3.49 | 3.57 | — | — | ok |
| 0 | 0 | 4 | 5 | 77.00 | 990.71 | 250.97 | 4.01 | 4.04 | 4.19 | — | — | ok |
| 0 | 0 | 8 | 5 | 77.00 | 1595.08 | 201.54 | 4.96 | 4.97 | 5.10 | — | — | ok |
| 0 | 0 | 16 | 5 | 77.00 | 2446.56 | 155.46 | 6.44 | 6.43 | 6.57 | — | — | ok |
| 0 | 0 | 32 | 5 | 77.00 | 3392.43 | 108.26 | 9.24 | 9.23 | 9.44 | — | — | ok |
| 4k | 4096 | 1 | 5 | 4096.00 | 298.00 | 298.41 | 3.35 | 3.35 | 3.36 | +2.0% | -1.5% | ok |
| 4k | 4096 | 2 | 5 | 4096.00 | 568.55 | 287.91 | 3.48 | 3.48 | 3.52 | -0.3% | -0.5% | ok |
| 4k | 4096 | 4 | 5 | 4096.00 | 970.19 | 241.91 | 4.16 | 4.07 | 4.67 | -2.1% | +3.9% | ok |
| 4k | 4096 | 8 | 5 | 4096.00 | 1575.82 | 197.48 | 5.07 | 5.05 | 5.15 | -1.2% | +2.0% | ok |
| 4k | 4096 | 16 | 5 | 4096.00 | 2398.90 | 149.24 | 6.70 | 6.72 | 6.89 | -1.9% | +4.2% | ok |
| 4k | 4096 | 32 | 5 | 4096.00 | 3315.21 | 100.86 | 9.93 | 9.87 | 10.29 | -2.3% | +7.4% | ok |
| 32k | 32768 | 1 | 5 | 32768.00 | 291.05 | 295.58 | 3.38 | 3.38 | 3.39 | -0.4% | -0.5% | ok |
| 32k | 32768 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 5 | 32768.00 | 966.50 | 247.78 | 4.08 | 4.11 | 4.23 | -2.4% | +1.8% | ok |
| 32k | 32768 | 8 | 5 | 32768.00 | 1502.46 | 188.46 | 5.31 | 5.31 | 5.39 | -5.8% | +6.9% | ok |
| 32k | 32768 | 16 | 5 | 32768.00 | 2204.14 | 136.10 | 7.35 | 7.40 | 7.57 | -9.9% | +14.2% | ok |
| 32k | 32768 | 32 | 5 | 32768.00 | 2841.27 | 85.05 | 11.78 | 11.77 | 12.47 | -16.2% | +27.5% | ok |
| 128k | 131072 | 1 | 5 | 131072.00 | 256.04 | 266.63 | 3.75 | 3.75 | 3.79 | -12.4% | +10.3% | ok |
| 128k | 131072 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 5 | 131072.00 | 853.78 | 211.21 | 4.74 | 4.74 | 4.84 | -13.8% | +18.2% | ok |
| 128k | 131072 | 8 | 5 | 131072.00 | 1242.93 | 151.32 | 6.61 | 6.50 | 6.92 | -22.1% | +33.2% | ok |
| 128k | 131072 | 16 | 5 | 131072.00 | 1676.82 | 97.42 | 10.31 | 10.29 | 11.22 | -31.5% | +60.2% | ok |
| 128k | 131072 | 32 | 5 | 131072.00 | 1861.37 | 49.89 | 20.29 | 20.29 | 23.42 | -45.1% | +119.6% | ok |
| 256k | 252928 | 1 | 5 | 252928.00 | 234.38 | 235.83 | 4.24 | 4.24 | 4.24 | -19.8% | +24.7% | ok |
| 256k | 252928 | 2 | 5 | 252928.00 | 451.75 | 223.92 | 4.47 | 4.47 | 4.54 | -20.8% | +27.9% | ok |
| 256k | 252928 | 4 | 5 | 252928.00 | 730.68 | 178.17 | 5.62 | 5.58 | 5.78 | -26.2% | +40.3% | ok |
| 256k | 252928 | 8 | 5 | 252928.00 | 1019.48 | 120.06 | 8.37 | 8.24 | 9.05 | -36.1% | +68.6% | ok |
| 256k | 252928 | 16 | 5 | 252928.00 | 1276.45 | 69.18 | 14.63 | 14.50 | 16.93 | -47.8% | +127.4% | ok |
| 256k | 252928 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 252928 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-256k-1.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C2: underfilled=True
- decode-128k-3.json / ctx=131072 / C2: underfilled=True
- decode-256k-3.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=131072 / C2: underfilled=True
- decode-256k-4.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
