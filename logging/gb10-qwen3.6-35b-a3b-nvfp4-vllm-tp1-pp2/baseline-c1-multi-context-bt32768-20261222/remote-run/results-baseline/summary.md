# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 1 | 111.67 | 0.00 | 1532.04 | 47.10 | 47.39 | 21.10 | 21.14 | 21.21 | — | — | ok |
| 4k | 4096 | 1 | 1 | 4127.33 | 0.00 | 7911.35 | 45.70 | 48.77 | 20.52 | 20.37 | 21.10 | -3.0% | -2.8% | ok |
| 8k | 8192 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 12k | 12288 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 16k | 16384 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 24k | 24576 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- baseline-8k.json / ctx=8192 / C1: effective concurrency <95% of target
- baseline-12k.json / ctx=12288 / C1: effective concurrency <95% of target
- baseline-16k.json / ctx=16384 / C1: effective concurrency <95% of target
- baseline-24k.json / ctx=24576 / C1: effective concurrency <95% of target
- baseline-32k.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-128k.json / ctx=131072 / C1: effective concurrency <95% of target
