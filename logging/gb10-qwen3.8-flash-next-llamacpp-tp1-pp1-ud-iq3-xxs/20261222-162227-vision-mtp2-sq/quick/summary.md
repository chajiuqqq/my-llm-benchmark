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
| prose_t0 | 1 | 44.84 | 144.30 | 43.00 | 512.00 | 39.00 | 27.72 | — | ok |
| prose_t1 | 1 | 41.55 | 110.42 | 43.00 | 512.00 | 39.00 | 36.22 | — | ok |
| code_t0 | 1 | 57.23 | 131.08 | 53.00 | 512.00 | 49.00 | 30.52 | — | ok |
| code_t1 | 1 | 54.31 | 112.38 | 53.00 | 512.00 | 49.00 | 35.59 | — | ok |
| image_t0 | 1 | 43.23 | 831.51 | 295.00 | 213.00 | 0.00 | 354.78 | — | ok |
| image_t1 | 1 | 40.58 | 96.40 | 295.00 | 265.00 | 291.00 | 41.49 | — | ok |
| agent_retry_bug | 1 | 66.22 | 2208.41 | 1359.00 | 112.00 | 623.00 | 285.05 | True | ok |
| agent_kv_allocator | 1 | 69.02 | 1050.10 | 1327.00 | 114.00 | 1179.00 | 131.33 | True | ok |
| agent_sql_migration | 1 | 54.78 | 783.37 | 1375.00 | 180.00 | 1245.00 | 161.93 | True | ok |
| agent_cuda_align | 1 | 58.68 | 842.30 | 1372.00 | 108.00 | 1231.00 | 160.99 | True | ok |
