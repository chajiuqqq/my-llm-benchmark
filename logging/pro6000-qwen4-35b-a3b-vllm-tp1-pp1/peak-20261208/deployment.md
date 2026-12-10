# Qwen4-35B-A3B · RTX PRO 6000 单卡（GPU1）· peak-20261208

本文件由 `bench-full.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-08T08:29:11+00:00`
- 全部轮次结束：`2026-12-08T12:08:00+00:00`
- 工作退出码：`1`（bench 客户端退出码 `1`）

## 部署方式

- `docker run`，容器 `qwen4-35b-a3b-tp1-20261208`，客户端容器 `qwen4-35b-a3b-tp1-peak-bench-20261208`
- 镜像：`vllm/vllm-openai:qwen4`
- 镜像 ID：`sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286`
- 端口：宿主机 `127.0.0.1:48180` → 容器 `8000`

## 主机与硬件

- 主机名 `aiserver03`（`10.10.80.30`）
- 卡型 `NVIDIA RTX PRO 6000 Blackwell Server Edition`，测试卡 index `1`，显存 `97887 MiB`
- 驱动 `580.178.04`
- NVLink：无（PCIe）

## 权重与离线

- 权重路径：`/data/Qwen4-35B-A3B`，只读 bind 挂载到 `/model`
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`

## 关键启动参数（取自本轮 server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `262144` |
| `max_num_seqs` | `64` |
| `max_num_batched_tokens` | `8192` |
| `block_size` | `2176` |
| `gpu_memory_utilization` | `0.92` |
| `kv_cache_dtype` | `nvfp4` |
| `enable_prefix_caching` | `False` |
| `speculative_config` | `{'method': 'mtp', 'num_speculative_tokens': 3, 'index_share_for_mtp_iteration': True}` |
| `engram` | `EngramConfig(cpu_offload=True, disk_offload=False, embedding_across_dp=False, dp_shared_memory=False, use_thp=False, peer_group_size=0, peer_group_transport='nvlink', peer_group_fetch='sync', peer_group_rdma_inflight=8, peer_group_thp_dir=None, peer_group_store=None)` |

## 服务就绪情况

- 启动到就绪耗时：`224` 秒
- `/v1/models` 校验：通过（`max_model_len=262144`）
- 冒烟生成：通过，原始返回见 `smoke.json`
- KV cache tokens：`2050468`

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。

## 腾退与恢复

- GPU1 测试前已空闲，本轮未停用或缩容任何 deployment / 版本。
- 收尾清理容器退出码：`0`

## 基准口径

- 套件 `peak`（峰值吞吐与承载并发），`3` 轮，decode 上下文 `0,32k`
- 并发阶梯 `1,2,4,8,16,32,48,64,96,128`；冷 prefill `8k`；`max_tokens=1024`；exact `/tokenize` 校准
- `--model-context-limit 262144`，与实际部署一致
