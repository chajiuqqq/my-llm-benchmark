# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP2/PP1 · thermal-a-32k-c32-128-20261216

> 本文件在 trap 原始写入失败后，依据现场采集日志独立重建；原始材料未覆盖。

## 测试时间

- 脚本起跑：`2026-12-16T09:12:42-05:00`
- 正式测量：`2026-12-16T09:20:06-05:00` 至 `2026-12-16T11:20:06-05:00`
- 冷却结束：`2026-12-16T11:54:27-05:00`
- 工作退出码：`1`（smoke `1`，baseline `1`）

## 部署方式

- k3s + LWS `spark-inference/spark-vllm`，Pod `spark-vllm-0` 与 `spark-vllm-0-1`
- 镜像：`vllm/vllm-openai:latest`
- Leader digest：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- Worker digest：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- API：`http://127.0.0.1:18000`，仅 Leader 回环
- 清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws-matrix-tp2-bt32768.yaml`（SHA-256 `0c21286a252894688222d5e01fdd2ba8ebeb05e77b4f47b0b2f65e98a34ee00d`）
- 恢复清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws.yaml`

## 主机与硬件

- leader：`spark-b4fd`（`10.10.20.56`），`NVIDIA GB10` × 1，驱动 `580.178.04`，内存 `121.69 GiB`
- worker：`spark-189a`（`10.10.20.79`），`NVIDIA GB10` × 1，驱动 `580.196.07`，内存 `121.69 GiB`
- 互联：2 × RoCE v2，无 NVLink；两端驱动版本不同。

## 权重与离线

- Leader：`/opt/models/Qwen3.6-35B-A3B-NVFP4`
- Worker：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`
- 两端只读挂载 `/model`；`HF_HUB_OFFLINE=1`

## 关键启动参数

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

## 服务就绪

- Leader Ready：`2026-12-16T14:16:40Z`；启动到就绪 `229` 秒
- `/v1/models`：通过，`max_model_len=135168`
- smoke：text / arithmetic / tool 三项通过，`max_tokens=256`
- KV cache：`4929408` tokens

## 基准与有效性

- 正式参数：32K、C32、1 轮、7200 秒、max_tokens 128、warmup timeout 1800 秒、request timeout 800 秒。
- 正式窗口：`2026-12-16T09:20:06-05:00` 至 `2026-12-16T11:20:06-05:00`，来源为客户端 `ready C=32` 事件。
- 实际测量 `7198.98` 秒；平均有效并发 `29.4/32`，平均排队 `1.7`，请求错误 `0`。
- benchmark 状态 INVALID：`capacity_limited=true`、`underfilled=true`，有效并发低于目标 95%。

## 显存占用

四时点双节点完整采样见 `gpu-memory.log`：before_test、after_ready、during_test、after_cleanup。GB10 为统一内存，每份采样附带 `free -g`。

## 腾退与恢复

- `teardown_exit=1`：启动删除与残留旧编排器竞态，新进程收到 `NotFound`；最终删除成功，但变量未重置。
- `restore_exit=0`：原 8192 上下文、2 槽位服务恢复；两个 Pod Ready，`/health` 通过，测试客户端容器已清理。
- 首次完整 15 分钟空载基线保留在 `attempt-1-idle-complete-teardown-killed/`。

## 原始记录完整性

- trap 的 `write_deployment` 因 Python 参数解包错误（期望 42、实际 41）未生成文件；本文件由 `rebuild_deployment.py` 从现场证据重建。
- 重建未修改 `server.log`、`gpu-memory.log`、`maintenance.log`、Netdata 原始响应或 benchmark JSON。
