# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 89.00 | 170.96 | 171.05 | 5.86 | 5.91 | 6.12 | — | — | ok |
| 0 | 0 | 2 | 5 | 89.00 | 275.36 | 139.36 | 7.22 | 7.26 | 7.68 | — | — | ok |
| 0 | 0 | 4 | 5 | 89.00 | 442.87 | 113.66 | 8.87 | 8.78 | 9.87 | — | — | ok |
| 0 | 0 | 8 | 5 | 89.00 | 676.71 | 88.15 | 11.45 | 11.64 | 12.63 | — | — | ok |
| 0 | 0 | 16 | 5 | 89.00 | 1045.98 | 66.99 | 14.99 | 14.97 | 16.37 | — | — | ok |
| 0 | 0 | 32 | 5 | 89.00 | 1589.59 | 51.01 | 19.69 | 19.65 | 21.25 | — | — | ok |
| 4k | 4096 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 5 | 4096.00 | 416.64 | 108.21 | 9.28 | 9.37 | 10.16 | -5.9% | +4.7% | ok |
| 4k | 4096 | 8 | 5 | 4096.00 | 624.15 | 80.29 | 12.54 | 12.44 | 13.59 | -7.8% | +9.6% | ok |
| 4k | 4096 | 16 | 5 | 4096.00 | 929.56 | 57.87 | 17.86 | 16.95 | 21.07 | -11.1% | +19.2% | ok |
| 4k | 4096 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260096 | 1 | 5 | 260096.00 | 53.05 | 183.46 | 5.48 | 5.66 | 5.82 | -69.0% | -6.5% | ok |
| 256k | 260096 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260096 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260096 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260096 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260096 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 260096 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-4k-1.json / ctx=4096 / C2: underfilled=True
- decode-32k-1.json / ctx=32768 / C1: effective concurrency <95% of target
- decode-32k-1.json / ctx=32768 / C4: capacity_limited=True; underfilled=True
- decode-32k-1.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- decode-32k-1.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- decode-32k-1.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-128k-1.json / ctx=131072 / C2: capacity_limited=True; underfilled=True
- decode-128k-1.json / ctx=131072 / C4: underfilled=True
- decode-128k-1.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
- decode-128k-1.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=260096 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-1.json / ctx=260096 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-1.json / ctx=260096 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=260096 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=260096 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-2.json / ctx=4096 / C2: underfilled=True
- decode-4k-2.json / ctx=4096 / C32: capacity_limited=True
- decode-32k-2.json / ctx=32768 / C1: effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C2: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C4: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C8: capacity_limited=True
- decode-32k-2.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-128k-2.json / ctx=131072 / C1: effective concurrency <95% of target
- decode-128k-2.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-128k-2.json / ctx=131072 / C8: capacity_limited=True
- decode-128k-2.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=260096 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-2.json / ctx=260096 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=260096 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=260096 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C1: effective concurrency <95% of target
- decode-32k-3.json / ctx=32768 / C4: capacity_limited=True
- decode-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- decode-32k-3.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- decode-32k-3.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-128k-3.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-128k-3.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-128k-3.json / ctx=131072 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-128k-3.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260096 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-3.json / ctx=260096 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-3.json / ctx=260096 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260096 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260096 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-4.json / ctx=32768 / C4: capacity_limited=True; underfilled=True
- decode-32k-4.json / ctx=32768 / C8: capacity_limited=True
- decode-32k-4.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- decode-32k-4.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-128k-4.json / ctx=131072 / C4: capacity_limited=True; underfilled=True
- decode-128k-4.json / ctx=131072 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-128k-4.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=260096 / C2: capacity_limited=True; underfilled=True
- decode-256k-4.json / ctx=260096 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-4.json / ctx=260096 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=260096 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-4.json / ctx=260096 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-5.json / ctx=4096 / C1: effective concurrency <95% of target
- decode-4k-5.json / ctx=4096 / C2: underfilled=True
- decode-32k-5.json / ctx=32768 / C1: effective concurrency <95% of target
- decode-32k-5.json / ctx=32768 / C2: underfilled=True
- decode-32k-5.json / ctx=32768 / C4: capacity_limited=True
- decode-32k-5.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- decode-32k-5.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-32k-5.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-128k-5.json / ctx=131072 / C2: underfilled=True
- decode-128k-5.json / ctx=131072 / C4: capacity_limited=True; underfilled=True
- decode-128k-5.json / ctx=131072 / C8: capacity_limited=True
- decode-128k-5.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=260096 / C2: underfilled=True
- decode-256k-5.json / ctx=260096 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-5.json / ctx=260096 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=260096 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-5.json / ctx=260096 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
