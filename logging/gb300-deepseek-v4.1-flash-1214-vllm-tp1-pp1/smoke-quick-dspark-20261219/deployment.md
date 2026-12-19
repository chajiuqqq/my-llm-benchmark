# 部署记录：DeepSeek-V4.1-Flash-1214 / vLLM 0.34.0 / GB300 TP1 PP1 / dspark / smoke-quick-dspark-20261219

**本轮服务启动失败，smoke / quick 均未执行。** 时间为脚本/命令现场采集。

## 测试时间

- 测试开始时间：`2026-12-19T10:20:40+08:00`（容器启动前采样时刻）
- 测试结束时间：`2026-12-19T10:31:59+08:00`（容器清理后采样时刻）
- 状态：`failed_startup`（exit=1，非 OOM）

## 失败原因

KV cache 分配阶段报错：

```
ValueError: To serve at least one request with the model's max seq len (1048576),
2.1 GiB KV cache is needed, which is larger than the available KV cache memory (1.79 GiB)
```

- 容器 `OOMKilled=false`，主机 `dmesg` 无 OOM 记录，属于 GPU 侧 KV 预算不足。
- 同配置 baseline 轮可用 KV 为 **10.86 GiB**（2,533,811 tokens），本轮仅 **1.79 GiB**，差约 9.07 GiB。
- 差额来源：DSpark 草稿权重 `mtp.0/1/2` 共 7.39 GiB（不在 `--cpu-offload-params` 覆盖范围内），
  加上 drafter 的激活与 cudagraph 占用。

## 部署方式

- `docker run`，`--network host`，容器 `ds41-flash-1214-gb300-tp1-dspark`，端口 8000
- 镜像：`ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（ID `sha256:359d3a453874e59e10d49767d9ba8a0be59f7cdc53c3204b29c84c71c7b6aaf2`）
- 基础镜像 `docker.1ms.run/vllm/vllm-openai:latest`，digest `sha256:20fdb089…`
- 补丁：vllm-project/vllm#61530（MXFP4 Engram 表）
- 启动脚本：`deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh`（`SPEC_TOKENS=2`，前缀缓存默认开启）

## 主机与硬件

- 主机名 `gb3admin`，aarch64
- 卡型 / 卡数：1 × NVIDIA GB300（256703 MiB），无 NVLink
- 驱动 `595.58.03`

## 权重与离线

- 权重路径 `/data/DeepSeek-V4.1-Flash-1214`，bind mount 只读，`HF_HUB_OFFLINE=1`
- Engram 表 FP8（config 未声明 `engram_embed_quant`，走 vLLM 默认 fp8 分支），专家 `expert_dtype=fp4`

## 关键启动参数（取自本轮 evidence/server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `1048576` |
| `max_num_seqs` | `None` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `None` |
| `kv_cache_dtype` | `fp8_ds_mla` |
| `speculative_config` | `{'method': 'dspark', 'num_speculative_tokens': 2}` |
| `cpu_offload_gb` | `160.0` |
| `engram_offload` | `('384016682', '256', '94.42')` |
| `total_cpu_offloaded_gib` | `162.42` |
| `available_kv_cache_gib` | `1.8` |
| `attention_backend` | `FLASHMLA_MEGA_ATTN_DSV41` |

## 服务就绪情况

- 启动到就绪：**未达成**；`/v1/models` 未通过、冒烟未执行、KV cache tokens 未分配
- 主机内存峰值：used 739 GiB / total 743 GiB，available 最低 4 GiB（pinned 内存占比高）

## 显存占用

见 `gpu-memory.log`（测试前 / 清理后两个时点；就绪与测试中时点因启动失败未产生）。

## 腾退与恢复

- 本轮开始时无容器运行，未做腾退。
- 失败后已 `docker stop` + `docker rm`，退出码均为 0，GPU 回收至 763 MiB，见 `maintenance.log`。

## 测试口径

- 计划模式：`smoke` → `quick`，`--rounds 3`，`max_tokens=512`，`--model-context-limit 1048576`
- **实际未执行**，无 `results/` 与 `results-quick/`。
