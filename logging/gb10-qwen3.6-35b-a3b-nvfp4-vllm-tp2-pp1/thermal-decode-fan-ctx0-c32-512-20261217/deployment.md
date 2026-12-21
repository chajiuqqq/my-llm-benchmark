# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP2/PP1 · thermal-decode-fan-ctx0-c32-512-20261217

本文件由本轮独立脚本的 trap 收尾流程自动生成；原始日志与 JSON 未改写。

## 测试时间

- 脚本起跑：`2026-12-17T00:43:24-05:00`
- 全部流程结束：`2026-12-17T03:19:49-05:00`
- 工作退出码：`1`；结束阶段：`done`

## 部署与硬件

- k3s + LWS `spark-inference/spark-vllm`；Leader `spark-vllm-0`，Worker `spark-vllm-0-1`
- 镜像：`vllm/vllm-openai:latest`；Leader digest `sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`；Worker digest `sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`
- API：`http://127.0.0.1:18000`；清单 `/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws-matrix-tp2-bt32768.yaml`；SHA-256 `0c21286a252894688222d5e01fdd2ba8ebeb05e77b4f47b0b2f65e98a34ee00d`
- Leader：`{'hostname': 'spark-b4fd', 'ip': '10.10.20.56', 'gpu_name': 'NVIDIA GB10', 'driver': '580.178.04', 'gpu_count': 1, 'mem_total': '121.69 GiB'}`
- Worker：`{'hostname': 'spark-189a', 'ip': '10.10.20.79', 'gpu_name': 'NVIDIA GB10', 'driver': '580.196.07', 'gpu_count': 1, 'mem_total': '121.69 GiB'}`
- 节点间互联：2 × RoCE v2，无 NVLink。

## 权重、离线与启动参数

- Leader 权重 `/opt/models/Qwen3.6-35B-A3B-NVFP4`；Worker 权重 `/home/devv/models/Qwen3.6-35B-A3B-NVFP4`；均只读挂载 `/model`。
- `HF_HUB_OFFLINE=1`
- `tensor_parallel_size`：`2`
- `pipeline_parallel_size`：`1`
- `nnodes`：`2`
- `max_model_len`：`135168`
- `max_num_seqs`：`32`
- `max_num_batched_tokens`：`32768`
- `gpu_memory_utilization`：`0.55`
- `kv_cache_dtype`：`auto`
- `enable_prefix_caching`：`False`
- `enforce_eager`：`True`
- `speculative_config`：`None`
- `engram`：`None`
- `parallel_mode_env`：`tp2`
- `vllm_version`：`0.34.0`

## 服务就绪

- 启动到就绪：`221` 秒
- `/v1/models`：`True`，`max_model_len=135168`
- smoke：`True`；KV cache：`4933632` tokens

## 基准口径

- `ctx=0`、C32、1 轮、7200 秒、`max_tokens=512`、warmup 15 秒、cell warmup timeout 1800 秒、request timeout 800 秒。
- 模式退出码：`{'smoke': 1, 'baseline': 1}`；baseline 原始结果：`remote-run/results-baseline/baseline.json`。
- 客户端结果：`{'measurement_seconds': 7199.983808, 'aggregate_tps': 726.057049498078, 'effective_concurrency': 31.8, 'avg_queue_reqs': 0.1, 'capacity_limited': True, 'underfilled': False, 'warmup_timed_out': False, 'num_errors': 0}`
- smoke 以 `smoke.json.status` 判定；run.py 随后因无 decode 结果调用 summarize 返回 1，该退出码保留但不判 smoke 失败。

## 显存与清理

- 四时点双节点完整采样见 `gpu-memory.log`：before_test、after_ready、during_test、after_cleanup。
- 清理退出码：`0`；LWS 保持 0 副本，未恢复任何推理服务。
- 清理后冷却观察：`1800` 秒。
