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
| prose_t0 | 3 | 76.78 | 177.30 | 56.00 | 512.00 | 0.00 | 315.85 | — | ok |
| prose_t1 | 3 | 76.12 | 177.47 | 56.00 | 512.00 | 0.00 | 315.54 | — | ok |
| code_t0 | 3 | 76.20 | 204.32 | 72.00 | 512.00 | 0.00 | 352.39 | — | ok |
| code_t1 | 3 | 75.67 | 204.25 | 72.00 | 512.00 | 0.00 | 352.52 | — | ok |
| image_t0 | 3 | 75.93 | 362.32 | 238.00 | 512.00 | 0.00 | 656.88 | — | ok |
| image_t1 | 3 | 75.37 | 361.47 | 238.00 | 512.00 | 0.00 | 658.42 | — | ok |
| agent_retry_bug | 3 | 78.50 | 753.10 | 1316.00 | 246.00 | 0.00 | 1745.66 | True | ok |
| agent_kv_allocator | 3 | 78.44 | 839.48 | 1276.00 | 247.00 | 0.00 | 1529.69 | True | ok |
| agent_sql_migration | 3 | 78.30 | 840.14 | 1294.00 | 236.00 | 0.00 | 1555.76 | True | ok |
| agent_cuda_align | 3 | 78.38 | 875.62 | 1308.00 | 256.00 | 0.00 | 1502.81 | True | ok |
