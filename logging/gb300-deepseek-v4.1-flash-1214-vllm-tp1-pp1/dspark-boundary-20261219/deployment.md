# 部署记录：DeepSeek-V4.1-Flash-1214 / DSpark 上下文长度边界扫描 / GB300 TP1 PP1 / dspark-boundary-20261219

本文件由 `search.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 测试开始时间：`2026-12-19T17:06:33+08:00`
- 测试结束时间：`2026-12-19T18:35:58+08:00`
- 状态：`complete`

## 方法

- 从高到低尝试 `max_model_len`，首个 `/v1/models` 就绪者即边界；本轮累计候选：262144 196608 131072 98304 65536。
- 参数：TP1 / PP1、`max_num_seqs=24`、`gpu_memory_utilization=0.97`、KV `fp8_ds_mla`、
  UVA offload `160 GB`、推测解码 `dspark`（`num_speculative_tokens=2`）。
- 镜像 `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（ID `sha256:359d3a453874e59e10d49767d9ba8a0be59f7cdc53c3204b29c84c71c7b6aaf2`），启动脚本 `deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh`。
- 加载期 CUDA OOM（`convert_weight_to_mxfp4_moe_kernel_format` 分配 4.22 GiB 失败）视为残留毛刺，同一候选最多重试 `RETRIES` 次。

## 结果

- 可部署边界 `max_model_len`：**131072**

| max_model_len | 结果 | 耗时(s) | 备注 |
|---|---|---:|---|
| `262144` | `exited` | 639 | kv=3.15GiB; No available memory for the cache blocks. The KV cache gets  |
| `196608` | `exited` | 314 | — |
| `131072` | `ready` | 629 | kv=17.04GiB |
| `196608` | `exited` | 311 | load_oom |

## 显存占用

每次尝试前后与收尾的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`。

## 备注

- 成功后容器保留运行，供 `smoke+quick` 轮复用。
- 各候选启动日志见 `evidence/server-<max_model_len>.log`。
