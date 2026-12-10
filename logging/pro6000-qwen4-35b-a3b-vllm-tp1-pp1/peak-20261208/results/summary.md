# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 89.00 | 172.48 | 173.34 | 5.78 | 5.87 | 6.12 | — | — | ok |
| 0 | 0 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 4 | 3 | 89.00 | 438.00 | 110.82 | 9.05 | 8.99 | 9.77 | — | — | ok |
| 0 | 0 | 8 | 3 | 89.00 | 671.12 | 86.66 | 11.62 | 11.76 | 12.53 | — | — | ok |
| 0 | 0 | 16 | 3 | 89.00 | 1037.73 | 67.22 | 14.93 | 14.94 | 16.05 | — | — | ok |
| 0 | 0 | 32 | 3 | 89.00 | 1592.88 | 51.27 | 19.59 | 19.65 | 21.14 | — | — | ok |
| 0 | 0 | 48 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 64 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 96 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 128 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 48 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 64 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 96 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 128 | 3 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-1.json / ctx=0 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-1.json / ctx=0 / C64: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-1.json / ctx=0 / C96: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-1.json / ctx=0 / C128: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C2: underfilled=True
- decode-32k-1.json / ctx=32768 / C4: underfilled=True
- decode-32k-1.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- decode-32k-1.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- decode-32k-1.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-1.json / ctx=32768 / C96: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-1.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-2.json / ctx=0 / C2: underfilled=True
- decode-2.json / ctx=0 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-2.json / ctx=0 / C64: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-2.json / ctx=0 / C96: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-2.json / ctx=0 / C128: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C1: effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C2: capacity_limited=True
- decode-32k-2.json / ctx=32768 / C4: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-2.json / ctx=32768 / C96: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-2.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-3.json / ctx=0 / C64: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-3.json / ctx=0 / C96: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-3.json / ctx=0 / C128: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C1: effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C4: capacity_limited=True
- decode-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- decode-32k-3.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C96: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C128: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
