# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP1/PP2 · smoke-quick-20261215

本文件由 `bench-smoke-quick.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-15T02:32:13-05:00`
- 全部轮次结束：`2026-12-15T02:32:47-05:00`
- 工作退出码：`1`（smoke `未运行`，quick `未运行`）
- 结束阶段：`preflight`

## 部署方式

- k8s（k3s）+ LeaderWorkerSet `spark-vllm`，namespace `spark-inference`，size 2，LeaderCreated
- Pod：`spark-vllm-0`（Leader，spark-b4fd）、`spark-vllm-0-1`（Worker，spark-189a）
- 镜像：`None`
- 镜像 digest（Leader）：`None`
- 镜像 digest（Worker）：`None`
- API：`http://127.0.0.1:18000`，仅 Leader 本机回环（hostNetwork，`--host 127.0.0.1 --port 18000`）
- 清单来源：`/home/dev/my/spark-compose/docs/inference/vllm-lws.yaml`

## 主机与硬件

- leader：`spark-b4fd`（`10.100.32.1`），`NVIDIA GB10` × 1，驱动 `580.178.04`，OS MemTotal `121.69 GiB`
- worker：`spark-189a`（`10.100.32.2`），`NVIDIA GB10` × 1，驱动 `580.196.07`，OS MemTotal `121.69 GiB`
- 节点间互联：2 × RoCE v2（`rdma/roce_gdr` + `rdma/roce_rail1`），无 NVLink

## 权重与离线

- Leader 权重：`/opt/models/Qwen3.6-35B-A3B-NVFP4`
- Worker 权重：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`
- 两端均 hostPath 只读挂载到 `/model`
- `HF_HUB_OFFLINE=None`

## 关键启动参数（取自本轮 server.log 与 Pod spec）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `2` |
| `nnodes` | `2` |
| `distributed_executor_backend` | `mp` |
| `max_model_len` | `8192` |
| `max_num_seqs` | `2` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.55` |
| `kv_cache_dtype` | `None` |
| `enable_prefix_caching` | `False` |
| `enforce_eager` | `True` |
| `speculative_config` | `None` |
| `engram` | `None` |
| `parallel_mode_env` | `None` |
| `vllm_version` | `0.34.0` |

NCCL / Gloo 环境变量（Leader Pod spec）：

| 变量 | 值 |
|---|---|

## 服务就绪情况

- Pod 启动时间：`None`
- Leader Ready：`None`；Worker Ready：`None`
- 启动到 Leader Ready 耗时：`未知` 秒
- `/v1/models` 校验：通过（`max_model_len=8192`）
- smoke：未通过，原始返回见 `results-smoke/smoke.json`
- KV cache tokens：`未知`（Leader EngineCore 报告的 PP2 组共享逻辑 KV tokens）

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`，每个时点同时采样 spark-b4fd 与 spark-189a。
GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A，因此每份采样附带 `free -g`；实际占用以 `server.log` 的 KV 池为准。

本轮的口径偏差（如实记录，未事后补采）：

- 服务在本轮脚本起跑前已由人工部署，因此 `before_test` 是「服务已运行、测试未开始」的采样，没有「服务启动前」的样本。
- 本轮未做腾退，`after_test` 采样时 Pod 仍在运行，不存在「容器清理后」的样本。

## 腾退与恢复

- 本轮未停用或缩容任何 deployment / 版本，LWS 组保持运行供后续轮次使用。
- 收尾退出码：`0`

## 基准口径

- 模式 `smoke` + `quick`，quick `3` 轮，`max_tokens=512`
- `--kv-budget 未知`，`--model-context-limit 8192`（与实际部署一致）
- 客户端运行在 `spark-b4fd`（`/home/devv/spark-bench/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/smoke-quick-20261215`），直连 Leader 回环，不经过 VPN
- smoke 只跑 1 轮且无 decode 格子，`summarize.py` 会以 `no decode results found` 退出，因此 smoke 的判定取 `results-smoke/smoke.json` 的 `status`，不取编排器退出码。
- 本轮未跑 baseline / peak：服务上下文上限 8192、`max_num_seqs=2`，默认 baseline 矩阵（0/4K/32K/128K × C1–C32）无法在该配置下成立。
