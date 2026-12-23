# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 4k | 4096 | 1 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 2 | 1 | 4096.00 | 487.95 | 257.77 | 3.92 | 3.83 | 4.55 | — | — | ok |
| 4k | 4096 | 4 | 1 | 4096.00 | 781.80 | 207.29 | 4.87 | 4.80 | 5.50 | — | — | ok |
| 4k | 4096 | 8 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 12 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 1 | 4096.00 | 1701.04 | 113.27 | 8.95 | 8.90 | 10.28 | — | — | ok |
| 4k | 4096 | 24 | 1 | 4096.00 | 2080.42 | 92.84 | 11.02 | 10.84 | 12.96 | — | — | ok |
| 4k | 4096 | 32 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 48 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 64 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 96 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 128 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 160 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 192 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 256 | 1 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-4k.json / ctx=4096 / C1: effective concurrency <95% of target
- decode-4k.json / ctx=4096 / C8: underfilled=True
- decode-4k.json / ctx=4096 / C12: underfilled=True
- decode-4k.json / ctx=4096 / C32: underfilled=True
- decode-4k.json / ctx=4096 / C48: capacity_limited=True
- decode-4k.json / ctx=4096 / C64: capacity_limited=True
- decode-4k.json / ctx=4096 / C96: capacity_limited=True
- decode-4k.json / ctx=4096 / C128: capacity_limited=True; underfilled=True
- decode-4k.json / ctx=4096 / C160: capacity_limited=True
- decode-4k.json / ctx=4096 / C192: capacity_limited=True; underfilled=True
- decode-4k.json / ctx=4096 / C256: capacity_limited=True
