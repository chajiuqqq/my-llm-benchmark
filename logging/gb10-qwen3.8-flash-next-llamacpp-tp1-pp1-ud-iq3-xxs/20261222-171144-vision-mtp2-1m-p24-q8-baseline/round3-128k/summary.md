# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 128k | 131072 | 1 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 2 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 1 | — | — | — | — | — | — | — | — | — | — | INVALID |

无效／缺失样本：

- baseline-128k.json / ctx=131072 / C1: [Errno 2] No such file or directory: '/home/devv/qwen38-nomtp/bench-baseline-1797930665784/20261222-171144-vision-mtp2-1m-p24-q8-baseline/round3-128k/baseline-128k.json'; missing cell; Benchmark exited with code 1; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k.json / ctx=131072 / C2: [Errno 2] No such file or directory: '/home/devv/qwen38-nomtp/bench-baseline-1797930665784/20261222-171144-vision-mtp2-1m-p24-q8-baseline/round3-128k/baseline-128k.json'; missing cell; Benchmark exited with code 1; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- baseline-128k.json / ctx=131072 / C4: [Errno 2] No such file or directory: '/home/devv/qwen38-nomtp/bench-baseline-1797930665784/20261222-171144-vision-mtp2-1m-p24-q8-baseline/round3-128k/baseline-128k.json'; missing cell; Benchmark exited with code 1; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
