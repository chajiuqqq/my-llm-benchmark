# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 77.00 | 624.94 | 626.75 | 1.60 | 1.58 | 1.64 | — | — | ok |
| 0 | 0 | 2 | 5 | 77.00 | 1103.90 | 555.03 | 1.80 | 1.81 | 1.85 | — | — | ok |
| 0 | 0 | 4 | 5 | 77.00 | 1915.09 | 486.15 | 2.06 | 2.09 | 2.17 | — | — | ok |
| 0 | 0 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 5 | 77.00 | 4935.12 | 310.93 | 3.22 | 3.21 | 3.37 | — | — | ok |
| 0 | 0 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 1 | 5 | 4096.00 | 622.52 | 630.23 | 1.59 | 1.58 | 1.61 | -0.4% | -0.6% | ok |
| 4k | 4096 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 5 | 4096.00 | 1870.01 | 483.56 | 2.08 | 2.10 | 2.18 | -2.4% | +1.1% | ok |
| 4k | 4096 | 8 | 5 | 4096.00 | 3080.30 | 390.65 | 2.56 | 2.56 | 2.65 | — | — | ok |
| 4k | 4096 | 16 | 5 | 4096.00 | 4619.08 | 287.67 | 3.50 | 3.47 | 3.99 | -6.4% | +8.6% | ok |
| 4k | 4096 | 32 | 5 | 4096.00 | 7335.15 | 226.50 | 4.42 | 4.41 | 4.54 | — | — | ok |
| 32k | 32768 | 1 | 5 | 32768.00 | 586.71 | 617.06 | 1.62 | 1.63 | 1.67 | -6.1% | +1.7% | ok |
| 32k | 32768 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 5 | 32768.00 | 1700.13 | 434.08 | 2.31 | 2.33 | 2.45 | -11.2% | +12.0% | ok |
| 32k | 32768 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 5 | 32768.00 | 6329.81 | 164.26 | 6.17 | 6.20 | 7.07 | — | — | ok |
| 128k | 131072 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 16 | 5 | 131072.00 | 3303.25 | 148.42 | 6.99 | 7.10 | 8.61 | -33.1% | +117.0% | ok |
| 128k | 131072 | 32 | 5 | 131072.00 | 4290.58 | 79.20 | 13.58 | 13.88 | 17.81 | — | — | ok |
| 256k | 252928 | 1 | 5 | 252928.00 | 401.55 | 493.52 | 2.03 | 2.03 | 2.03 | -35.7% | +26.9% | ok |
| 256k | 252928 | 2 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 252928 | 16 | 5 | 252928.00 | 2507.59 | 88.49 | 12.41 | 12.47 | 16.63 | -49.2% | +285.2% | ok |
| 256k | 252928 | 32 | 5 | 252928.00 | 3083.26 | 43.57 | 25.85 | 27.43 | 34.64 | — | — | ok |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 252928 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-4k-1.json / ctx=4096 / C2: underfilled=True
- decode-32k-1.json / ctx=32768 / C8: capacity_limited=True
- decode-32k-1.json / ctx=32768 / C16: capacity_limited=True
- decode-128k-1.json / ctx=131072 / C2: capacity_limited=True; underfilled=True
- decode-128k-1.json / ctx=131072 / C4: capacity_limited=True; underfilled=True
- decode-128k-1.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
- decode-256k-1.json / ctx=252928 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-1.json / ctx=252928 / C4: capacity_limited=True; underfilled=True
- decode-256k-1.json / ctx=252928 / C8: capacity_limited=True; underfilled=True
- decode-2.json / ctx=0 / C32: num_errors=32; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-32k-2.json / ctx=32768 / C8: capacity_limited=True
- decode-128k-2.json / ctx=131072 / C2: underfilled=True
- decode-128k-2.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
- decode-256k-2.json / ctx=252928 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-2.json / ctx=252928 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-2.json / ctx=252928 / C8: capacity_limited=True; underfilled=True
- decode-32k-3.json / ctx=32768 / C2: capacity_limited=True
- decode-32k-3.json / ctx=32768 / C8: capacity_limited=True
- decode-32k-3.json / ctx=32768 / C16: capacity_limited=True
- decode-128k-3.json / ctx=131072 / C4: capacity_limited=True; underfilled=True
- decode-128k-3.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
- decode-256k-3.json / ctx=252928 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-3.json / ctx=252928 / C4: capacity_limited=True; underfilled=True
- decode-256k-3.json / ctx=252928 / C8: capacity_limited=True; underfilled=True
- decode-4.json / ctx=0 / C8: num_errors=8; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-32k-4.json / ctx=32768 / C16: capacity_limited=True
- decode-128k-4.json / ctx=131072 / C1: effective concurrency <95% of target
- decode-128k-4.json / ctx=131072 / C2: capacity_limited=True; underfilled=True
- decode-128k-4.json / ctx=131072 / C4: capacity_limited=True; underfilled=True
- decode-128k-4.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
- decode-256k-4.json / ctx=252928 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-4.json / ctx=252928 / C4: capacity_limited=True; underfilled=True
- decode-256k-4.json / ctx=252928 / C8: capacity_limited=True; underfilled=True
- decode-32k-5.json / ctx=32768 / C8: capacity_limited=True
- decode-32k-5.json / ctx=32768 / C16: capacity_limited=True
- decode-128k-5.json / ctx=131072 / C2: capacity_limited=True
- decode-128k-5.json / ctx=131072 / C4: capacity_limited=True; underfilled=True
- decode-128k-5.json / ctx=131072 / C8: capacity_limited=True; underfilled=True
- decode-256k-5.json / ctx=252928 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-5.json / ctx=252928 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-256k-5.json / ctx=252928 / C8: capacity_limited=True; underfilled=True
