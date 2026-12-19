# 部署记录：DeepSeek-V4.1-Flash-1214 / vLLM 0.34.0 / GB300 TP1 PP1 / dspark / smoke-quick-dspark-128k-20261219

本文件由 `bench.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 测试开始时间：`2026-12-19T18:19:09+08:00`（脚本起跑）
- 测试结束时间：`2026-12-19T18:19:58+08:00`（本轮跑完）
- 状态：`complete`（exit=`0`，bench 客户端退出码 `0`）

## 部署方式

- `docker run`，`--network host`，容器 `ds41-flash-1214-gb300-tp1-dspark`，端口 8000
- 镜像：`ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（镜像 ID `sha256:359d3a453874e59e10d49767d9ba8a0be59f7cdc53c3204b29c84c71c7b6aaf2`）
- 基础镜像 `docker.1ms.run/vllm/vllm-openai:latest`（国内源，arm64），digest `sha256:20fdb089…`
- 补丁：vllm-project/vllm#61530（MXFP4 Engram 表），材料见 `deployment/ds41-flash-nvfp4-gb300-tp1-overlays/`
- 启动脚本：`deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh`

## 主机与硬件

- 主机名 `gb3admin`（`172.200.9.163`），aarch64
- 卡型 / 卡数：1 × `NVIDIA GB300`（`256703 MiB`）
- 驱动 `595.58.03`，无 NVLink

## 权重与离线

- 权重路径 `/data/DeepSeek-V4.1-Flash-1214`，bind mount 只读
- 仓库 `deepseek-ai/DeepSeek-V4.1-Flash-1214`，475.24 GiB / 48 分片
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`
- Engram 表为 FP8（config 未声明 `engram_embed_quant`，走 vLLM 默认 fp8 分支），专家 `expert_dtype=fp4`

## 关键启动参数（取自本轮 evidence/server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `131072` |
| `max_num_seqs` | `24` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.97` |
| `kv_cache_dtype` | `fp8_ds_mla` |
| `enable_prefix_caching` | `None` |
| `speculative_config` | `{'method': 'dspark', 'num_speculative_tokens': 2}` |
| `cpu_offload_gb` | `160.0` |
| `attention_backend` | `FLASHMLA_MEGA_ATTN_DSV41` |

- 推测解码：`dspark`，`num_speculative_tokens=2`（覆盖 checkpoint 默认草稿宽度 5）；`/metrics` 草稿计数已确认增长

## 服务就绪情况

- 启动到就绪耗时：`1032` 秒
- `/v1/models` 校验：通过（`max_model_len=131072`）
- 文本冒烟：通过，原始返回见 `evidence/smoke-text.json`
- KV cache tokens：`576538`

## 显存占用

完整 `nvidia-smi` 原始输出见 `gpu-memory.log`：服务就绪后（`18:19:09`，249292 MiB）、
测试进行中（`18:19:58`，249574 MiB）、测试结束且容器清理后（`18:38:12`，1285 MiB）。
本轮的 128k 容器由上一轮 `dspark-boundary-20261219` 启动（本 `bench.sh` 只校验就绪、
不启停容器），因此"服务启动前"时点见 `dspark-boundary-20261219/gpu-memory.log` 的
`before_attempt_131072`（`17:22:30`，13671 MiB）。优雅 `docker stop -t 30` 后 GPU 回收至 1285 MiB。

## 腾退与恢复

- 本轮开始时无容器运行、GPU 空闲，未停用或缩容任何 deployment / 版本。
- 容器由外层流程启动与清理，见 `maintenance.log`。

## 测试口径

- 模式：`smoke` → `quick`（`--mode` 分别执行），`--rounds 1`
- `max_tokens=512`；Quick 固定 C1，含 Prose / Code / Image / Agent
- `--model-context-limit 131072`，与实际部署一致；KV budget 取本轮启动日志实际值
- 结果目录：smoke `results/`，quick `results-quick/`
