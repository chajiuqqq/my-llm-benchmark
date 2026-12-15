# 部署记录：DeepSeek-V4-Flash-0731-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / baseline / baseline-20261214 / perf

本文件由 `bench.sh` 的 trap 收尾流程生成，时间与显存均由脚本现场采集。

## 测试时间

- 测试开始时间：`2026-12-14T17:41:03+08:00`（脚本起跑）
- 测试结束时间：`2026-12-14T17:51:49+08:00`（本子轮跑完）
- 状态：`complete`

## 部署方式

- `docker run`，`--network host`，容器 `ds4-0731-nvfp4-gb300-tp1`，端口 8000
- 镜像：`docker.1ms.run/vllm/vllm-openai:latest`（镜像 ID `sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1`）
- **上游未修改镜像**，未打任何补丁（Engram 补丁只针对 DeepSeek-V4.1，本模型无 Engram 表）
- 启动脚本：`deployment/ds4-0731-nvfp4-gb300-tp1-start.sh`

## 主机与硬件

- 主机名 `gb3admin`（`172.200.9.163`），aarch64
- 卡型 / 卡数：1 × `NVIDIA GB300`（`256703 MiB`）
- 驱动 `595.58.03`，无 NVLink

## 权重与离线

- 权重路径 `/data/DeepSeek-V4-Flash-0731-NVFP4`，bind mount 只读
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`
- 权重 163.49 GiB，全部常驻 GPU（**不需要 UVA CPU offload**）

## 关键启动参数（取自本轮 evidence/server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `1048576` |
| `max_num_seqs` | `24` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.9` |
| `kv_cache_dtype` | `fp8_ds_mla` |
| `enable_prefix_caching` | `False` |
| `speculative_config` | `None` |
| `kv_cache_block_size` | `256` |
| `attention_backend` | `FLASHMLA_SPARSE_DSV4` |
| `model_loading_gib` | `153.91` |
| `available_kv_cache_gib` | `67.14` |
| `cuda_graph_gib` | `3.57` |

- 推测解码：**未启用**（本轮为 baseline）
- 前缀缓存：**关闭**（`--no-enable-prefix-caching`），日志确认 `enable_prefix_caching=False`

## 服务就绪情况

- 启动到就绪耗时：`485` 秒（容器 17:29:37 启动 → 17:37:26 就绪）
- `/v1/models` 校验：通过（`max_model_len=1048576`）
- 文本冒烟：通过，原始返回见 `evidence/smoke-text.json`
- KV cache tokens：`6548103`（`Available KV cache memory: 67.14 GiB`）

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`
（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。

## 腾退与恢复

- 本轮开始时无容器运行，未停用或缩容任何 deployment / 版本。
- gdm 已由用户手动停止；GPU 仍残留约 9.7 GiB 驱动泄漏（无进程持有），未执行 `nvidia-smi --gpu-reset`。

## 测试口径

- 子轮：`perf`；`--rounds 3`；decode 上下文 `0`；并发 `1,8,24`
- `max_tokens=512`；冷 prefill `8k`；temperature=1；respect EOS；exact `/tokenize` 校准
- `--model-context-limit 1048576`，与实际部署一致；KV budget 取本轮启动日志实际值 6548103
- 结果目录：`results-perf/`
- 备注：收尾阶段 deployment 写入曾因参数个数错误失败（客户端退出码 1），基准数据本身 3 轮全部 ok。
