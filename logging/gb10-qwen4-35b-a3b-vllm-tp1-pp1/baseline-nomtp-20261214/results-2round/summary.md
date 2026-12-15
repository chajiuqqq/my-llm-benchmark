# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 2 | 89.00 | 31.07 | 31.32 | 31.93 | 31.92 | 31.95 | — | — | ok |
| 0 | 0 | 2 | 2 | 89.00 | 57.59 | 28.95 | 34.54 | 34.55 | 34.70 | — | — | ok |
| 0 | 0 | 4 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 8 | 2 | 89.00 | 135.75 | 17.88 | 56.02 | 56.59 | 58.46 | — | — | ok |
| 0 | 0 | 16 | 2 | 89.00 | 186.90 | 12.08 | 82.78 | 82.74 | 82.82 | — | — | ok |
| 0 | 0 | 32 | 2 | 89.00 | 268.34 | 8.74 | 114.45 | 114.42 | 114.67 | — | — | ok |
| 4k | 4096 | 1 | 2 | 4096.00 | 30.21 | 31.00 | 32.26 | 32.14 | 32.44 | -2.8% | +1.0% | ok |
| 4k | 4096 | 2 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 8 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 2 | 4096.00 | 186.63 | 11.24 | 89.06 | 89.38 | 92.61 | -0.1% | +7.6% | ok |
| 4k | 4096 | 32 | 2 | 4096.00 | 258.34 | 7.34 | 136.90 | 137.77 | 151.30 | -3.7% | +19.6% | ok |
| 32k | 32768 | 1 | 2 | 32768.00 | 30.72 | 31.03 | 32.22 | 32.22 | 32.23 | -1.1% | +0.9% | ok |
| 32k | 32768 | 2 | 2 | 32768.00 | 55.89 | 28.37 | 35.26 | 35.24 | 35.60 | -2.9% | +2.1% | ok |
| 32k | 32768 | 4 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 2 | 32768.00 | 182.49 | 11.33 | 88.31 | 88.11 | 89.21 | -2.4% | +6.7% | ok |
| 32k | 32768 | 32 | 2 | 32768.00 | 261.56 | 7.86 | 127.50 | 125.32 | 134.25 | -2.5% | +11.4% | ok |
| 128k | 131072 | 1 | 2 | 131072.00 | 30.54 | 30.72 | 32.55 | 32.55 | 32.57 | -1.7% | +2.0% | ok |
| 128k | 131072 | 2 | 2 | 131072.00 | 55.86 | 28.12 | 35.57 | 35.59 | 35.71 | -3.0% | +3.0% | ok |
| 128k | 131072 | 4 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 8 | 2 | 131072.00 | 127.26 | 17.05 | 58.99 | 61.59 | 61.95 | -6.3% | +5.3% | ok |
| 128k | 131072 | 16 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 32 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 1 | 2 | 260608.00 | 30.11 | 30.47 | 32.82 | 32.82 | 32.82 | -3.1% | +2.8% | ok |
| 256k | 260608 | 2 | 2 | 260608.00 | 54.83 | 27.87 | 35.89 | 35.89 | 36.13 | -4.8% | +3.9% | ok |
| 256k | 260608 | 4 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 8 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 16 | 2 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 32 | 2 | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 260608 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-1.json / ctx=0 / C4: underfilled=True
- decode-4k-1.json / ctx=4096 / C2: underfilled=True
- decode-4k-1.json / ctx=4096 / C4: underfilled=True
- decode-4k-1.json / ctx=4096 / C8: underfilled=True
- decode-32k-1.json / ctx=32768 / C8: underfilled=True
- decode-128k-1.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=260608 / C4: underfilled=True
- decode-256k-1.json / ctx=260608 / C8: underfilled=True
- decode-256k-1.json / ctx=260608 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=260608 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-2.json / ctx=4096 / C4: underfilled=True
- decode-4k-2.json / ctx=4096 / C8: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C4: underfilled=True
- decode-32k-2.json / ctx=32768 / C8: underfilled=True
- decode-128k-2.json / ctx=131072 / C4: underfilled=True
- decode-128k-2.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=260608 / C4: underfilled=True
- decode-256k-2.json / ctx=260608 / C8: underfilled=True
- decode-256k-2.json / ctx=260608 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=260608 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
