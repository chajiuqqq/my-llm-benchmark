# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 121.25 | 0.00 | 705.81 | 67.74 | 70.08 | 14.32 | 14.72 | 15.65 | — | — | ok |
| 0 | 0 | 2 | 3 | 122.33 | 0.00 | 541.27 | 101.33 | 53.39 | 18.88 | 18.90 | 20.71 | — | — | ok |
| 0 | 0 | 4 | 3 | 122.25 | 0.00 | 428.62 | 147.97 | 39.07 | 25.70 | 25.51 | 27.69 | — | — | ok |
| 0 | 0 | 8 | 3 | 122.00 | 0.00 | 335.39 | 212.93 | 28.07 | 35.85 | 36.22 | 38.65 | — | — | ok |
| 0 | 0 | 16 | 3 | 122.44 | 0.00 | 223.06 | 301.89 | 20.98 | 48.07 | 48.27 | 52.94 | — | — | ok |
| 0 | 0 | 32 | 3 | 121.00 | 0.00 | 121.00 | 394.51 | 13.45 | 75.32 | 76.30 | 82.78 | — | — | ok |
| 4k | 4096 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 8 | 3 | 4129.12 | 0.00 | 2669.52 | 169.24 | 23.38 | 43.87 | 43.56 | 52.08 | -20.5% | +22.4% | ok |
| 4k | 4096 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 3 | 32800.67 | 0.00 | 4341.54 | 52.19 | 39.77 | 28.97 | 26.85 | 42.35 | -48.5% | +53.4% | ok |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 1 | 3 | 131106.00 | 0.00 | 4603.65 | 59.89 | 71.86 | 13.92 | 13.92 | 13.92 | -11.6% | -2.8% | ok |
| 128k | 131072 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 1 | 3 | 260640.00 | 0.00 | 4274.76 | 59.09 | 64.01 | 15.62 | 15.62 | 15.62 | -12.8% | +9.1% | ok |
| 256k | 260608 | 2 | 3 | 260641.00 | 0.00 | 3153.91 | 7.18 | 9.87 | 107.96 | 107.96 | 128.52 | -92.9% | +471.7% | ok |
| 256k | 260608 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 260608 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- baseline-4k-1.json / ctx=4096 / C2: capacity_limited=True; underfilled=True
- baseline-4k-1.json / ctx=4096 / C16: capacity_limited=True
- baseline-4k-1.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- baseline-32k-1.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-128k-1.json / ctx=131072 / C2: capacity_limited=True; underfilled=True
- baseline-128k-1.json / ctx=131072 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-1.json / ctx=131072 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-128k-1.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-1.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-1.json / ctx=260608 / C4: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-256k-1.json / ctx=260608 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-1.json / ctx=260608 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-1.json / ctx=260608 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-4k-2.json / ctx=4096 / C2: underfilled=True
- baseline-4k-2.json / ctx=4096 / C4: underfilled=True
- baseline-4k-2.json / ctx=4096 / C16: capacity_limited=True; underfilled=True
- baseline-4k-2.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C8: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C16: capacity_limited=True; underfilled=True
- baseline-32k-2.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-2.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-2.json / ctx=260608 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-256k-2.json / ctx=260608 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-2.json / ctx=260608 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-2.json / ctx=260608 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-4k-3.json / ctx=4096 / C1: effective concurrency <95% of target
- baseline-4k-3.json / ctx=4096 / C2: underfilled=True
- baseline-4k-3.json / ctx=4096 / C16: capacity_limited=True
- baseline-4k-3.json / ctx=4096 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C1: effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C4: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C16: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C32: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C4: capacity_limited=True; underfilled=True
- baseline-128k-3.json / ctx=131072 / C8: capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k-3.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-3.json / ctx=260608 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-256k-3.json / ctx=260608 / C8: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-3.json / ctx=260608 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-256k-3.json / ctx=260608 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency

## Quick（C1，有限请求）

每格为各轮中位数；Agent 为两轮合计有效输出 token / 两轮 decode 秒。不是 30 秒稳态窗口，不能与 baseline 合计 TPS 直接横比。

| Workload | 轮数 | Decode tok/s | TTFT ms | 输入 tokens | 输出 tokens | 缓存 tokens | Prefill tok/s | 工具调用 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| prose_t0 | 3 | 76.73 | 98.42 | 53.00 | 512.00 | 0.00 | 538.48 | — | ok |
| prose_t1 | 3 | 70.81 | 97.58 | 53.00 | 512.00 | 0.00 | 543.17 | — | ok |
| code_t0 | 3 | 99.08 | 95.46 | 63.00 | 512.00 | 0.00 | 659.94 | — | ok |
| code_t1 | 3 | 86.36 | 109.69 | 63.00 | 512.00 | 0.00 | 574.35 | — | ok |
| image_t0 | 3 | 81.54 | 108.87 | 305.00 | 446.00 | 0.00 | 2801.51 | — | ok |
| image_t1 | 3 | 79.82 | 109.53 | 305.00 | 495.00 | 0.00 | 2784.53 | — | ok |
| agent_retry_bug | 3 | 81.05 | 293.48 | 1173.00 | 361.00 | 0.00 | 4147.77 | True | ok |
| agent_kv_allocator | 3 | 80.39 | 207.00 | 1122.00 | 611.00 | 0.00 | 5473.60 | True | ok |
| agent_sql_migration | 3 | 84.85 | 170.92 | 1144.00 | 204.00 | 0.00 | 6883.49 | True | ok |
| agent_cuda_align | 3 | 88.91 | 189.51 | 1156.00 | 166.00 | 0.00 | 6603.49 | True | ok |
