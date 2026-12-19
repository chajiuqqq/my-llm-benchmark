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
| prose_t0 | 3 | 76.77 | 178.22 | 56.00 | 512.00 | 0.00 | 314.22 | — | ok |
| prose_t1 | 3 | 76.13 | 177.46 | 56.00 | 512.00 | 0.00 | 315.56 | — | ok |
| code_t0 | 3 | 76.21 | 204.23 | 72.00 | 512.00 | 0.00 | 352.54 | — | ok |
| code_t1 | 3 | 75.66 | 204.54 | 72.00 | 512.00 | 0.00 | 352.01 | — | ok |
| image_t0 | 3 | 75.92 | 361.37 | 238.00 | 512.00 | 0.00 | 658.61 | — | ok |
| image_t1 | 3 | 75.32 | 361.74 | 238.00 | 512.00 | 0.00 | 657.92 | — | ok |
| agent_retry_bug | 3 | 78.77 | 749.17 | 1316.00 | 230.00 | 0.00 | 1754.86 | True | ok |
| agent_kv_allocator | 3 | 78.20 | 841.27 | 1280.00 | 249.00 | 0.00 | 1531.17 | True | ok |
| agent_sql_migration | 3 | 77.65 | 842.37 | 1296.00 | 287.00 | 0.00 | 1554.46 | True | ok |
| agent_cuda_align | 3 | 77.90 | 766.99 | 1308.00 | 287.00 | 0.00 | 1701.80 | True | ok |
