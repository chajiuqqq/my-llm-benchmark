# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 77.00 | 325.51 | 324.19 | 3.09 | 3.09 | 3.09 | — | — | ok |
| 0 | 0 | 2 | 3 | 77.00 | 609.36 | 301.97 | 3.32 | 3.29 | 3.43 | — | — | ok |
| 0 | 0 | 4 | 3 | 77.00 | 1024.81 | 259.53 | 3.86 | 3.88 | 3.97 | — | — | ok |
| 0 | 0 | 8 | 3 | 77.00 | 1614.12 | 204.13 | 4.90 | 4.89 | 5.06 | — | — | ok |
| 0 | 0 | 16 | 3 | 77.00 | 2418.27 | 153.61 | 6.51 | 6.50 | 6.69 | — | — | ok |
| 0 | 0 | 32 | 3 | 77.00 | 3456.50 | 110.51 | 9.05 | 9.00 | 9.34 | — | — | ok |
| 0 | 0 | 48 | 3 | 77.00 | 4087.87 | 87.51 | 11.43 | 11.41 | 11.79 | — | — | ok |
| 0 | 0 | 64 | 3 | 77.00 | 4668.41 | 74.72 | 13.39 | 13.32 | 13.87 | — | — | ok |
| 0 | 0 | 96 | 3 | 77.00 | 5218.25 | 55.82 | 17.93 | 17.95 | 18.53 | — | — | ok |
| 0 | 0 | 128 | 3 | 77.00 | 5742.15 | 46.19 | 21.67 | 21.77 | 22.43 | — | — | ok |
| 32k | 32768 | 1 | 3 | 32768.00 | 304.95 | 322.87 | 3.10 | 3.10 | 3.14 | -6.3% | +0.4% | ok |
| 32k | 32768 | 2 | 3 | 32768.00 | 532.89 | 272.52 | 3.72 | 3.56 | 4.20 | -12.5% | +12.2% | ok |
| 32k | 32768 | 4 | 3 | 32768.00 | 931.73 | 224.99 | 4.45 | 4.44 | 4.69 | -9.1% | +15.5% | ok |
| 32k | 32768 | 8 | 3 | 32768.00 | 1364.32 | 154.94 | 6.49 | 6.42 | 7.05 | -15.5% | +32.4% | ok |
| 32k | 32768 | 16 | 3 | 32768.00 | 1941.77 | 99.94 | 10.18 | 10.13 | 11.94 | -19.7% | +56.3% | ok |
| 32k | 32768 | 32 | 3 | 32768.00 | 2565.32 | 56.27 | 18.55 | 18.99 | 23.36 | -25.8% | +104.9% | ok |
| 32k | 32768 | 48 | 3 | 32768.00 | 2855.99 | 37.67 | 28.09 | 28.30 | 36.25 | -30.1% | +145.7% | ok |
| 32k | 32768 | 64 | 3 | 32768.00 | 3107.10 | 28.34 | 37.86 | 38.68 | 48.95 | -33.4% | +182.7% | ok |
| 32k | 32768 | 96 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 128 | 3 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-32k-1.json / ctx=32768 / C96: num_errors=96; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-2.json / ctx=32768 / C96: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C96: num_errors=96; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
