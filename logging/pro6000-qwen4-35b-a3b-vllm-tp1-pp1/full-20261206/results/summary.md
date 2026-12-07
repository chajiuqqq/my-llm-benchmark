# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 89.00 | 114.39 | 113.80 | 8.79 | 8.79 | 8.79 | — | — | ok |
| 0 | 0 | 2 | 5 | 89.00 | 180.93 | 91.22 | 10.97 | 10.97 | 11.25 | — | — | ok |
| 0 | 0 | 4 | 5 | 89.00 | 291.88 | 73.86 | 13.54 | 13.55 | 14.17 | — | — | ok |
| 0 | 0 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 1 | 5 | 4096.00 | 112.76 | 113.86 | 8.78 | 8.78 | 8.78 | -1.4% | -0.1% | ok |
| 4k | 4096 | 2 | 5 | 4096.00 | 187.13 | 94.12 | 10.64 | 10.64 | 10.90 | +3.4% | -3.0% | ok |
| 4k | 4096 | 4 | 5 | 4096.00 | 300.72 | 74.99 | 13.34 | 13.19 | 13.70 | +3.0% | -1.5% | ok |
| 4k | 4096 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 5 | 32768.00 | 184.68 | 93.00 | 10.78 | 10.78 | 11.17 | +2.1% | -1.7% | ok |
| 32k | 32768 | 4 | 5 | 32768.00 | 299.17 | 74.89 | 13.38 | 13.21 | 13.95 | +2.5% | -1.2% | ok |
| 32k | 32768 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 1 | 5 | 131072.00 | 108.27 | 110.43 | 9.06 | 9.06 | 9.06 | -5.3% | +3.1% | ok |
| 128k | 131072 | 2 | 5 | 131072.00 | 182.85 | 92.43 | 10.86 | 10.86 | 10.98 | +1.1% | -1.0% | ok |
| 128k | 131072 | 4 | 5 | 131072.00 | 291.77 | 73.47 | 13.63 | 13.90 | 14.05 | -0.0% | +0.7% | ok |
| 128k | 131072 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 1 | 5 | 252928.00 | 113.77 | 115.57 | 8.65 | 8.65 | 8.65 | -0.5% | -1.5% | ok |
| 256k | 252928 | 2 | 5 | 252928.00 | 182.70 | 92.20 | 10.85 | 10.85 | 10.94 | +1.0% | -1.1% | ok |
| 256k | 252928 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 252928 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-1.json / ctx=0 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-1.json / ctx=0 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-1.json / ctx=0 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-1.json / ctx=4096 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-1.json / ctx=4096 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-1.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=131072 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=252928 / C4: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-2.json / ctx=0 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-2.json / ctx=0 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-2.json / ctx=0 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-2.json / ctx=4096 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-2.json / ctx=4096 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-2.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C4: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-3.json / ctx=0 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-3.json / ctx=0 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-3.json / ctx=4096 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-3.json / ctx=4096 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-3.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=252928 / C4: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4.json / ctx=0 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4.json / ctx=0 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4.json / ctx=0 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-4.json / ctx=4096 / C8: num_errors=8; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-4k-4.json / ctx=4096 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-4.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-4.json / ctx=32768 / C1: num_errors=1; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance
- decode-32k-4.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-4.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-4.json / ctx=32768 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=131072 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=252928 / C4: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-5.json / ctx=0 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-5.json / ctx=0 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-5.json / ctx=0 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-5.json / ctx=4096 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-5.json / ctx=4096 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-4k-5.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-5.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-5.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-5.json / ctx=32768 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=131072 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C4: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=252928 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
