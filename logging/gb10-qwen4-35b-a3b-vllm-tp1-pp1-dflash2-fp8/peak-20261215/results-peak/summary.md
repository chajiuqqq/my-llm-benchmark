# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 8k | 8192 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 2 | 3 | 8224.75 | 0.00 | 3926.12 | 76.47 | 46.62 | 22.29 | 22.92 | 25.78 | — | — | ok |
| 8k | 8192 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 48 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 64 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- peak-8k-1.json / ctx=8192 / C1: effective concurrency <95% of target
- peak-8k-1.json / ctx=8192 / C8: capacity_limited=True; underfilled=True
- peak-8k-1.json / ctx=8192 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-1.json / ctx=8192 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-1.json / ctx=8192 / C64: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-2.json / ctx=8192 / C1: effective concurrency <95% of target
- peak-8k-2.json / ctx=8192 / C4: capacity_limited=True; underfilled=True
- peak-8k-2.json / ctx=8192 / C8: capacity_limited=True; underfilled=True
- peak-8k-2.json / ctx=8192 / C16: capacity_limited=True; underfilled=True
- peak-8k-2.json / ctx=8192 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-2.json / ctx=8192 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-2.json / ctx=8192 / C64: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-3.json / ctx=8192 / C4: capacity_limited=True; underfilled=True
- peak-8k-3.json / ctx=8192 / C8: capacity_limited=True; underfilled=True
- peak-8k-3.json / ctx=8192 / C16: capacity_limited=True; underfilled=True
- peak-8k-3.json / ctx=8192 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-3.json / ctx=8192 / C48: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- peak-8k-3.json / ctx=8192 / C64: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
