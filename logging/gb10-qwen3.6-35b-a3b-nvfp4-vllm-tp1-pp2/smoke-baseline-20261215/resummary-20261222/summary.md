# Decode 上下文基准

Decode 与 TTFT 分别取各轮中位数，各自要求全部轮次有效。C1 不应用 95% 并发门槛。原始值见 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 3 | 110.33 | 0.00 | 1495.13 | 46.27 | 46.34 | 21.59 | 21.52 | 21.95 | — | — | ok |
| 0 | 0 | 2 | 3 | 111.00 | 0.00 | 1040.74 | 55.40 | 31.12 | 35.84 | 41.75 | 44.09 | — | — | ok |
| 0 | 0 | 4 | 3 | 109.00 | 0.00 | 722.53 | 96.02 | 23.98 | 41.71 | 41.72 | 42.41 | — | — | ok |
| 0 | 0 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 0 | 0 | 16 | 3 | 109.31 | 0.00 | 353.79 | 352.21 | 22.09 | 45.29 | 45.45 | 46.17 | — | — | ok |
| 0 | 0 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 1 | 3 | 4130.00 | 0.00 | 7850.79 | 44.83 | 47.58 | 21.04 | 21.13 | 21.69 | -3.1% | -2.5% | ok |
| 4k | 4096 | 2 | 3 | 4129.00 | 0.00 | 5934.12 | 45.84 | 23.37 | 42.80 | 42.96 | 43.42 | -17.2% | +19.4% | ok |
| 4k | 4096 | 4 | 3 | 4129.75 | 0.00 | 2865.83 | 86.82 | 22.19 | 45.14 | 44.36 | 47.27 | -9.6% | +8.2% | ok |
| 4k | 4096 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 16 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 4k | 4096 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 1 | 3 | 32800.00 | 0.00 | 10740.60 | 38.76 | 48.81 | 20.51 | 20.93 | 21.00 | -16.2% | -5.0% | ok |
| 32k | 32768 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 4 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 8 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 32k | 32768 | 16 | 3 | 32801.19 | 0.00 | 1394.24 | 179.62 | 7.65 | 137.05 | 138.06 | 173.79 | -49.0% | +202.6% | ok |
| 32k | 32768 | 32 | 3 | 32801.50 | 0.00 | 712.75 | 207.01 | 3.37 | 324.37 | 335.66 | 431.67 | — | — | ok |
| 128k | 131072 | 1 | 3 | 131105.00 | 0.00 | 7336.95 | 15.74 | 39.14 | 25.55 | 25.55 | 25.66 | -66.0% | +18.3% | ok |
| 128k | 131072 | 2 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |
| 128k | 131072 | 4 | 3 | 131105.50 | 0.00 | 2944.76 | 56.49 | 8.93 | 126.59 | 127.19 | 170.07 | -41.2% | +203.5% | ok |
| 128k | 131072 | 8 | 3 | 131104.50 | 0.00 | 1569.58 | 63.97 | 3.62 | 339.43 | 349.84 | 492.61 | — | — | ok |
| 128k | 131072 | 16 | 3 | 131105.25 | 0.00 | 793.04 | 69.18 | 1.34 | 945.85 | 1034.23 | 1309.94 | -80.4% | +1988.4% | ok |
| 128k | 131072 | 32 | 3 | — | — | — | — | — | — | — | — | — | — | INVALID |

## 首字延迟

TTFT 统计已生成 token 的请求，包含排队时间。Decode 未通过时，仅供观察，不能代表目标并发下的稳态表现。

