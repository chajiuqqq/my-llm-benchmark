# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP2/PP1 · smoke-quick-baseline-20261216

本文件由 `bench-matrix.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-16T04:01:23-05:00`
- 全部轮次结束：`2026-12-16T06:43:55-05:00`
- 工作退出码：`1`（smoke `1`，baseline `1`）
- 结束阶段：`done`

## 部署方式

- k8s（k3s）+ LeaderWorkerSet `spark-vllm`，namespace `spark-inference`，size 2，LeaderCreated
- Pod：`spark-vllm-0`（Leader，spark-b4fd）、`spark-vllm-0-1`（Worker，spark-189a）
- 镜像：`vllm/vllm-openai:latest`
- 镜像 digest（Leader）：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- 镜像 digest（Worker）：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- API：`http://127.0.0.1:18000`，仅 Leader 本机回环（hostNetwork，`--host 127.0.0.1 --port 18000`）
- 清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws-matrix-tp2-bt32768.yaml`（SHA-256 `0c21286a252894688222d5e01fdd2ba8ebeb05e77b4f47b0b2f65e98a34ee00d`）
- 恢复用清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws.yaml`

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
| `tensor_parallel_size` | `2` |
| `pipeline_parallel_size` | `1` |
| `nnodes` | `2` |
| `distributed_executor_backend` | `mp` |
| `max_model_len` | `135168` |
| `max_num_seqs` | `32` |
| `max_num_batched_tokens` | `32768` |
| `gpu_memory_utilization` | `0.55` |
| `kv_cache_dtype` | `auto` |
| `enable_prefix_caching` | `False` |
| `enforce_eager` | `True` |
| `enable_auto_tool_choice` | `True` |
| `tool_call_parser` | `qwen3_xml` |
| `speculative_config` | `None` |
| `engram` | `None` |
| `parallel_mode_env` | `tp2` |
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

- Pod 启动时间：`2026-12-16T09:02:22Z`
- Leader Ready：`2026-12-16T09:05:58Z`；Worker Ready：`2026-12-16T09:02:23Z`
- 启动到 Leader Ready 耗时：`216` 秒
- `/v1/models` 校验：通过（`max_model_len=135168`）
- smoke：通过，原始返回见 `remote-run/results-smoke/smoke.json`
- KV cache tokens：`4929408`（Leader EngineCore 报告的 TP2 组共享逻辑 KV tokens）

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`，每个时点同时采样 spark-b4fd 与 spark-189a：

- `before_test`：删除上一组 LWS 之后、本轮部署之前；
- `after_ready`：本轮服务就绪之后；
- `during_test`：baseline 运行期间；
- `after_cleanup`：本轮 LWS 删除之后、恢复部署之前。

GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A，因此每份采样附带 `free -g`；实际占用以 `server.log` 的 KV 池为准。

## 腾退与恢复

- 本轮停用并删除 `spark-inference/spark-vllm`（含 Leader 与 Worker 两个 Pod），部署与清理均记录在 `k8s-apply.log`。
- 测量结束后再次删除该组，随后按 `/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws.yaml`（8192 上下文、2 槽位）重新部署，**服务保持运行**供后续轮次使用。
- 清理退出码：`0`；恢复退出码：`0`
- 集群常驻组件（NVIDIA Device Plugin、RDMA Shared Device Plugin、LWS 控制器）本轮未改动。

## 基准口径

- 模式 `smoke` → `quick` → `baseline`；baseline / quick `3` 轮，`max_tokens=512`，并发 `1,2,4,8,16,32`
- 各模式编排器退出码：` smoke=1 quick=0 baseline=1`
- 上下文 `0,4k,32k,128k`；`--kv-budget 4929408`，`--model-context-limit 135168`（与矩阵清单的 `--max-model-len` 一致）
- `--cell-warmup-timeout 1800`、`--request-timeout 800`：PP2 记录在 8192 batched tokens 下，128K × C32 的 32 个流准入到 24 个用了 551 秒，剩余 8 个在客户端 600 秒读超时处被杀掉；2026-12-16 的 PP2 单格实测在 32768 / 800 秒下32 个流 640 秒全部准入、`num_errors=0`。本轮沿用该口径，**未**降低并发或缩短输出。
- 客户端运行在 `spark-b4fd`（`/home/devv/spark-bench/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp2-pp1/smoke-quick-baseline-20261216`），直连 Leader 回环，不经过 VPN
- smoke 的判定取 `results-smoke/smoke.json` 的 `status`：smoke 无 decode 格子，`summarize.py` 会以 `no decode results found` 退出，编排器退出码不反映 smoke 结果。
- 超出 KV 预算的格子由客户端按容量受限跳过；原始 JSON 的 `capacity_limited` / `timeout_reason` 保留，不降低并发或缩短输出来掩盖。
