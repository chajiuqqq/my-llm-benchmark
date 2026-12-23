# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP1/PP2 · baseline-4k-bt32768-20261222

本文件由 `bench-matrix.sh` 的 trap 收尾流程自动生成。

## 测试时间

- 脚本起跑：`2026-12-22T11:25:15-05:00`
- 全部轮次结束：`2026-12-22T11:25:17-05:00`
- 工作退出码：`21`；模式退出码：`无`
- 结束阶段：`preflight`

## 部署方式

- k3s LeaderWorkerSet `spark-inference/spark-vllm-pp2-4k-20261222`，size 2
- 镜像：`None`
- Leader digest：`None`
- Worker digest：`None`
- API：`http://127.0.0.1:18022`
- 清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws-matrix-bt32768.yaml`；本轮渲染清单：`/home/dev/my/my-llm-benchmark/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/baseline-4k-bt32768-20261222/evidence/rendered-lws.yaml`（SHA-256 `70a28f666fb1897d4c31e0a4114bd6821ace9eb17f8752a4d108a96fc5804048`）

## 主机与硬件

- leader：`None`
- worker：`None`
- 节点间互联：2 × RoCE v2，无 NVLink；两端驱动版本不同。

## 权重与离线

- Leader：`/opt/models/Qwen3.6-35B-A3B-NVFP4`
- Worker：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`
- 两端 hostPath 只读挂载到 `/model`
- `HF_HUB_OFFLINE=None`

## 关键启动参数

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `None` |
| `pipeline_parallel_size` | `None` |
| `nnodes` | `None` |
| `max_model_len` | `None` |
| `max_num_seqs` | `None` |
| `max_num_batched_tokens` | `None` |
| `gpu_memory_utilization` | `None` |
| `parallel_mode_env` | `None` |
| `vllm_version` | `None` |

## 服务就绪情况

- 启动到 Leader Ready：`未知` 秒
- `/v1/models`：未通过
- smoke：未通过
- KV cache tokens：`未知`

## 显存占用

四个时点的两机完整 `nvidia-smi` 与 `free -g` 原始输出见 `gpu-memory.log`：

- `before_test`：腾退后、服务启动前
- `after_ready`：服务就绪后
- `during_test`：测试进行中
- `after_cleanup`：本轮 LWS 清理后

## 腾退与恢复

- 本轮独立 LWS：`spark-vllm-pp2-4k-20261222`；结束时删除；原 `spark-vllm` 全程不修改。
- ComfyUI scope：`未发现`；初始 active：`false`；本轮是否停止：`false`。
- 清理退出码：`0`；恢复退出码：`0`。

## 基准口径

- 模式：`smoke baseline`；轮次：`1`；`max_tokens=512`
- 上下文：`4k`；并发：`1,2,4,8,16,32`
- `--model-context-limit 135168`；`--kv-budget 未知`
- `--request-timeout 800`；`--cell-warmup-timeout 1800`
