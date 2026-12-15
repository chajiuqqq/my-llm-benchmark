# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|

## Quick（C1，有限请求）

每格为各轮中位数；Agent 为两轮合计有效输出 token / 两轮 decode 秒。不是 30 秒稳态窗口，不能与 baseline 合计 TPS 直接横比。

| Workload | 轮数 | Decode tok/s | TTFT ms | 输入 tokens | 输出 tokens | 缓存 tokens | Prefill tok/s | 工具调用 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| prose_t0 | 3 | 47.04 | 70.10 | 41.00 | 512.00 | 0.00 | 584.88 | — | ok |
| prose_t1 | 3 | 45.43 | 56.87 | 41.00 | 512.00 | 0.00 | 720.99 | — | ok |
| code_t0 | 3 | 47.12 | 57.42 | 51.00 | 512.00 | 0.00 | 888.21 | — | ok |
| code_t1 | 3 | 44.95 | 57.26 | 51.00 | 512.00 | 0.00 | 890.61 | — | ok |
| image_t0 | 3 | 45.82 | 110.70 | 293.00 | 512.00 | 0.00 | 2646.74 | — | ok |
| image_t1 | 3 | 45.57 | 111.12 | 293.00 | 512.00 | 0.00 | 2636.72 | — | ok |
| agent_retry_bug | 3 | 44.76 | 307.01 | 1351.00 | 384.00 | 0.00 | 4400.15 | True | ok |
| agent_kv_allocator | 3 | 46.43 | 323.10 | 1319.00 | 645.00 | 0.00 | 4075.98 | True | ok |
| agent_sql_migration | 3 | 46.99 | 306.89 | 1342.00 | 586.00 | 0.00 | 4370.15 | True | ok |
| agent_cuda_align | 3 | 45.82 | 321.87 | 1353.00 | 320.00 | 0.00 | 4194.87 | True | ok |
