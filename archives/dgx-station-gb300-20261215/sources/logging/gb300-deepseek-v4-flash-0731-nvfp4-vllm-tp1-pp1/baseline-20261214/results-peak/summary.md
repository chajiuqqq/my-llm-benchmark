# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 144.00 | 176.98 | 180.17 | 5.55 | 5.55 | 5.55 | — | — | ok |
| 0 | 0 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 4 | 3 | 144.00 | 559.36 | 143.67 | 6.96 | 6.95 | 7.02 | — | — | ok |
| 0 | 0 | 8 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 12 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 20 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 24 | 3 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-1.json / ctx=0 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-1.json / ctx=0 / C12: underfilled=True
- decode-1.json / ctx=0 / C16: underfilled=True
- decode-2.json / ctx=0 / C2: underfilled=True
- decode-2.json / ctx=0 / C8: underfilled=True
- decode-2.json / ctx=0 / C24: underfilled=True
- decode-3.json / ctx=0 / C2: underfilled=True
- decode-3.json / ctx=0 / C8: underfilled=True
- decode-3.json / ctx=0 / C16: underfilled=True
- decode-3.json / ctx=0 / C20: underfilled=True
- decode-3.json / ctx=0 / C24: underfilled=True
