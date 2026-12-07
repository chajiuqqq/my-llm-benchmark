# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 5 | 119.00 | 90.01 | 90.01 | 11.11 | 11.11 | 11.11 | — | — | ok |
| 0 | 0 | 4 | 5 | 119.00 | 341.29 | 85.39 | 11.71 | 11.71 | 11.71 | — | — | ok |
| 0 | 0 | 8 | 5 | 119.00 | 662.17 | 82.86 | 12.07 | 12.07 | 12.07 | — | — | ok |
| 0 | 0 | 16 | 5 | 119.00 | 1232.58 | 77.22 | 12.95 | 12.95 | 12.95 | — | — | ok |
| 0 | 0 | 32 | 5 | 119.00 | 2262.16 | 71.01 | 14.08 | 14.08 | 14.08 | — | — | ok |
| 0 | 0 | 48 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 64 | 5 | 119.00 | 3800.69 | 59.70 | 16.75 | 16.76 | 16.76 | — | — | ok |
| 4k | 4096 | 1 | 5 | 4098.00 | 89.52 | 89.54 | 11.17 | 11.17 | 11.17 | -0.5% | +0.5% | ok |
| 4k | 4096 | 4 | 5 | 4098.00 | 339.71 | 84.96 | 11.77 | 11.77 | 11.77 | -0.5% | +0.5% | ok |
| 4k | 4096 | 8 | 5 | 4098.00 | 656.87 | 82.18 | 12.17 | 12.17 | 12.17 | -0.8% | +0.8% | ok |
| 4k | 4096 | 16 | 5 | 4098.00 | 1215.32 | 76.09 | 13.14 | 13.14 | 13.14 | -1.4% | +1.5% | ok |
| 4k | 4096 | 32 | 5 | 4098.00 | 2190.91 | 68.69 | 14.56 | 14.55 | 14.58 | -3.1% | +3.4% | ok |
| 4k | 4096 | 48 | 5 | 4098.00 | 2916.42 | 60.91 | 16.42 | 16.40 | 16.47 | — | — | ok |
| 4k | 4096 | 64 | 5 | 4098.00 | 3608.78 | 56.48 | 17.71 | 17.71 | 17.79 | -5.0% | +5.7% | ok |
| 32k | 32768 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 48 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 64 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 121856 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 121856 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 121856 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 121856 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 121856 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 121856 | 48 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 121856 | 64 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 255k | 121856 | 1 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 255k | 121856 | 4 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 255k | 121856 | 8 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 255k | 121856 | 16 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 255k | 121856 | 32 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 255k | 121856 | 48 | 5 | — | — | — | — | — | — | — | — | INVALID |
| 255k | 121856 | 64 | 5 | — | — | — | — | — | — | — | — | INVALID |

128K 为总上下文上限场景，已为输出预留空间；输入目标为 121856 tokens，不是完整 131072-token 输入。实际输入见表中 usage 统计。

255K 为总上下文上限场景，已为输出预留空间；输入目标为 121856 tokens，不是完整 261120-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-32k-1.json / ctx=32768 / C1: observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C4: observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C8: observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C16: observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C32: observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C48: observed input outside exact-target tolerance
- decode-32k-1.json / ctx=32768 / C64: observed input outside exact-target tolerance
- decode-128k-1.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-128k-1.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-128k-1.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-128k-1.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-128k-1.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-1.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-255k-1.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-255k-1.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-255k-1.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-255k-1.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-1.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-1.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-2.json / ctx=32768 / C1: observed input outside exact-target tolerance
- decode-32k-2.json / ctx=32768 / C4: observed input outside exact-target tolerance
- decode-32k-2.json / ctx=32768 / C8: observed input outside exact-target tolerance
- decode-32k-2.json / ctx=32768 / C16: observed input outside exact-target tolerance
- decode-32k-2.json / ctx=32768 / C32: observed input outside exact-target tolerance
- decode-32k-2.json / ctx=32768 / C48: observed input outside exact-target tolerance
- decode-32k-2.json / ctx=32768 / C64: observed input outside exact-target tolerance
- decode-128k-2.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-128k-2.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-128k-2.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-128k-2.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-128k-2.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-2.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-255k-2.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-255k-2.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-255k-2.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-255k-2.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-2.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-2.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C1: observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C4: observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C8: observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C16: observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C32: observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C48: observed input outside exact-target tolerance
- decode-32k-3.json / ctx=32768 / C64: observed input outside exact-target tolerance
- decode-128k-3.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-128k-3.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-128k-3.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-128k-3.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-128k-3.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-3.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-255k-3.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-255k-3.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-255k-3.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-255k-3.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-3.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-3.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4.json / ctx=0 / C48: num_errors=40; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- decode-32k-4.json / ctx=32768 / C1: observed input outside exact-target tolerance
- decode-32k-4.json / ctx=32768 / C4: observed input outside exact-target tolerance
- decode-32k-4.json / ctx=32768 / C8: observed input outside exact-target tolerance
- decode-32k-4.json / ctx=32768 / C16: observed input outside exact-target tolerance
- decode-32k-4.json / ctx=32768 / C32: observed input outside exact-target tolerance
- decode-32k-4.json / ctx=32768 / C48: observed input outside exact-target tolerance
- decode-32k-4.json / ctx=32768 / C64: observed input outside exact-target tolerance
- decode-128k-4.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-128k-4.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-128k-4.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-128k-4.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-128k-4.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-4.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-4.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-255k-4.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-255k-4.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-255k-4.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-255k-4.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-4.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-4.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-5.json / ctx=32768 / C1: observed input outside exact-target tolerance
- decode-32k-5.json / ctx=32768 / C4: observed input outside exact-target tolerance
- decode-32k-5.json / ctx=32768 / C8: observed input outside exact-target tolerance
- decode-32k-5.json / ctx=32768 / C16: observed input outside exact-target tolerance
- decode-32k-5.json / ctx=32768 / C32: observed input outside exact-target tolerance
- decode-32k-5.json / ctx=32768 / C48: observed input outside exact-target tolerance
- decode-32k-5.json / ctx=32768 / C64: observed input outside exact-target tolerance
- decode-128k-5.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-128k-5.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-128k-5.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-128k-5.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-128k-5.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-5.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-5.json / ctx=121856 / C1: observed input outside exact-target tolerance
- decode-255k-5.json / ctx=121856 / C4: observed input outside exact-target tolerance
- decode-255k-5.json / ctx=121856 / C8: observed input outside exact-target tolerance
- decode-255k-5.json / ctx=121856 / C16: observed input outside exact-target tolerance
- decode-255k-5.json / ctx=121856 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-5.json / ctx=121856 / C48: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-255k-5.json / ctx=121856 / C64: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency

## 无效／缺失的 prefill 样本

- prefill-1.json / ctx=32768: observed input outside exact-target tolerance
- prefill-2.json / ctx=32768: observed input outside exact-target tolerance
- prefill-3.json / ctx=32768: observed input outside exact-target tolerance
- prefill-4.json / ctx=32768: observed input outside exact-target tolerance
- prefill-5.json / ctx=32768: observed input outside exact-target tolerance
