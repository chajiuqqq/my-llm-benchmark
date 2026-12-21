# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP2/PP1 · thermal-a-32k-c32-128-20261216

本文件由 `bench-matrix.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 脚本起跑：`2026-12-16T08:44:49-05:00`
- 全部轮次结束：`2026-12-16T08:51:54-05:00`
- 工作退出码：`130`（smoke `未运行`，baseline `未运行`）
- 结束阶段：`idle_baseline`

## 部署方式

- k8s（k3s）+ LeaderWorkerSet `spark-vllm`，namespace `spark-inference`，size 2，LeaderCreated
- Pod：`spark-vllm-0`（Leader，spark-b4fd）、`spark-vllm-0-1`（Worker，spark-189a）
- 镜像：`None`
- 镜像 digest（Leader）：`None`
- 镜像 digest（Worker）：`None`
- API：`http://127.0.0.1:18000`，仅 Leader 本机回环（hostNetwork，`--host 127.0.0.1 --port 18000`）
- 清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws-matrix-tp2-bt32768.yaml`（SHA-256 `0c21286a252894688222d5e01fdd2ba8ebeb05e77b4f47b0b2f65e98a34ee00d`）
- 恢复用清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws.yaml`

## 主机与硬件

- leader：`None`（`None`），`None` × None，驱动 `None`，OS MemTotal `None`
- worker：`None`（`None`），`None` × None，驱动 `None`，OS MemTotal `None`
- 节点间互联：2 × RoCE v2（`rdma/roce_gdr` + `rdma/roce_rail1`），无 NVLink
- 两台节点驱动版本不同，跨节点数据不能归因给单一变量。

## 权重与离线

- Leader 权重：`/opt/models/Qwen3.6-35B-A3B-NVFP4`
- Worker 权重：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`
- 两端均 hostPath 只读挂载到 `/model`
- `HF_HUB_OFFLINE=None`

## 关键启动参数（取自本轮 server.log 与 Pod spec）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `None` |
| `pipeline_parallel_size` | `None` |
| `nnodes` | `None` |
| `distributed_executor_backend` | `None` |
| `max_model_len` | `None` |
| `max_num_seqs` | `None` |
| `max_num_batched_tokens` | `None` |
| `gpu_memory_utilization` | `None` |
| `kv_cache_dtype` | `None` |
| `enable_prefix_caching` | `None` |
| `enforce_eager` | `None` |
| `enable_auto_tool_choice` | `None` |
| `tool_call_parser` | `None` |
| `speculative_config` | `None` |
| `engram` | `None` |
| `parallel_mode_env` | `None` |
| `vllm_version` | `None` |

NCCL / Gloo 环境变量（Leader Pod spec）：

| 变量 | 值 |
|---|---|

## 服务就绪情况

- Pod 启动时间：`None`
- Leader Ready：`None`；Worker Ready：`None`
- 启动到 Leader Ready 耗时：`未知` 秒
- `/v1/models` 校验：未通过（`max_model_len=None`）
- smoke：未通过，原始返回见 `remote-run/results-smoke/smoke.json`
- KV cache tokens：`未知`（Leader EngineCore 报告的 TP2 组共享逻辑 KV tokens）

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

- 模式 `smoke` → `baseline`；baseline / quick `1` 轮，`max_tokens=128`，并发 `32`
- 各模式编排器退出码：`无`
- 上下文 `32k`；`--kv-budget 未知`，`--model-context-limit 135168`（与矩阵清单的 `--max-model-len` 一致）
- `--cell-warmup-timeout 1800`、`--request-timeout 800`：PP2 记录在 8192 batched tokens 下，128K × C32 的 32 个流准入到 24 个用了 551 秒，剩余 8 个在客户端 600 秒读超时处被杀掉；2026-12-16 的 PP2 单格实测在 32768 / 800 秒下32 个流 640 秒全部准入、`num_errors=0`。本轮沿用该口径，**未**降低并发或缩短输出。
- 正式测量时长 `7200` 秒；空载基线 `900` 秒；清理后冷却观察 `1800` 秒。
- 正式起点为客户端完成并发建立与 warmup 后的 measurement 起点，预热不计入正式时长。
- 客户端运行在 `spark-b4fd`（`/home/devv/spark-bench/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp2-pp1/thermal-a-32k-c32-128-20261216`），直连 Leader 回环，不经过 VPN
- smoke 的判定取 `results-smoke/smoke.json` 的 `status`：smoke 无 decode 格子，`summarize.py` 会以 `no decode results found` 退出，编排器退出码不反映 smoke 结果。
- 超出 KV 预算的格子由客户端按容量受限跳过；原始 JSON 的 `capacity_limited` / `timeout_reason` 保留，不降低并发或缩短输出来掩盖。
