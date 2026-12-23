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
| prose_t0 | 1 | 32.99 | 281.97 | 43.00 | 512.00 | 0.00 | 152.50 | — | INVALID |
| prose_t1 | 1 | 32.84 | 103.96 | 43.00 | 512.00 | 39.00 | 38.48 | — | INVALID |
| code_t0 | 1 | 32.69 | 273.84 | 53.00 | 512.00 | 0.00 | 193.54 | — | INVALID |
| code_t1 | 1 | 32.77 | 100.91 | 53.00 | 512.00 | 49.00 | 39.64 | — | INVALID |
| image_t0 | 1 | — | 0.00 | — | — | — | — | — | INVALID |
| image_t1 | 1 | — | 0.00 | — | — | — | — | — | INVALID |
| agent_retry_bug | 1 | 36.61 | 2191.11 | 1359.00 | 138.00 | 623.00 | 287.81 | True | INVALID |
| agent_kv_allocator | 1 | 37.86 | 1181.91 | 1327.00 | 116.00 | 1179.00 | 117.07 | True | INVALID |
| agent_sql_migration | 1 | 33.01 | 753.29 | 1369.00 | 257.00 | 1238.00 | 169.40 | True | INVALID |
| agent_cuda_align | 1 | 33.73 | 801.09 | 1372.00 | 110.00 | 1230.00 | 170.21 | True | INVALID |

## 无效／缺失样本

- quick.json / prose_t0 / r1: invalid: Benchmark exited with code 1
- quick.json / prose_t1 / r1: invalid: Benchmark exited with code 1
- quick.json / code_t0 / r1: invalid: Benchmark exited with code 1
- quick.json / code_t1 / r1: invalid: Benchmark exited with code 1
- quick.json / image_t0 / r1: invalid: Benchmark exited with code 1
- quick.json / image_t1 / r1: invalid: Benchmark exited with code 1
- quick.json / agent_retry_bug / r1: invalid: Benchmark exited with code 1
- quick.json / agent_kv_allocator / r1: invalid: Benchmark exited with code 1
- quick.json / agent_sql_migration / r1: invalid: Benchmark exited with code 1
- quick.json / agent_cuda_align / r1: invalid: Benchmark exited with code 1
