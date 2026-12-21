# batched-tokens-32768-20261216 执行说明

本轮只验证一件事：**把 `--max-num-batched-tokens` 从 8192 调到 32768，并把客户端读超时从
600 秒放宽到 800 秒，128K × C32 能否跑完，以及收益有多大。**

对照轮：`../smoke-baseline-20261215/`（同一部署、同一清单，唯一差别是 batched tokens 8192）。

## 变更

| 项 | 上一轮 | 本轮 |
|---|---|---|
| `--max-num-batched-tokens` | 8192 | **32768** |
| 客户端读超时 | 600 s（`httpx.Timeout` 硬编码） | **800 s**（`--request-timeout 800` → `--stream-read-timeout-seconds`） |
| 清单 | `deployment/spark-lws/vllm-lws-matrix.yaml` | `deployment/spark-lws/vllm-lws-matrix-bt32768.yaml` |
| 范围 | 3 轮 × 4 上下文 × 6 并发 | **1 轮 × 128K × C32** |

客户端超时的参数化改动落在 `benchmark/llm_decode_bench.py`（新增
`--stream-read-timeout-seconds`，默认 600 保持原口径）与 `benchmark/run.py`
（把既有的 `--request-timeout` 透传给 decode 客户端；此前该参数只作用于 smoke / quick）。
`python3 -m unittest discover -s benchmark -p 'test_*.py'` 11/11 通过。

## 结果

- smoke 3/3 通过；`baseline-128k.json` 单格 **状态 ok**，`num_errors=0`，
  `avg_running_reqs=32`、`avg_queue_reqs=0`、`max_running_reqs=32`、`underfilled=false`。
- 这是该记录里 128K × C32 第一次拿到有效数据：上一轮三轮全部 INVALID
  （`aggregate_tps=-4`、`num_errors=8`、`measurement_seconds=0`）。
- 合计 TPS 74.23 tok/s，单请求 0.46 tok/s，TPOT avg 3179 ms；输入 131,104.81 tokens，缓存命中 0。
- KV cache 4,673,856 tokens（上一轮 4,962,144），`Maximum concurrency for 135,168 tokens: 34.58x`，
  仍高于 128K × C32 需要的 4.21M，**不是容量受限**。

## 收益有限：实测口径

准入阶段以 `server.log` 的 `Running` / `Waiting` 采样为准（10 秒一个窗口）。

| 指标 | 8192 | 32768 | 变化 |
|---|---:|---:|---|
| 32 流全部准入 | 未达成（24 个后被超时杀掉） | **640 s 达成** | — |
| 准入节奏 | 26.1 s/请求 | **20.6 s/请求** | −21% |
| 准入期 KV 增长中位数 | 5,458 tok/s | **6,076 tok/s** | +11% |
| 准入期 KV 增长 p90 | 7,443 tok/s | 9,348 tok/s | +26% |

**结论：调大 batched tokens 的收益是真实的但有限——准入提速约 21%，prefill 吞吐提升约 11%，
而不是此前按线性外推估计的 +50%。** 原因在 KV 增长曲线上：32768 下 prefill 吞吐在
running 1→32 的全程基本保持 5,700–6,500 tok/s，没有随 resident KV 增长而明显衰减，
而 8192 下从 8,270 一路掉到 4,433 tok/s。也就是说 batched tokens 消除的是
**decode 抢占 prefill 步长**造成的衰减，但**每 token 的 prefill 算力上限**并没有变，
准入仍然要 640 秒才放完 32 个流。

因此“128K × C32 失败”的两个原因是独立的：

1. 客户端 600 秒读超时 —— 本轮放宽到 800 秒后，TTFT 超过 600 秒的 4 个流
   （614.7 / 636.6 / 658.6 / 679.2 s）得以保留，这一条**已经解决**；
2. 准入本身太慢（8192 下 600 秒只放到 24 个）—— 32768 只把它压到 640 秒放完 32 个，
   提速有限，**未解决**。

## 口径说明与限制

- 单轮、单格数据，不参与跨记录中位数；`rounds=1` 时 `summarize.py` 的分位数即该轮值。
- `work_exit=1` 来自 smoke 编排器（smoke 无 decode 格，`summarize.py` 以
  `no decode results found` 退出），smoke 判定取 `smoke.json` 的 `status=ok`；
  `deployment.json` 的 `status` 因此为 `incomplete`，但 baseline 格本身有效。
- 准入节奏由 10 秒窗口的 `Running` 采样反推，分辨率 ±10 秒。
- 两台节点驱动版本不同（580.178.04 vs 580.196.07），跨节点数据不能归因给单一变量。
- 本轮 KV 池比上一轮小 5.8%（32768 的激活值占用更多显存），两轮 KV 绝对值不可直接相减。
