# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 77.00 | 102.71 | 106.08 | 9.43 | 9.43 | 9.43 | — | — | ok |
| 0 | 0 | 2 | 3 | 77.00 | 171.28 | 86.07 | 11.62 | 11.62 | 11.68 | — | — | ok |
| 0 | 0 | 4 | 3 | 77.00 | 246.70 | 62.96 | 15.90 | 15.91 | 16.27 | — | — | ok |
| 0 | 0 | 8 | 3 | 77.00 | 350.12 | 45.00 | 22.24 | 22.13 | 22.75 | — | — | ok |
| 0 | 0 | 16 | 3 | 77.00 | 493.76 | 32.27 | 31.02 | 31.01 | 32.17 | — | — | ok |
| 0 | 0 | 32 | 3 | 77.00 | 665.07 | 22.17 | 45.20 | 45.23 | 48.04 | — | — | ok |
| 0 | 0 | 48 | 3 | 77.00 | 763.47 | 17.10 | 58.59 | 58.53 | 62.47 | — | — | ok |
| 0 | 0 | 64 | 3 | 77.00 | 833.09 | 14.06 | 71.23 | 71.13 | 75.24 | — | — | ok |
| 0 | 0 | 96 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 128 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 3 | 32768.00 | 62.24 | 63.95 | 15.64 | 15.64 | 15.64 | -39.4% | +65.9% | ok |
| 32k | 32768 | 2 | 3 | 32768.00 | 110.68 | 52.36 | 19.12 | 19.12 | 19.73 | -35.4% | +64.6% | ok |
| 32k | 32768 | 4 | 3 | 32768.00 | 138.09 | 30.47 | 33.53 | 32.98 | 38.79 | -44.0% | +110.9% | ok |
| 32k | 32768 | 8 | 3 | 32768.00 | 175.91 | 16.72 | 62.98 | 63.95 | 78.61 | -49.8% | +183.2% | ok |
| 32k | 32768 | 16 | 3 | 32768.00 | 153.83 | 6.21 | 171.19 | 174.40 | 217.80 | -68.8% | +451.9% | ok |
| 32k | 32768 | 32 | 3 | 32768.00 | 107.95 | 2.32 | 445.98 | 471.85 | 510.78 | -83.8% | +886.7% | ok |
| 32k | 32768 | 48 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 64 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 96 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 128 | 3 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-1.json / ctx=0 / C96: num_errors=32; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-1.json / ctx=0 / C128: num_errors=128; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C48: num_errors=4; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-1.json / ctx=32768 / C96: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-1.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-2.json / ctx=0 / C96: num_errors=32; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-2.json / ctx=0 / C128: num_errors=128; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C48: num_errors=4; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-32k-2.json / ctx=32768 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-2.json / ctx=32768 / C96: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-2.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C96: num_errors=32; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-3.json / ctx=0 / C128: num_errors=64; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C48: num_errors=4; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C96: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
