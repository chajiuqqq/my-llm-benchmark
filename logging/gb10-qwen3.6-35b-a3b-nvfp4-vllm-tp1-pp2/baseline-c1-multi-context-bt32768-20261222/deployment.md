# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP1/PP2 · baseline-c1-multi-context-bt32768-20261222

本文件由 `bench-matrix.sh` 的 trap 收尾流程自动生成。

## 测试时间

- 脚本起跑：`2026-12-22T11:39:02-05:00`
- 全部轮次结束：`2026-12-22T11:54:43-05:00`
- 工作退出码：`1`；模式退出码：` smoke=1 baseline=1`
- 结束阶段：`done`

## 部署方式

- k3s LeaderWorkerSet `spark-inference/spark-vllm-pp2-c1-contexts-20261222`，size 2
- 镜像：`vllm/vllm-openai:latest`
- Leader digest：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- Worker digest：`sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- API：`http://127.0.0.1:18023`
- 清单：`/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws-matrix-bt32768.yaml`；本轮渲染清单：`/home/dev/my/my-llm-benchmark/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/baseline-c1-multi-context-bt32768-20261222/evidence/rendered-lws.yaml`（SHA-256 `13ce999798e01c8c5f64e888baf533d7342a4f53b6167b1b4b510a9d656cf7e6`）

## 主机与硬件

- leader：`{'hostname': 'spark-b4fd', 'ip': '10.10.20.56', 'gpu_name': 'NVIDIA GB10', 'driver': '580.178.04', 'gpu_count': 1, 'mem_total': '121.69 GiB'}`
- worker：`{'hostname': 'spark-189a', 'ip': '10.10.20.79', 'gpu_name': 'NVIDIA GB10', 'driver': '580.196.07', 'gpu_count': 1, 'mem_total': '121.69 GiB'}`
- 节点间互联：2 × RoCE v2，无 NVLink；两端驱动版本不同。

## 权重与离线

- Leader：`/opt/models/Qwen3.6-35B-A3B-NVFP4`
- Worker：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`
- 两端 hostPath 只读挂载到 `/model`
- `HF_HUB_OFFLINE=1`

## 关键启动参数

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `2` |
| `nnodes` | `2` |
| `max_model_len` | `135168` |
| `max_num_seqs` | `32` |
| `max_num_batched_tokens` | `32768` |
| `gpu_memory_utilization` | `0.55` |
| `parallel_mode_env` | `pp2` |
| `vllm_version` | `0.34.0` |

## 服务就绪情况

- 启动到 Leader Ready：`247` 秒
- `/v1/models`：通过
- smoke：通过
- KV cache tokens：`4667520`

## 显存占用

四个时点的两机完整 `nvidia-smi` 与 `free -g` 原始输出见 `gpu-memory.log`：

- `before_test`：腾退后、服务启动前
- `after_ready`：服务就绪后
- `during_test`：测试进行中
- `after_cleanup`：本轮 LWS 清理后

## 腾退与恢复

- 本轮独立 LWS：`spark-vllm-pp2-c1-contexts-20261222`；结束时删除；原 `spark-vllm` 全程不修改。
- ComfyUI scope：`user`；初始 active：`true`；本轮是否停止：`true`。
- 清理退出码：`0`；恢复退出码：`0`。

## 基准口径

- 模式：`smoke baseline`；轮次：`1`；`max_tokens=512`
- 上下文：`0,4k,8k,12k,16k,24k,32k,128k`；并发：`1`
- `--model-context-limit 135168`；`--kv-budget 4667520`
- `--request-timeout 800`；`--cell-warmup-timeout 1800`
