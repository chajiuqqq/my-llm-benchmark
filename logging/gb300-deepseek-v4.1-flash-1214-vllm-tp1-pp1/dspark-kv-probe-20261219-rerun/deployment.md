# 部署记录：DeepSeek-V4.1-Flash-1214 / DSpark KV 探针 / GB300 TP1 PP1 / dspark-kv-probe-20261219-rerun

本文件由 `probe.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 测试开始时间：`2026-12-19T15:49:07+08:00`
- 测试结束时间：`2026-12-19T15:59:29+08:00`
- 状态：`failed_kv_allocation`

## 部署方式

- `docker run`，`--network host`，容器 `ds41-flash-1214-gb300-tp1-dspark`，端口 8000
- 镜像 `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（ID `sha256:359d3a453874e59e10d49767d9ba8a0be59f7cdc53c3204b29c84c71c7b6aaf2`），补丁 vllm-project/vllm#61530
- 启动脚本 `deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh`（`MAX_MODEL_LEN=294912`）

## 关键启动参数

- TP1 / PP1；`max_model_len=294912`；`max_num_seqs=24`；`max_num_batched_tokens=8192`
- `gpu_memory_utilization=0.97`；KV `fp8_ds_mla`；`FLASHMLA_MEGA_ATTN_DSV41`
- UVA offload `160 GB`；Engram CPU offload
- 推测解码：`dspark`，`num_speculative_tokens=2`

## KV cache 实测

- `Available KV cache memory`：`3.05 GiB`
- `GPU KV cache size`：`None tokens`
- `Total CPU offloaded parameters`：`162.42 GiB`
- `Model loading took`：`125.0 GiB`
- `consumed`：`236.41 GiB`
- 启动报错：No available memory for the cache blocks. The KV cache gets what is left after the model, its activations, CUDA graphs and warmup within `gpu_memory_utilization`=0.97; increase it (with the extensible KV cache it defaults to 1.0) or decrease `max_model_len` or `max_num_seqs`. CUDA graphs take less with fewer or smaller capture sizes in the compilation config. See https://docs.vllm.ai/en/latest/configuration/conserving_memory/ for more details.
- 估算最大 model length：—
- warmup 后显存： 7.07 GiB free, 0.0 GiB committed to the KV cache, 2.98 GiB kept for transient activations (2.61 GiB allocated at peak, 2.98 GiB of torch reservation growth); 0 KV cache blocks (0.0 GiB) fit within the requested 242.02 GiB. Torch may reserve up to 133.92 GiB.
- 可放入的 KV blocks：0

## 显存占用

四个时点（测试前 / 腾退后 / 服务就绪后 / 清理后）完整 `nvidia-smi` 原始输出见 `gpu-memory.log`。

## 腾退与恢复

- 腾退无推测解码容器 `ds41-flash-1214-gb300-tp1`（优雅 `docker stop -t 30` + `docker rm`）。
- 恢复方式见 `maintenance.log`。
