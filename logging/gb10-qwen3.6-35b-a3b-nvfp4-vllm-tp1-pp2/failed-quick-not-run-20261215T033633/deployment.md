# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP1/PP2 · smoke-quick-20261215b

本文件由 `bench-smoke-quick.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-15T03:31:15-05:00`
- 全部轮次结束：`2026-12-15T03:36:33-05:00`
- 工作退出码：`1`（smoke `未运行`，quick `未运行`）
- 结束阶段：`smoke`

## 部署方式

- k8s（k3s）+ LeaderWorkerSet `spark-vllm`，namespace `spark-inference`，size 2，LeaderCreated
- Pod：`spark-vllm-0`（Leader，spark-b4fd）、`spark-vllm-0-1`（Worker，spark-189a）
- 镜像：`vllm/vllm-openai:latest`
- 镜像 digest（Leader）：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- 镜像 digest（Worker）：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- API：`http://127.0.0.1:18000`，仅 Leader 本机回环（hostNetwork，`--host 127.0.0.1 --port 18000`）
- 清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws.yaml`（SHA-256 `fa8146ba951f1257898fcedf8aa41743ef039d28fa83601e41026dd0f1b97b20`）

## 主机与硬件

- leader：`spark-b4fd`（`10.10.20.56`），`NVIDIA GB10` × 1，驱动 `580.178.04`，OS MemTotal `121.69 GiB`
- worker：`spark-189a`（`10.10.20.79`），`NVIDIA GB10` × 1，驱动 `580.196.07`，OS MemTotal `121.69 GiB`
- 节点间互联：2 × RoCE v2（`rdma/roce_gdr` + `rdma/roce_rail1`），无 NVLink
- 两台节点驱动版本不同，跨节点数据不能归因给单一变量。

## 权重与离线

- Leader 权重：`/opt/models/Qwen3.6-35B-A3B-NVFP4`
- Worker 权重：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`
- 两端均 hostPath 只读挂载到 `/model`
- `HF_HUB_OFFLINE=1`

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
| `kv_cache_dtype` | `auto` |
| `enable_prefix_caching` | `False` |
| `enforce_eager` | `True` |
| `enable_auto_tool_choice` | `True` |
| `tool_call_parser` | `qwen3_xml` |
| `speculative_config` | `None` |
| `engram` | `None` |
| `parallel_mode_env` | `pp2` |
| `vllm_version` | `0.34.0` |

NCCL / Gloo 环境变量（Leader Pod spec）：

| 变量 | 值 |
|---|---|
| `GLOO_SOCKET_IFNAME` | `enp1s0f0np0` |
| `NCCL_CROSS_NIC` | `0` |
| `NCCL_DEBUG` | `INFO` |
| `NCCL_IB_DISABLE` | `0` |
| `NCCL_IB_GID_INDEX` | `3` |
| `NCCL_IB_HCA` | `=rocep1s0f0:1,roceP2p1s0f0:1` |
| `NCCL_IB_MERGE_NICS` | `1` |
| `NCCL_NET` | `IB` |
| `NCCL_SOCKET_IFNAME` | `=enp1s0f0np0` |

## 服务就绪情况

- Pod 启动时间：`2026-12-15T08:31:55Z`
- Leader Ready：`2026-12-15T08:35:25Z`；Worker Ready：`2026-12-15T08:31:57Z`
- 启动到 Leader Ready 耗时：`210` 秒
- `/v1/models` 校验：通过（`max_model_len=8192`）
- smoke：未通过，原始返回见 `remote-run/results-smoke/smoke.json`
- KV cache tokens：`3507665`（Leader EngineCore 报告的 PP2 组共享逻辑 KV tokens）

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`，每个时点同时采样 spark-b4fd 与 spark-189a：

- `before_test`：删除上一组 LWS 之后、本轮部署之前；
- `after_ready`：本轮服务就绪之后；
- `during_test`：smoke / quick 运行期间；
- `after_cleanup`：本轮 LWS 删除之后、恢复部署之前。

GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A，因此每份采样附带 `free -g`；实际占用以 `server.log` 的 KV 池为准。

## 腾退与恢复

- 本轮停用并删除 `spark-inference/spark-vllm`（含 Leader 与 Worker 两个 Pod），部署与清理均记录在 `k8s-apply.log`。
- 测量结束后再次删除该组，随后按同一清单重新部署，**服务保持运行**供后续轮次使用。
- 清理退出码：`0`；恢复退出码：`0`
- 集群常驻组件（NVIDIA Device Plugin、RDMA Shared Device Plugin、LWS 控制器）本轮未改动。

## 基准口径

- 模式 `smoke` + `quick`，quick `3` 轮，`max_tokens=512`
- `--kv-budget 3507665`，`--model-context-limit 8192`（与实际部署一致）
- 客户端运行在 `spark-b4fd`（`/home/devv/spark-bench/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/smoke-quick-20261215b`），直连 Leader 回环，不经过 VPN
- smoke 的判定取 `results-smoke/smoke.json` 的 `status`：smoke 无 decode 格子，`summarize.py` 会以 `no decode results found` 退出，编排器退出码不反映 smoke 结果。
- 本轮未跑 baseline / peak：服务上下文上限 8192、`max_num_seqs=2`，默认 baseline 矩阵（0/4K/32K/128K × C1–C32）无法在该配置下成立。
