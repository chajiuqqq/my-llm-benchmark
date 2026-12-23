# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 4k | 4096 | 1 | 1 | 4128.33 | 0.00 | 7987.64 | 43.83 | 45.50 | 21.98 | 22.18 | 22.23 | — | — | ok |
| 4k | 4096 | 2 | 1 | 4129.50 | 0.00 | 5831.02 | 44.99 | 22.90 | 43.70 | 43.88 | 44.56 | — | — | ok |
| 4k | 4096 | 4 | 1 | 4130.75 | 0.00 | 2242.29 | 86.32 | 22.51 | 44.53 | 43.38 | 48.08 | — | — | ok |
| 4k | 4096 | 8 | 1 | 4129.00 | 0.00 | 1166.56 | 152.56 | 21.64 | 46.86 | 46.65 | 53.38 | — | — | ok |
| 4k | 4096 | 16 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 32 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- baseline-4k.json / ctx=4096 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-4k.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; effective concurrency <95% of target
