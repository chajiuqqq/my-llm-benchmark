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
| prose_t0 | 3 | 11.78 | 436.77 | 41.00 | 512.00 | 0.00 | 93.87 | — | INVALID |
| prose_t1 | 3 | 11.77 | 407.19 | 41.00 | 512.00 | 0.00 | 100.69 | — | INVALID |
| code_t0 | 3 | 11.79 | 488.34 | 53.00 | 512.00 | 0.00 | 108.53 | — | INVALID |
| code_t1 | 3 | 11.77 | 488.05 | 53.00 | 512.00 | 0.00 | 108.59 | — | INVALID |
| image_t0 | 3 | — | 0.00 | — | — | — | — | — | INVALID |
| image_t1 | 3 | — | 0.00 | — | — | — | — | — | INVALID |
| agent_retry_bug | 3 | 12.51 | 2094.24 | 996.00 | 102.00 | 0.00 | 482.49 | True | INVALID |
| agent_kv_allocator | 3 | 12.06 | 2182.30 | 967.00 | 107.00 | 0.00 | 455.19 | True | INVALID |
| agent_sql_migration | 3 | 12.57 | 2097.81 | 981.00 | 95.00 | 0.00 | 474.72 | True | INVALID |
| agent_cuda_align | 3 | 12.14 | 1835.88 | 992.00 | 66.00 | 0.00 | 539.28 | True | INVALID |

## 无效／缺失样本

- quick-1.json / prose_t0 / r1: invalid: Benchmark exited with code 1
- quick-1.json / prose_t1 / r1: invalid: Benchmark exited with code 1
- quick-1.json / code_t0 / r1: invalid: Benchmark exited with code 1
- quick-1.json / code_t1 / r1: invalid: Benchmark exited with code 1
- quick-1.json / image_t0 / r1: invalid: Benchmark exited with code 1
- quick-1.json / image_t1 / r1: invalid: Benchmark exited with code 1
- quick-1.json / agent_retry_bug / r1: invalid: Benchmark exited with code 1
- quick-1.json / agent_kv_allocator / r1: invalid: Benchmark exited with code 1
- quick-1.json / agent_sql_migration / r1: invalid: Benchmark exited with code 1
- quick-1.json / agent_cuda_align / r1: invalid: Benchmark exited with code 1
- quick-2.json / prose_t0 / r2: invalid: Benchmark exited with code 1
- quick-2.json / prose_t1 / r2: invalid: Benchmark exited with code 1
- quick-2.json / code_t0 / r2: invalid: Benchmark exited with code 1
- quick-2.json / code_t1 / r2: invalid: Benchmark exited with code 1
- quick-2.json / image_t0 / r2: invalid: Benchmark exited with code 1
- quick-2.json / image_t1 / r2: invalid: Benchmark exited with code 1
- quick-2.json / agent_retry_bug / r2: invalid: Benchmark exited with code 1
- quick-2.json / agent_kv_allocator / r2: invalid: Benchmark exited with code 1
- quick-2.json / agent_sql_migration / r2: invalid: Benchmark exited with code 1
- quick-2.json / agent_cuda_align / r2: invalid: Benchmark exited with code 1
- quick-3.json / prose_t0 / r3: invalid: Benchmark exited with code 1
- quick-3.json / prose_t1 / r3: invalid: Benchmark exited with code 1
- quick-3.json / code_t0 / r3: invalid: Benchmark exited with code 1
- quick-3.json / code_t1 / r3: invalid: Benchmark exited with code 1
- quick-3.json / image_t0 / r3: invalid: Benchmark exited with code 1
- quick-3.json / image_t1 / r3: invalid: Benchmark exited with code 1
- quick-3.json / agent_retry_bug / r3: invalid: Benchmark exited with code 1
- quick-3.json / agent_kv_allocator / r3: invalid: Benchmark exited with code 1
- quick-3.json / agent_sql_migration / r3: invalid: Benchmark exited with code 1
- quick-3.json / agent_cuda_align / r3: invalid: Benchmark exited with code 1
