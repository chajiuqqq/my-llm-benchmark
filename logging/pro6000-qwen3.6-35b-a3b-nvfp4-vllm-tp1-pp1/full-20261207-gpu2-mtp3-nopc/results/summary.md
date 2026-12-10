# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 77.00 | 327.97 | 326.94 | 3.06 | 3.06 | 3.08 | — | — | ok |
| 0 | 0 | 2 | 5 | 77.00 | 614.70 | 305.24 | 3.29 | 3.24 | 3.40 | — | — | ok |
| 0 | 0 | 4 | 5 | 77.00 | 1030.26 | 261.11 | 3.83 | 3.83 | 3.95 | — | — | ok |
| 0 | 0 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 5 | 77.00 | 2420.39 | 153.87 | 6.50 | 6.51 | 6.69 | — | — | ok |
| 0 | 0 | 32 | 5 | 77.00 | 3459.94 | 111.21 | 9.00 | 9.02 | 9.36 | — | — | ok |
| 4k | 4096 | 1 | 5 | 4096.00 | 328.03 | 330.03 | 3.03 | 3.03 | 3.05 | +0.0% | -0.9% | ok |
| 4k | 4096 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 5 | 4096.00 | 1015.35 | 258.81 | 3.87 | 3.86 | 4.11 | -1.4% | +1.0% | ok |
| 4k | 4096 | 8 | 5 | 4096.00 | 1585.02 | 199.76 | 5.01 | 5.01 | 5.15 | — | — | ok |
| 4k | 4096 | 16 | 5 | 4096.00 | 2354.85 | 147.25 | 6.80 | 6.78 | 7.01 | -2.7% | +4.5% | ok |
| 4k | 4096 | 32 | 5 | 4096.00 | 3387.02 | 103.78 | 9.65 | 9.69 | 10.08 | -2.1% | +7.2% | ok |
| 32k | 32768 | 1 | 5 | 32768.00 | 305.11 | 322.94 | 3.10 | 3.10 | 3.14 | -7.0% | +1.3% | ok |
| 32k | 32768 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 5 | 32768.00 | 949.27 | 228.23 | 4.39 | 4.36 | 4.56 | -7.9% | +14.5% | ok |
| 32k | 32768 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 5 | 32768.00 | 1937.05 | 99.66 | 10.20 | 10.33 | 11.80 | -20.0% | +56.8% | ok |
| 32k | 32768 | 32 | 5 | 32768.00 | 2553.19 | 56.07 | 18.54 | 18.90 | 23.27 | -26.2% | +105.9% | ok |
| 128k | 131072 | 1 | 5 | 131072.00 | 289.44 | 290.57 | 3.44 | 3.44 | 3.44 | -11.7% | +12.5% | ok |
| 128k | 131072 | 2 | 5 | 131072.00 | 472.98 | 212.50 | 4.77 | 4.77 | 5.20 | -23.1% | +45.0% | ok |
| 128k | 131072 | 4 | 5 | 131072.00 | 702.53 | 129.93 | 8.14 | 8.21 | 10.17 | -31.8% | +112.4% | ok |
| 128k | 131072 | 8 | 5 | 131072.00 | 930.90 | 66.28 | 17.11 | 16.91 | 24.02 | — | — | ok |
| 128k | 131072 | 16 | 5 | 131072.00 | 1161.89 | 30.46 | 40.02 | 40.99 | 58.70 | -52.0% | +515.4% | ok |
| 128k | 131072 | 32 | 5 | 131072.00 | 1338.20 | 13.43 | 92.22 | 98.47 | 128.94 | -61.3% | +924.5% | ok |
| 256k | 252928 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 2 | 5 | 252928.00 | 393.80 | 149.07 | 7.45 | 7.45 | 9.30 | -35.9% | +126.8% | ok |
| 256k | 252928 | 4 | 5 | 252928.00 | 540.02 | 72.67 | 17.73 | 17.92 | 25.89 | -47.6% | +362.7% | ok |
| 256k | 252928 | 8 | 5 | 252928.00 | 658.14 | 30.05 | 47.50 | 49.94 | 73.87 | — | — | ok |
| 256k | 252928 | 16 | 5 | 252928.00 | 760.08 | 12.16 | 120.00 | 129.37 | 179.32 | -68.6% | +1745.2% | ok |
| 256k | 252928 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 252928 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-256k-1.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C8: num_errors=8; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C2: underfilled=True
- decode-256k-3.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-4.json / ctx=4096 / C2: underfilled=True
- decode-256k-4.json / ctx=252928 / C1: effective concurrency <95% of target
- decode-256k-4.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-5.json / ctx=32768 / C8: num_errors=8; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-256k-5.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
