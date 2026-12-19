# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 8k | 8192 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 2 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 4 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 8 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 12 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 8k | 8192 | 16 | 1 | 8216.62 | 0.00 | 976.01 | 214.68 | 11.92 | 84.51 | 84.43 | 94.15 | — | — | ok |
| 8k | 8192 | 20 | 1 | 8216.50 | 0.00 | 811.07 | 236.85 | 10.21 | 99.04 | 99.05 | 112.71 | — | — | ok |
| 8k | 8192 | 24 | 1 | 8215.92 | 0.00 | 694.62 | 257.05 | 8.97 | 113.03 | 113.19 | 130.54 | — | — | ok |

无效／缺失样本：

- peak-8k.json / ctx=8192 / C1: effective concurrency <95% of target
- peak-8k.json / ctx=8192 / C2: underfilled=True
- peak-8k.json / ctx=8192 / C4: underfilled=True
- peak-8k.json / ctx=8192 / C8: underfilled=True
- peak-8k.json / ctx=8192 / C12: underfilled=True
