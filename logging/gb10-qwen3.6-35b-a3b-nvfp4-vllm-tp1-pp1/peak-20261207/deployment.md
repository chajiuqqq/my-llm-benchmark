# Qwen3.6-35B-A3B-NVFP4 · GB10 单卡 · peak-20261207

本文件由 `bench-peak.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-07T05:12:56+08:00`
- 全部轮次结束：`2026-12-07T07:32:15+08:00`
- 工作退出码：`1`（bench 客户端退出码 `1`）

## 部署方式

- `docker run`，容器 `qwen36-35b-a3b-nvfp4-tp1-spark189a`，客户端容器 `qwen36-35b-a3b-nvfp4-tp1-peak-bench-spark189a`
- 镜像：`vllm/vllm-openai:latest`（官方 vllm/vllm-openai，经国内加速源拉取）
- 镜像 ID：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- vLLM 版本：`0.34.0`
- 端口：宿主机 `127.0.0.1:48170` → 容器 `8000`

## 主机与硬件

- 主机名 `spark-189a`（`10.10.20.79`）
- 卡型 `NVIDIA GB10`，测试卡 index `0`
- 统一内存（OS MemTotal）：`121.69 GiB`
- 驱动 `580.196.07`
- NVLink：不适用（单卡 SoC）

## 权重与离线

- 权重路径：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`，只读 bind 挂载到 `/model`
- 来源：ModelScope `nv-community/Qwen3.6-35B-A3B-NVFP4`
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`

## 关键启动参数（取自本轮 server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `262144` |
| `max_num_seqs` | `64` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.6` |
| `kv_cache_dtype` | `None` |
| `enable_prefix_caching` | `False` |
| `speculative_config` | `{'method': 'mtp', 'num_speculative_tokens': 3}` |
| `engram` | `None` |

## 服务就绪情况

- 启动到就绪耗时：`18398` 秒
- `/v1/models` 校验：通过（`max_model_len=262144`）
- 冒烟生成：通过，原始返回见 `smoke.json`
- KV cache tokens：`1985248`

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。
GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A，实际占用以 `gpu-memory.log` 与 `server.log` 的 KV 池为准。

## 腾退与恢复

- 测试前 GPU 上只有 Xorg / gnome-shell / Firefox 桌面进程，本轮未停用或缩容任何 deployment / 版本。
- 收尾清理容器退出码：`0`

## 基准口径

- 套件 `peak`（峰值吞吐与承载并发），`3` 轮，decode 上下文 `0,32k`
- 并发阶梯 `1,2,4,8,16,32,48,64,96,128`；冷 prefill `8k`；`max_tokens=8192`；exact `/tokenize` 校准
- `--model-context-limit 262144`，与实际部署一致
