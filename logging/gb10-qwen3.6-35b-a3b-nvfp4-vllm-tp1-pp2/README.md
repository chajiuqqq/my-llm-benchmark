# gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2

Qwen3.6-35B-A3B-NVFP4（ModelScope `nv-community` checkpoint）在两台 NVIDIA DGX Spark
（spark-b4fd + spark-189a，k3s + LeaderWorkerSet）上的 vLLM 0.34.0 **TP1 / PP2** 冒烟与 Quick 实测。

| 项 | 值 |
|---|---|
| 模型 | `Qwen3.6-35B-A3B-NVFP4`，Leader `/opt/models/…`、Worker `/home/devv/models/…`，均只读挂到 `/model` |
| 引擎 | vLLM 0.34.0（`vllm/vllm-openai:latest`，imageID `sha256:32e2f311…`），TP1 / PP2，关闭前缀缓存，`enforce-eager` |
| 硬件 | spark-b4fd `10.10.20.56`（驱动 580.178.04）+ spark-189a `10.10.20.79`（驱动 580.196.07），各 1 × GB10，2 × RoCE v2，无 NVLink |
| 上下文 | `max_model_len=8192`，`max_num_seqs=2`，`max_num_batched_tokens=8192`，`gpu_memory_utilization=0.55`，`kv_cache_dtype=auto` |
| 工具调用 | `--enable-auto-tool-choice --tool-call-parser qwen3_xml` |
| 部署清单 | [`deployment/spark-lws/vllm-lws.yaml`](../../deployment/spark-lws/vllm-lws.yaml)（集群配置见根 `README.md` 的「双机 Spark 集群配置」） |

## 轮次

| 轮次 | 范围 | 状态 |
|---|---|---|
| [`smoke-quick-20261215c/`](smoke-quick-20261215c/) | smoke + Quick（3 轮，C1） | **完成**：`work_exit=0`，smoke 3/3、Quick 30/30 格 ok，清理与恢复均成功 |
| [`failed-quick-not-run-20261215T033633/`](failed-quick-not-run-20261215T033633/) | 重新部署后的首轮 | smoke 3/3 通过，quick 未运行（脚本在 `set -e` 下被编排器非零退出码提前终止） |
| [`smoke-quick-20261215/`](smoke-quick-20261215/) | 首次尝试（人工部署的服务） | smoke 失败：tool 返回 HTTP 400、arithmetic 未答出 391；quick 未运行 |
| `failed-preflight-20261215T023213/` | 脚本 preflight | `kubectl` 警告混入 JSON，解析失败 |
| `failed-sync-20261215T023514/` | 脚本同步客户端 | 公共流程路径少算一层 |
| `failed-hashcheck-20261215T023606/` | 脚本哈希校验 | 远端校验目录少一层 |

每个目录都有 `EXECUTION-NOTE.md`（或 `deployment.md`）说明原因，原始产物均未修改。

## smoke + Quick 结论（`smoke-quick-20261215c`）

- **smoke 3/3 通过**：text（`OK`，2 tokens）、arithmetic（含 `391`）、tool（返回 1 个 `get_weather` 工具调用）。
- **Quick 3 轮 × 10 格全部 ok**，无退化、无空回答，缓存命中为 0；四个 Agent 场景工具调用率 100%。

| Workload | Decode tok/s（3 轮中位数） | TTFT ms | 输入 tokens | 输出 tokens | Prefill tok/s |
|---|---:|---:|---:|---:|---:|
| prose_t0 | 47.04 | 70.10 | 41 | 512 | 584.88 |
| prose_t1 | 45.43 | 56.87 | 41 | 512 | 720.99 |
| code_t0 | 47.12 | 57.42 | 51 | 512 | 888.21 |
| code_t1 | 44.95 | 57.26 | 51 | 512 | 890.61 |
| image_t0 | 45.82 | 110.70 | 293 | 512 | 2646.74 |
| image_t1 | 45.57 | 111.12 | 293 | 512 | 2636.72 |
| agent_retry_bug | 44.76 | 307.01 | 1351 | 287 | 4400.15 |
| agent_kv_allocator | 46.43 | 323.10 | 1319 | 632 | 4075.98 |
| agent_sql_migration | 46.99 | 306.89 | 1342 | 643 | 4370.15 |
| agent_cuda_align | 45.82 | 321.87 | 1353 | 314 | 4194.87 |

完整表格见 [`smoke-quick-20261215c/remote-run/results-quick/summary.md`](smoke-quick-20261215c/remote-run/results-quick/summary.md)，
逐轮原始返回见同目录 `quick-{1,2,3}.json`，逐格样本见 `samples.csv`。

## 口径与限制

- **Quick 是有限请求的 C1 结果**（每轮 10 个任务、每任务 2 次或 8 次请求），不是 30 秒稳态窗口，
  不能与 baseline / peak 的合计 TPS 横比。
- **本轮未跑 baseline / peak**：服务 `max_model_len=8192`、`max_num_seqs=2`，
  默认 baseline 矩阵（0/4K/32K/128K × C1–C32）无法在该配置下成立。要跑需先改清单的上下文与槽位。
- **smoke 编排器退出码为 1 属正常**：smoke 无 decode 格子，`summarize.py` 以
  `no decode results found` 退出；smoke 判定取 `smoke.json` 的 `status`（本轮为 `ok`）。
- **arithmetic 项 `finish_reason=length`**：smoke 算术项固定 256 tokens 预算、开启 thinking，
  本轮 thinking 段占满预算后被截断，回答里出现了 `391` 但最终答案未完整输出。
  同服务复测（seed 0/1）256 tokens 可在 218–248 tokens 处 `stop`，说明 256 处在边界上；
  更早的 32 tokens 预算必然失败（见 `smoke-quick-20261215/`）。预算依据记录在 `benchmark/README.md`。
- **两台节点驱动版本不同**（580.178.04 vs 580.196.07），跨节点数据不能归因给单一变量。
- GB10 为统一内存，`nvidia-smi` 的显存总量/占用返回 N/A，每份采样同时记录 `free -g`。
- 与 [`gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md)
  （单机 TP1/PP1、MTP3、262144 上下文）**不能直接同口径对比**：并行方式、上下文、槽位、
  推测解码均不同。本记录只作为该 checkpoint 在双机 PP2 上的独立实测。

## 未做的事

- 未更新站点与 `reports/` 跨记录汇总。
