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
| prose_t0 | 3 | 27.98 | 79.80 | 41.00 | 512.00 | 0.00 | 513.77 | — | ok |
| prose_t1 | 3 | 27.35 | 54.54 | 41.00 | 512.00 | 0.00 | 751.79 | — | ok |
| code_t0 | 3 | 27.81 | 56.65 | 51.00 | 512.00 | 0.00 | 900.27 | — | ok |
| code_t1 | 3 | 28.94 | 54.92 | 51.00 | 512.00 | 0.00 | 928.56 | — | ok |
| image_t0 | 3 | 29.01 | 100.57 | 293.00 | 512.00 | 0.00 | 2913.28 | — | ok |
| image_t1 | 3 | 27.64 | 105.19 | 293.00 | 512.00 | 0.00 | 2785.37 | — | ok |
| agent_retry_bug | 3 | 28.86 | 267.35 | 1351.00 | 402.00 | 0.00 | 5082.86 | True | ok |
| agent_kv_allocator | 3 | 28.51 | 303.54 | 1319.00 | 632.00 | 0.00 | 4411.96 | True | ok |
| agent_sql_migration | 3 | 29.16 | 267.91 | 1342.00 | 352.00 | 0.00 | 5080.03 | True | ok |
| agent_cuda_align | 3 | 29.14 | 297.92 | 1353.00 | 267.00 | 0.00 | 4534.87 | True | ok |
