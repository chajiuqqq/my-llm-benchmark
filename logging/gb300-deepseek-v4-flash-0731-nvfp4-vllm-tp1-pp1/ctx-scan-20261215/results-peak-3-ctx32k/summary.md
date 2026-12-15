# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 32k | 32768 | 1 | 1 | 32768.00 | 231.17 | 328.37 | 3.05 | 3.07 | 3.21 | — | — | ok |
| 32k | 32768 | 2 | 1 | 32768.00 | 335.82 | 219.50 | 4.62 | 4.70 | 5.00 | — | — | ok |
| 32k | 32768 | 4 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 12 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 24 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 48 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 64 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 96 | 1 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 128 | 1 | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- decode-32k.json / ctx=32768 / C4: capacity_limited=True
- decode-32k.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- decode-32k.json / ctx=32768 / C12: capacity_limited=True; underfilled=True
- decode-32k.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- decode-32k.json / ctx=32768 / C24: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- decode-32k.json / ctx=32768 / C32: capacity_limited=True; underfilled=True
- decode-32k.json / ctx=32768 / C48: capacity_limited=True; underfilled=True
- decode-32k.json / ctx=32768 / C64: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k.json / ctx=32768 / C96: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- decode-32k.json / ctx=32768 / C128: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
