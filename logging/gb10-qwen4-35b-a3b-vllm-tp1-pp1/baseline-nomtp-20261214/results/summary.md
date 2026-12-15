# Decode 上下文基准

每格为各轮统计值的中位数；任一轮无效则整格标记 INVALID，原始值保留在 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 4 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 8 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 32 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 1 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 4 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 8 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 32 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 32 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 1 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 8 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 16 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 32 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 1 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 2 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 4 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 8 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 16 | 3 | — | — | — | — | — | — | — | — | INVALID |
| 256k | 260608 | 32 | 3 | — | — | — | — | — | — | — | — | INVALID |

256K 为总上下文上限场景，已为输出预留空间；输入目标为 260608 tokens，不是完整 262144-token 输入。实际输入见表中 usage 统计。

无效／缺失样本：

- decode-1.json / ctx=0 / C4: underfilled=True
- decode-4k-1.json / ctx=4096 / C2: underfilled=True
- decode-4k-1.json / ctx=4096 / C4: underfilled=True
- decode-4k-1.json / ctx=4096 / C8: underfilled=True
- decode-32k-1.json / ctx=32768 / C8: underfilled=True
- decode-128k-1.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-1.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=260608 / C4: underfilled=True
- decode-256k-1.json / ctx=260608 / C8: underfilled=True
- decode-256k-1.json / ctx=260608 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-1.json / ctx=260608 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-2.json / ctx=4096 / C4: underfilled=True
- decode-4k-2.json / ctx=4096 / C8: capacity_limited=True; underfilled=True
- decode-32k-2.json / ctx=32768 / C4: underfilled=True
- decode-32k-2.json / ctx=32768 / C8: underfilled=True
- decode-128k-2.json / ctx=131072 / C4: underfilled=True
- decode-128k-2.json / ctx=131072 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-2.json / ctx=131072 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=260608 / C4: underfilled=True
- decode-256k-2.json / ctx=260608 / C8: underfilled=True
- decode-256k-2.json / ctx=260608 / C16: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-2.json / ctx=260608 / C32: missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C1: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C2: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C4: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C8: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C16: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-3.json / ctx=0 / C32: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-3.json / ctx=4096 / C1: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-4k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-3.json / ctx=4096 / C2: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-4k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-3.json / ctx=4096 / C4: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-4k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-3.json / ctx=4096 / C8: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-4k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-3.json / ctx=4096 / C16: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-4k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-4k-3.json / ctx=4096 / C32: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-4k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C1: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-32k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C2: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-32k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C4: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-32k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C8: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-32k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C16: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-32k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-32k-3.json / ctx=32768 / C32: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-32k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C1: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-128k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C2: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-128k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C4: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-128k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C8: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-128k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C16: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-128k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-128k-3.json / ctx=131072 / C32: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-128k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260608 / C1: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-256k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260608 / C2: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-256k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260608 / C4: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-256k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260608 / C8: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-256k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260608 / C16: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-256k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency
- decode-256k-3.json / ctx=260608 / C32: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/decode-256k-3.json'; missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency

## 无效／缺失的 prefill 样本

- prefill-3.json: [Errno 2] No such file or directory: 'logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results/prefill-3.json'
