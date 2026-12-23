# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 8k | 8192 | 1 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 2 | 1 | 8192.00 | 472.63 | 265.08 | 3.82 | 3.80 | 4.22 | — | — | ok |
| 8k | 8192 | 4 | 1 | 8192.00 | 694.68 | 190.54 | 5.34 | 5.21 | 6.32 | — | — | ok |
| 8k | 8192 | 8 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 12 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 16 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 24 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 32 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 48 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 64 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 96 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 128 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 160 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 192 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 256 | 1 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-8k.json / ctx=8192 / C1: effective concurrency <95% of target
- decode-8k.json / ctx=8192 / C8: underfilled=True
- decode-8k.json / ctx=8192 / C12: underfilled=True
- decode-8k.json / ctx=8192 / C16: capacity_limited=True; underfilled=True
- decode-8k.json / ctx=8192 / C24: capacity_limited=True; underfilled=True
- decode-8k.json / ctx=8192 / C32: capacity_limited=True
- decode-8k.json / ctx=8192 / C48: capacity_limited=True; underfilled=True
- decode-8k.json / ctx=8192 / C64: capacity_limited=True
- decode-8k.json / ctx=8192 / C96: capacity_limited=True; underfilled=True
- decode-8k.json / ctx=8192 / C128: capacity_limited=True; underfilled=True
- decode-8k.json / ctx=8192 / C160: capacity_limited=True; underfilled=True
- decode-8k.json / ctx=8192 / C192: capacity_limited=True; underfilled=True; warmup_timed_out=True
- decode-8k.json / ctx=8192 / C256: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
