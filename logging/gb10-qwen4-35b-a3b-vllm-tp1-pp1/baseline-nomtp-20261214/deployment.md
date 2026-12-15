# Qwen4-35B-A3B · GB10 单卡 · baseline-nomtp-20261214（无 MTP 基线）

本文件由 `bench-baseline.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-14T17:41:41+08:00`
- 全部轮次结束：`2026-12-14T18:45:46+08:00`
- 工作退出码：`130`（bench 客户端退出码 `未运行`）

## 部署方式

- `docker run`，容器 `qwen4-35b-a3b-tp1-nomtp-spark189a`，客户端容器 `qwen4-35b-a3b-tp1-nomtp-bench-spark189a`
- 镜像：`vllm/vllm-openai:qwen4`
- 镜像 ID：`sha256:b20a53a612d55298b1c4fe27af64c9e41216928120adce6166129fbd0cfb56a2`
- vLLM 版本：`0.1.dev26393+gf247de72b`
- 端口：宿主机 `127.0.0.1:48190` → 容器 `8000`

## 主机与硬件

- 主机名 `spark-189a`（`10.10.20.79`）
- 卡型 `NVIDIA GB10`，测试卡 index `0`
- 统一内存（OS MemTotal）：`121.69 GiB`
- 驱动 `580.196.07`
- NVLink：不适用（单卡 SoC）

## 权重与离线

- 权重路径：`/home/devv/models/Qwen4-35B-A3B-FP8`，只读 bind 挂载到 `/model`
- 来源：ModelScope `Qwen/Qwen4-35B-A3B-FP8`（FP8，磁盘 57G）
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`
- BF16 checkpoint（106G）在本机无法起服务：权重加载耗尽统一内存（`NVRM NV_ERR_NO_MEMORY`），主机停止响应 SSH

## 本轮相对 full-20261207 的改动

| 项 | full-20261207 | 本轮 |
|---|---|---|
| 推测解码 | MTP-7 + `index_share_for_mtp_iteration` | 关闭（不传 `--speculative-config`） |
| block size | `--block-size 3360`（被取整到 6720） | 不传，由 vLLM 自行推导 |
| `max_tokens` | 8192 | 512 |
| 轮次 | 5 | 3 |

目的：把 full-20261207 里 MTP-7 的单步开销和 block size 导致的 mamba 页 204% 填充这两个因素隔离出来。

## 关键启动参数（取自本轮 server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `262144` |
| `max_num_seqs` | `64` |
| `max_num_batched_tokens` | `8192` |
| `block_size_requested` | `None` |
| `attention_block_size_derived` | `2112` |
| `mamba_page_padding` | `0.76` |
| `gpu_memory_utilization` | `0.8` |
| `kv_cache_dtype` | `fp8` |
| `indexer_kv_dtype` | `fp8` |
| `enable_prefix_caching` | `True` |
| `speculative_config` | `None` |
| `engram` | `EngramConfig(cpu_offload=True, disk_offload=False, embedding_across_dp=False, dp_shared_memory=False, use_thp=False, peer_group_size=0, peer_group_transport='nvlink', peer_group_fetch='sync', peer_group_rdma_inflight=8, peer_group_thp_dir=None, peer_group_store=None)` |

## 服务就绪情况

- 启动到就绪耗时：`183` 秒
- `/v1/models` 校验：通过（`max_model_len=262144`）
- 冒烟生成：通过，原始返回见 `smoke.json`
- KV cache tokens：`2102850`

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后），
每份同时记录 `free -g`：GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A。
本轮由脚本统一拉起服务，因此 `before_test` 是服务容器创建之前的真实空闲快照。

## 腾退与恢复

- 腾退与恢复的原始记录见 `maintenance.log`。
- 收尾清理容器退出码：`0`

## 基准口径

- 套件 `full`，`3` 轮，decode 上下文 `0,4k,32k,128k,256k`，并发 `1,2,4,8,16,32`
- 冷 prefill `8k,32k`；`max_tokens=512`；exact `/tokenize` 校准
- `--model-context-limit 262144`，与实际部署一致
- 并发阶梯与 full-20261207 保持一致，便于逐格对比
