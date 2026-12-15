# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 2 | 1 | 144.00 | 506.88 | 264.20 | 3.80 | 3.79 | 4.09 | — | — | ok |
| 0 | 0 | 4 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 8 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 12 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 1 | 144.00 | 1922.60 | 126.40 | 8.00 | 8.15 | 8.87 | — | — | ok |
| 0 | 0 | 24 | 1 | 144.00 | 2460.71 | 106.14 | 9.62 | 9.43 | 11.27 | — | — | ok |
| 0 | 0 | 32 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 48 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 64 | 1 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode.json / ctx=0 / C1: effective concurrency <95% of target
- decode.json / ctx=0 / C4: underfilled=True
- decode.json / ctx=0 / C8: underfilled=True
- decode.json / ctx=0 / C12: underfilled=True
- decode.json / ctx=0 / C32: underfilled=True
- decode.json / ctx=0 / C48: underfilled=True
- decode.json / ctx=0 / C64: underfilled=True
