# 部署记录：DeepSeek-V4.1-Flash TP8 / RTX PRO 5000 / bench-oneshot-ab-20261013/on

**轮次说明**：oneshot A/B：on（阈值 98304）——A/B 对照 on 组。

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 脚本起跑时刻 | **缺失**（脚本未记录，无 `finished` 文件） | — |
| 首个结果文件时间戳 | 2026-10-13T09:35:49.794674 | `decode-1.json` `metadata.timestamp` |
| 最后结果文件时间戳 | 2026-10-13T09:45:32.866405 | `decode-5.json` `metadata.timestamp` |
| manifest 创建时刻 | **缺失**（无 `manifest.json`） | — |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |
| `server.log` 首条 / 末条 | 10-13 09:26:07 / 10-13 09:32:06（容器内时钟，无时区） | `server.log` |

说明：`server.log` 仅覆盖**启动阶段**：10-13 09:26:07 → 10-13 09:32:06，末行为 `Application startup complete`，**不含压测期日志**。 结果文件 `metadata.timestamp` **不带时区后缀**；本轮无带时区的时间证据，**具体时区无法确定**。

时间跨度（按结果文件时间戳，**不含**部署与启动耗时）：2026-10-13T09:35:49.794674 → 2026-10-13T09:45:32.866405。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | docker compose（远端 `/home/devv/ds41-flash-tp8/compose.yaml`） | `../../README.md` |
| 容器名 | `ds41-flash-tp8` | `../../README.md`；`manifest.json` job 命令 `docker exec ds41-flash-tp8` |
| 镜像 ID | `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e` | `container.json` |
| 容器启动时刻 | 2026-10-13T09:25:48.661886198Z | `container.json` `state.StartedAt` |
| 重启次数 | 0 | `container.json` |
| 容器状态 | running，OOMKilled=False | `container.json` |
| 启动命令 | `--checkpoint original --engram-table-memory ram --mode dspark --draft-tokens 7 --adaptive-verification=true --adaptive-verification-cost-scale 0.5` | `container.json` |
| 关键环境变量 | `PROFILE=ds41-flash`；`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=98304`；`MAX_NUM_SEQS=32`；`MODEL=/models/DeepSeek-V4.1-Flash`；`GPU_MEMORY_UTILIZATION=0.95`；`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=98304`；`B12X_AUTOTUNE=1`；`SERVED_MODEL_NAME=DeepSeek-V4.1-Flash`；`HARDWARE_PROFILE=rtx-pro-6000-pcie`；`TP=8`；`MAX_MODEL_LEN=131072`；`MAX_NUM_BATCHED_TOKENS=4096` | `container.json` |
| API base | `http://127.0.0.1:8000`（loopback 客户端） | `manifest.json` / 结果 JSON `metadata.server` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `aiserver-test` `100.91.163.25` | `../../README.md` |
| 卡型与数量 | 8 x NVIDIA RTX PRO 5000 72GB Blackwell | `../../README.md`；`gpu.csv` / `server-env.txt` 的 `name` 列 |
| 驱动版本 | 595.99.02 | `../../README.md`；nvfp4 同机 `ready-gpu.csv` `driver_version` 列 |
| 每卡总显存 | 71.12 GiB | `server.log` `Free memory on device (69.45/71.12 GiB)` |

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data/DeepSeek-V4.1-Flash` | `../../README.md`；`compose-resolved.yaml` |
| 容器内挂载 | `/models/DeepSeek-V4.1-Flash`，只读 | 同上 |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `compose-resolved.yaml` / `server-env.txt` |
| runtime 缓存卷 | `ds41-flash-tp8-runtime` → `/cache` | `compose-resolved.yaml` / `../../README.md` |

## 关键启动参数

取自本轮 `server.log` 的 `non-default args`：

| 参数 | 值 |
|---|---|
| `model` | /models/DeepSeek-V4.1-Flash |
| `dtype` | bfloat16 |
| `max_model_len` | 131072 |
| `tensor_parallel_size` | 8 |
| `max_num_seqs` | 32 |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | 0.95 |
| `kv_cache_dtype` | fp8 |
| `attention_backend` | B12X |
| `moe_backend` | b12x |
| `linear_backend` | b12x |
| `block_size` | 256 |
| `swa_block_size` | 128 |
| `max_cudagraph_capture_size` | 128 |
| `prefill_compute_share` | 0.4 |
| `load_format` | instanttensor |
| `safetensors_load_strategy` | lazy |
| `tokenizer_mode` | deepseek_v41 |
| `reasoning_parser` | deepseek_v41 |
| `tool_call_parser` | deepseek_v41 |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，本轮未显式设置） |
| `speculative_config` | `{'method': 'dspark', 'attention_backend': 'B12X', 'draft_sample_method': 'probabilistic', 'rejection_sample_method': 'standard', 'num_speculative_tokens': 7, 'draft_tensor_parallel_size': 8, 'enable_adaptive_verification': True, 'adaptive_verification_cost_scale': 0.5}` |
| `engram_config` | `EngramConfig(cpu_offload=False, embedding_across_dp=False, dp_shared_memory=False, table_memory='ram', disk_resident_scales=False, projection_tp=False)` |

本轮 oneshot 阈值（脚本/override 侧）：`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=98304`、`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=98304`。
`server.log` 确认生效：`(algorithm=oneshot, one-shot max=98304, fused max=98304, two-shot bf16 max=off, DMA min=6291456)`。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | 246.46 s | `server.log` |
| GPU KV cache | **5,255,001 tokens**；131,072 tokens/请求时最大并发 **40.09x** | `server.log` |
| 每卡可用 KV 显存 | 12.81 GiB | `server.log` |
| 权重+非 torch 占用 | 52.16 GiB/卡 | `server.log` |
| 峰值激活 / CUDA graph | 0.83 GiB / 1.92–1.95 GiB | `server.log` |
| 每卡启动时可用显存 | 69.45–69.45 / 71.12 GiB | `server.log` |
| Engram 主机内存映射 | 188.83 GiB packed tables across TP8, 1476.44 GiB available, 4 GiB reserve | `server.log` |
| PCIe all-reduce | `(algorithm=oneshot, one-shot max=98304, fused max=98304, two-shot bf16 max=off, DMA min=6291456)` | `server.log` |
| 冒烟 | 通过（`/health 200`、`/v1/models 200`、两条生成非空） | `smoke.log` |

## 显存占用

**四个时点的带时间戳 `nvidia-smi` 采样全部缺失。**

- `gpu.csv` 有一次整卡采样（**无时间戳**，无法归入四个时点）：`memory.used` 70161–70221 MiB/卡，温度 46–48 °C。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

上表 vLLM 启动自报的分配量（权重、激活、CUDA graph、KV）**不是**整卡总占用，不能替代 `nvidia-smi` 采样。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 是否涉及腾退 | **证据未显示**：本记录目录无 k8s 腾退/恢复脚本、无 `maintenance.log`、无 `*-before.json` |
| 恢复结果 | **缺失** |

本轮服务为常驻 compose（`restart: unless-stopped`），测试通过 `docker exec` 在容器内跑客户端；记录中未见停用其他负载的动作。

## 本轮测试配置（供对照）

**缺失**：本轮无 `manifest.json`。可从结果文件推断：共 5 个结果文件，时间戳 2026-10-13T09:35:49.794674 → 2026-10-13T09:45:32.866405。

## 缺失项汇总

1. 脚本起跑时刻（无 finished 文件、无脚本时间戳）。
2. 测试结束时刻（无 Finished 行）。
3. 四个时点的带时间戳 nvidia-smi 采样。
4. manifest.json（无 created_utc、suite、rounds、jobs 退出码）。
