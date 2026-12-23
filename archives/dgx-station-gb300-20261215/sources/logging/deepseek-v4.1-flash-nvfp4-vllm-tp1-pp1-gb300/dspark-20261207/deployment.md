# 部署记录：DeepSeek-V4.1-Flash-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / DSpark 推测解码 dspark-20261207

补充测试 DSpark 推测解码在 `num_speculative_tokens` = 2 / 4 / 6 下、ctx=0、
并发 1 / 8 / 24 的 decode 性能。三组各 5 轮、每组 15 行样本，**全部 ok**，
无 INVALID、无 KV 预算跳过、无缺失。baseline（无推测解码）复用 `full-20261205` 的 ctx=0 数据。

## 时间

| 项 | 值 |
|---|---|
| 测试开始时间 | 2026-12-07T15:26:29+08:00 |
| 测试结束时间 | 2026-12-07T17:40:11+08:00 |
| DSpark=2 服务就绪 | 2026-12-07T15:44+08:00 |
| DSpark=4 服务就绪 | 2026-12-07T16:36+08:00 |
| DSpark=6 服务就绪 | 2026-12-07T17:15+08:00 |

## 部署方式

| 项 | 值 |
|---|---|
| 方式 | `docker run`，`--network host` |
| 容器名 | `ds41-flash-nvfp4-gb300-tp1-dspark`（三组共用同名，逐组重建） |
| 镜像 | `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（与 `full-20261205` 相同） |
| 基础镜像 | `docker.1ms.run/vllm/vllm-openai:latest`，digest `sha256:20fdb089…` |
| 端口 | 8000 |
| 启动脚本 | `deployment/ds41-flash-nvfp4-gb300-tp1-dspark-start.sh`（`SPEC_TOKENS` 传 2/4/6） |

## 主机与硬件

`gb3admin`（aarch64），1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，无 NVLink。

## 权重与离线

`/data/DeepSeek-V4.1-Flash-NVFP4`，bind mount 只读，`HF_HUB_OFFLINE=1`、
`TRANSFORMERS_OFFLINE=1`。DSpark 草稿权重内置于该 checkpoint（`mtp.0/1/2`），
无需独立草稿模型，日志确认 `DSpark draft model loaded: 99 params`。

## 关键启动参数

与 `full-20261205` 完全一致，仅增加推测解码：

| 项 | 值 |
|---|---|
| TP / PP / DP | 1 / 1 / 1 |
| 上下文上限 | `max_model_len=1048576` |
| 槽位 | `max_num_seqs=24` |
| batched tokens | `max_num_batched_tokens=8192` |
| 显存利用率 | `gpu_memory_utilization=0.97` |
| KV dtype | `fp8_ds_mla` |
| 注意力后端 | `FLASHMLA_MEGA_ATTN_DSV41` |
| 权重 offload | UVA 140 GB + Engram CPU offload |
| **推测解码** | `{"method":"dspark","num_speculative_tokens":N}`，N = 2 / 4 / 6 |

**口径说明**：该 checkpoint 的 `dspark_block_size=5` 是默认草稿宽度；本次 2 / 4 / 6
是**显式覆盖**该默认值，不是 checkpoint 原生档位。启动日志 `num_spec_tokens=N` 与
`/metrics` 的 `spec_decode_num_draft_tokens_total=N` 均已逐组确认生效。

## 服务就绪情况

| 项 | 值 |
|---|---|
| `/v1/models` | 通过，`max_model_len=1048576` |
| 文本冒烟 | 通过，`17*19` → `323`（三组均通过） |
| 推测解码生效 | 通过，`spec_decode_num_draft_tokens_total` = 2 / 4 / 6 |
| KV cache tokens | 2 → 31,146,007；4 → 31,246,461；6 → 29,449,238 |

## 显存占用（原始输出见 `gpu-memory.log`）

每个配置均采样「服务就绪后」与「容器清理后」两个时点。三组清理后均回落到约 13–18 GiB
（残留为其他进程占用，非本轮服务）。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 腾退对象 | **无**。本轮开始时 `nim-qwen38` 已不在运行，GPU0 空闲 |
| 清理 | 三组 DSpark 容器均 `docker stop` + `docker rm`，exit=0 |
| 日志 | `maintenance.log` |

## 测试口径

- 客户端 `benchmark/llm_decode_bench.py` v0.7.9，编排 `benchmark/run.py`。
- 参数：`--contexts 0 --concurrency 1,8,24 --rounds 5`，15 s 预热、30 s 稳态、
  `max_tokens=8192`、`temperature=1`、respect EOS、exact 校准。
- KV budget 取各组启动日志的实际值（见上）。
- 每组另含 8k 冷 prefill（按流程默认），本次只分析 decode 性能。

## 结果（5 轮中位数）

合计输出 TPS（`aggregate_tps`）：

| 配置 | C1 | C8 | C24 |
|---|---:|---:|---:|
| baseline（无推测） | 82.82 | 190.25 | 286.25 |
| **MTP=2** | **93.43** | **192.74** | **307.38** |
| MTP=4 | 81.71 | 168.05 | 267.71 |
| MTP=6 | 69.98 | 140.73 | 224.96 |

相对 baseline 变化：

| 配置 | C1 | C8 | C24 |
|---|---:|---:|---:|
| MTP=2 | **+12.8%** | +1.3% | **+7.4%** |
| MTP=4 | −1.3% | −11.7% | −6.5% |
| MTP=6 | −15.5% | −26.0% | −21.4% |

单请求 TPS（`output_tps_per_user_avg`）：

| 配置 | C1 | C8 | C24 |
|---|---:|---:|---:|
| baseline | 83.06 | 24.41 | 12.66 |
| MTP=2 | 93.55 | 25.11 | 13.84 |
| MTP=4 | 82.27 | 21.99 | 12.19 |
| MTP=6 | 70.21 | 19.05 | 10.39 |

推测解码执行指标：

| 配置 | C | accepted length | steps/s |
|---|---:|---:|---:|
| MTP=2 | 1 / 8 / 24 | 1.983 / 1.934 / 1.931 | 47.12 / 100.00 / 158.79 |
| MTP=4 | 1 / 8 / 24 | 2.278 / 2.211 / 2.188 | 35.78 / 75.37 / 120.94 |
| MTP=6 | 1 / 8 / 24 | 2.330 / 2.263 / 2.261 | 30.01 / 62.14 / 99.65 |

## 结论

**只有 MTP=2 有正收益，MTP=4 与 MTP=6 反而比不开推测解码更慢。**

原因是草稿变宽后每步验证成本上升，而 accepted length 几乎不涨：2→4→6 时
accepted length 仅从 1.98 升到 2.28、2.33（约 +15% / +18%），但 steps/s 从 47.1
掉到 35.8、30.0（C1，−24% / −36%）。收益被验证开销吃掉。

C8 是 MTP=2 收益最薄的档位（+1.3%），C1 收益最大（+12.8%），符合低并发下
推测解码更划算的规律。

## 数据有效性

三组 `samples.csv` 各 15 行、全部 `ok`；`manifest.json` 各 10 个 job 退出码全 0，
无 `kv_budget_exceeded`、无 missing。原始数据见 `results-mtp2/`、`results-mtp4/`、
`results-mtp6/`，逐组汇总见 `summary-mtp2.txt` 等，服务日志见
`evidence/server-mtp2.log`、`server-mtp4.log`、`server-mtp6.log`。