| 场景 | 目标输入 | 并发 | 有效轮次 | TTFT p50 ms | TTFT 状态 | Decode 状态 |
|---|---:|---:|---:|---:|---|---|
| 0 | 0 | 1 | 3/3 | 73.62 | ok | ok |
| 0 | 0 | 2 | 3/3 | 106.68 | ok | ok |
| 0 | 0 | 4 | 3/3 | 150.95 | ok | ok |
| 0 | 0 | 8 | 3/3 | 196.45 | ok | INVALID |
| 0 | 0 | 16 | 3/3 | 307.69 | ok | ok |
| 0 | 0 | 32 | 3/3 | 559.58 | ok | INVALID |
| 4k | 4096 | 1 | 3/3 | 525.62 | ok | ok |
| 4k | 4096 | 2 | 3/3 | 762.64 | ok | ok |
| 4k | 4096 | 4 | 3/3 | 1440.82 | ok | ok |
| 4k | 4096 | 8 | 3/3 | 2089.64 | ok | INVALID |
| 4k | 4096 | 16 | 3/3 | 2769.58 | ok | INVALID |
| 4k | 4096 | 32 | 3/3 | 3315.92 | ok | INVALID |
| 32k | 32768 | 1 | 3/3 | 3054.02 | ok | ok |
| 32k | 32768 | 2 | 3/3 | 3403.36 | ok | INVALID |
| 32k | 32768 | 4 | 3/3 | 6916.74 | ok | INVALID |
| 32k | 32768 | 8 | 3/3 | 10101.23 | ok | INVALID |
| 32k | 32768 | 16 | 3/3 | 23604.82 | ok | ok |
| 32k | 32768 | 32 | 3/3 | 46064.16 | ok | ok |
| 128k | 131072 | 1 | 3/3 | 17868.81 | ok | ok |
| 128k | 131072 | 2 | 3/3 | 27355.96 | ok | INVALID |
| 128k | 131072 | 4 | 3/3 | 46446.00 | ok | ok |
| 128k | 131072 | 8 | 3/3 | 84640.77 | ok | ok |
| 128k | 131072 | 16 | 3/3 | 165990.47 | ok | ok |
| 128k | 131072 | 32 | 0/3 | — | 缺失或无效 | INVALID |

无效／缺失样本：

- baseline-1.json / ctx=0 / C8: capacity_limited=True; underfilled=True
- baseline-4k-1.json / ctx=4096 / C8: capacity_limited=True; underfilled=True
- baseline-4k-1.json / ctx=4096 / C16: capacity_limited=True; underfilled=True
- baseline-4k-1.json / ctx=4096 / C32: capacity_limited=True; underfilled=True
- baseline-32k-1.json / ctx=32768 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-1.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- baseline-128k-1.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-1.json / ctx=131072 / C32: num_errors=8; failure_reason=ReadTimeout; missing/nonpositive input_tokens; observed input outside exact-target tolerance; no generated requests; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- baseline-2.json / ctx=0 / C32: underfilled=True
- baseline-4k-2.json / ctx=4096 / C8: capacity_limited=True
- baseline-4k-2.json / ctx=4096 / C16: capacity_limited=True; underfilled=True
- baseline-4k-2.json / ctx=4096 / C32: capacity_limited=True; underfilled=True
- baseline-32k-2.json / ctx=32768 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-2.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- baseline-128k-2.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-2.json / ctx=131072 / C32: num_errors=8; failure_reason=ReadTimeout; missing/nonpositive input_tokens; observed input outside exact-target tolerance; no generated requests; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive effective_concurrency; effective concurrency <95% of target
- baseline-4k-3.json / ctx=4096 / C8: capacity_limited=True
- baseline-4k-3.json / ctx=4096 / C16: capacity_limited=True; underfilled=True
- baseline-4k-3.json / ctx=4096 / C32: capacity_limited=True; underfilled=True
- baseline-32k-3.json / ctx=32768 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C4: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-32k-3.json / ctx=32768 / C8: capacity_limited=True; underfilled=True
- baseline-128k-3.json / ctx=131072 / C2: capacity_limited=True; underfilled=True; effective concurrency <95% of target
- baseline-128k-3.json / ctx=131072 / C32: num_errors=8; failure_reason=ReadTimeout; missing/nonpositive input_tokens; observed input outside exact-target tolerance; no generated requests; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive effective_concurrency; effective concurrency <95% of target
