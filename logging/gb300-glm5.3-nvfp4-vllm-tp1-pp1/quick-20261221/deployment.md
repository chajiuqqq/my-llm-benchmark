# 部署记录：GLM-5.3-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / smoke-quick / quick-20261221

本文件由 `bench.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 测试开始时间：`2026-12-21T18:18:57+08:00`（脚本起跑）
- 测试结束时间：`2026-12-21T18:30:19+08:00`（本轮跑完）
- 状态：`incomplete`（exit=`1`，bench 客户端退出码 `1`）

## 部署方式

- `docker run`，`--network host`，容器 `glm53-nvfp4-gb300-tp1`，端口 8000
- 镜像：`docker.1ms.run/vllm/vllm-openai:latest`（镜像 ID `sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1`）
- 基础镜像 `docker.1ms.run/vllm/vllm-openai:latest`（国内源，arm64），digest `sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1`
- 引擎：vLLM 0.34.0，`GlmMoeDsaForCausalLM` 已注册（`vllm.models.deepseek_v32`）
- 启动脚本：`deployment/glm53-nvfp4-gb300-tp1-start.sh`

## 主机与硬件

- 主机名 `gb3admin`（`172.200.9.163`），aarch64
- 卡型 / 卡数：1 × `NVIDIA GB300`（`256703 MiB`）
- 驱动 `595.58.03`，无 NVLink；Grace-Blackwell，CPU-GPU 为 NVLink-C2C

## 权重与离线

- 权重路径 `/data/GLM-5.3-NVFP4`，bind mount 只读
- 仓库 `nvidia/GLM-5.3-NVFP4`，432.3 GiB / 50 分片，架构 `GlmMoeDsaForCausalLM`
- ModelOpt 混合量化：FP8 dense（layer 0-2 + gate_up_proj）+ NVFP4 路由专家（group_size 16）
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`；KV cache `fp8_e4m3`

## 关键启动参数（取自本轮 evidence/server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `131072` |
| `max_num_seqs` | `16` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.88` |
| `cpu_offload_gb` | `245.0` |
| `offload_backend` | `uva` |
| `kv_cache_dtype` | `fp8_e4m3` |
| `enable_prefix_caching` | `False` |
| `attention_backend` | `FLASHINFER_MLA_SPARSE` |
| `moe_backend` | `flashinfer_trtllm` |

- 推测解码：**未启用**（单卡 TP1，社区 DFlash2 配方需要 PP2 双机）

## 服务就绪情况

- 启动到就绪耗时：`3344` 秒
- `/v1/models` 校验：通过（`max_model_len=131072`）
- 文本冒烟：通过，原始返回见 `evidence/smoke-text.json`
- KV cache tokens：`180032`
- smoke 门禁：smoke 门禁未通过（status=failed），按 ALLOW_QUICK_WITHOUT_SMOKE=1 继续执行 quick

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`
（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。

## 腾退与恢复

- 本轮开始时无容器运行、GPU 空闲，未停用或缩容任何 deployment / 版本。
- 容器由外层流程启动与清理，见 `maintenance.log`。

## 测试口径

- 模式：`smoke` → `quick`（`--mode` 分别执行），`--rounds 3`
- `max_tokens=512`；Quick 固定 C1，含 Prose / Code / Image / Agent
- `--model-context-limit 131072`，与实际部署一致；KV budget 取本轮启动日志实际值
- 结果目录：smoke `results/`，quick `results-quick/`

## 手写补充（本轮实测后补记）

上面「腾退与恢复」里的「本轮开始时无容器运行、GPU 空闲」是脚本模板的固定文案，
与本轮事实不符，订正如下：本轮开始时服务容器 `glm53-nvfp4-gb300-tp1` **已在运行**
（由 `deployment/glm53-nvfp4-gb300-tp1-start.sh` 于 17:17 启动），因此
`gpu-memory.log` 的 `before_test` 时点记录的是服务占用 216346 MiB，而非空闲值。
未停用或缩容任何其他 deployment。腾退与清理的实际情况见 `maintenance.log`。

## 本轮结果口径

- smoke 门禁未通过（`results/smoke.json` 的 `status=failed`）：`text` 用例的 8-token
  预算被推理段占满（GLM-5.3 的 chat template 只接受 `reasoning_effort` 的 `low`/`high`，
  其余取值回落为 `max`），`tool` 用例模型直接发出 `tool_call`、无正文与推理文本故判空。
  两项均为 checkpoint 语义，不是部署故障：`arithmetic` 通过，工具调用参数正确。
- quick 按 `ALLOW_QUICK_WITHOUT_SMOKE=1` 执行 3 轮。文本与 Agent 共 8 格三轮全部 `ok`；
  `image_t0` / `image_t1` 三轮均 `HTTP 400`（`GLM-5.3-NVFP4 is not a multimodal model`，
  该 checkpoint 无视觉塔）。
- 公共流程 `benchmark/summarize.py` 按「任一轮无效则整格 INVALID」处理，
  image 格子失败使整轮 `status=failed`，因此汇总表中所有格子标记为 INVALID；
  原始有效数据保留在 `results-quick/quick-*.json`。本轮未修改公共流程去掩盖该状态。
