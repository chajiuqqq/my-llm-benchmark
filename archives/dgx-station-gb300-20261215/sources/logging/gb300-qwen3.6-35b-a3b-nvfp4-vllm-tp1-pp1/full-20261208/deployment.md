# Qwen3.6-35B-A3B-NVFP4 · GB300 单卡 · full-20261208

本文件由 `bench-full.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-08T11:33:49+08:00`
- 全部轮次结束：`2026-12-08T14:17:47+08:00`
- 工作退出码：`1`（bench 客户端退出码 `1`）

## 部署方式

- `docker run`，容器 `qwen36-35b-a3b-nvfp4-tp1-gb300`
- 镜像：``
- 镜像 ID：``
- 端口：宿主机 `127.0.0.1:48170` → 容器 `8000`

## 主机与硬件

- 主机名 `gb3admin`（`172.200.9.163`）
- 卡型 `NVIDIA GB300`，测试卡 index `0`，显存 `256703 MiB`
- 驱动 `595.58.03`
- NVLink：无（单卡，PCIe）

## 权重与离线

- 权重路径：`/data/Qwen3.6-35B-A3B-NVFP4`，只读 bind 挂载到 `/model`
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`

## 关键启动参数（取自本轮 server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `262144` |
| `max_num_seqs` | `128` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.9` |
| `kv_cache_dtype` | `fp8` |
| `enable_prefix_caching` | `False` |
| `speculative_config` | `SpeculativeConfig(method='mtp', model='/model', num_spec_tokens=3)` |
| `engram` | `None` |

## 服务就绪情况

- 启动到就绪耗时：`190` 秒
- `/v1/models` 校验：通过（`max_model_len=262144`）
- 冒烟生成：通过，原始返回见 `smoke.json`
- KV cache tokens：`17068925`

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。

## 腾退与恢复

- 单卡 GB300 主机，测试前无其它推理负载，本轮未停用或缩容任何 deployment / 版本。
- 服务容器 `qwen36-35b-a3b-nvfp4-tp1-gb300` 已在收尾时删除，收尾退出码：`0`

## 基准口径

- 套件 `full`，`5` 轮，decode 上下文 `0,4k,32k,128k,256k`，并发 `1,2,4,8,16,32`
- 冷 prefill `8k,32k`；`max_tokens=8192`；exact `/tokenize` 校准
- `--model-context-limit 262144`，与实际部署一致
