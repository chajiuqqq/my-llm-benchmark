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
| prose_t0 | 1 | 88.40 | 179.79 | 56.00 | 512.00 | 0.00 | 311.47 | — | ok |
| prose_t1 | 1 | 84.64 | 162.48 | 56.00 | 512.00 | 0.00 | 344.65 | — | ok |
| code_t0 | 1 | 118.93 | 206.17 | 72.00 | 512.00 | 0.00 | 349.23 | — | ok |
| code_t1 | 1 | 104.45 | 185.95 | 72.00 | 512.00 | 0.00 | 387.20 | — | ok |
| image_t0 | 1 | 96.90 | 547.48 | 238.00 | 512.00 | 0.00 | 434.72 | — | ok |
| image_t1 | 1 | 94.33 | 342.63 | 238.00 | 512.00 | 0.00 | 694.63 | — | ok |
| agent_retry_bug | 1 | 109.87 | 1022.78 | 1316.00 | 296.00 | 0.00 | 1441.64 | True | ok |
| agent_kv_allocator | 1 | 116.30 | 793.54 | 1281.00 | 266.00 | 0.00 | 1620.20 | True | ok |
| agent_sql_migration | 1 | 119.76 | 842.01 | 1302.00 | 304.00 | 0.00 | 1582.65 | True | ok |
| agent_cuda_align | 1 | 111.77 | 815.63 | 1306.00 | 221.00 | 0.00 | 1606.80 | True | ok |
