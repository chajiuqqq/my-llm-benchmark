# Decode 上下文基准

Decode 与 TTFT 分别取各轮中位数，各自要求全部轮次有效。C1 不应用 95% 并发门槛。原始值见 samples.csv。
TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。
Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。
TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。

| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 128k | 131072 | 32 | 1 | 131104.81 | 0.00 | 379.99 | 74.23 | 0.46 | 3179.41 | 3429.17 | 4742.47 | — | — | ok |

## 首字延迟

TTFT 统计已生成 token 的请求，包含排队时间。Decode 未通过时，仅供观察，不能代表目标并发下的稳态表现。

| 场景 | 目标输入 | 并发 | 有效轮次 | TTFT p50 ms | TTFT 状态 | Decode 状态 |
|---|---:|---:|---:|---:|---|---|
| 128k | 131072 | 32 | 1/1 | 345346.58 | ok | ok |
