# 部署记录（失败）：DeepSeek-V4.1-Flash-1214 / vLLM 0.34.0 / GB300 TP1 PP1 / baseline / baseline-peak-20261219

**本轮 288k baseline 启动阶段 CUDA OOM，benchmark 未执行。** 时间为现场采集。

## 测试时间

- 测试开始时间：`2026-12-19T11:24:44+08:00`（容器起跑）
- 测试结束时间：`2026-12-19T11:29:31+08:00`（容器清理前）
- 状态：`failed_startup_oom`（exit=1）

## 失败原因

`convert_weight_to_mxfp4_moe_kernel_format` 的 `torch.stack` 分配 4.22 GiB 失败：

```
torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 4.22 GiB.
GPU 0 has a total capacity of 249.50 GiB of which 5.48 GiB is free.
Including non-PyTorch memory, this process has 118.56 GiB memory in use.
```

本进程仅占 118.56 GiB，另有约 125 GiB 已被统一内存池中的其它占用吃掉。**不是 `--cpu-offload-gb 160` 不够**；加大 offload 会把更多权重钉到 host，反而更糟。同一参数在 09:38 那次成功（init free 247.93 GiB），差异来自启动瞬间的池内占用（GDM / gnome-remote-desktop 等）。

## 部署方式

- `docker run`，`--network host`，容器 `ds41-flash-1214-gb300-tp1`，端口 8000
- 镜像 `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（ID `sha256:359d3a45…`）
- 启动脚本 `deployment/ds41-flash-1214-gb300-tp1-start.sh`（`MAX_MODEL_LEN=294912`）

## 关键启动参数（取自 evidence/server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `294912` |
| `max_num_seqs` | `24` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.97` |
| `kv_cache_dtype` | `fp8_ds_mla` |
| `cpu_offload_gb` | `160.0` |
| `attention_backend` | `FLASHMLA_MEGA_ATTN_DSV41` |

## 显存占用

仅测试前一个时点，见 `gpu-memory.log`。就绪/测试中时点因启动失败未产生。

## 后续

重跑记录见 `baseline-peak-20261219-rerun/`。
