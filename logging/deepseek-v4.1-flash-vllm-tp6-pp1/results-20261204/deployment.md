# 部署记录：DeepSeek-V4.1-Flash TP6 / RTX PRO 6000 / results-20261204

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 脚本起跑时刻 | **缺失**（脚本未记录，仓库无 `finished` 文件） | — |
| 服务进程首条日志 | 2026-12-04 14:34:36（容器内时钟，无时区标注） | `server.log:1` |
| API 就绪（Application startup complete） | 2026-12-04 14:45:12 之后（该行无时间戳，前一条 `init engine` 为 14:45:12） | `server.log:405`、`server.log:447` |
| 首个压测请求 | 14:45:25 起的 loggers 行（首个 decode 窗口） | `server.log:464` |
| 最后一条引擎状态行 | 2026-12-04 14:50:35 | `server.log:1058` |
| 测试结束时刻 | **缺失**（无 `Finished` 行、无 `finished` 文件） | — |
| manifest 创建时刻 | 2026-12-04T14:45:16.959354Z | `results/manifest.json` `created_utc` |

说明：`server.log` 内时间戳为容器内本地时间，格式 `MM-DD HH:MM:SS`，**不带时区**；
`manifest.json` 的 `created_utc` 带 `Z`。两者相差约 14:45:16 vs 14:45:25 属同一时段，
但不能据此断定容器时区为 UTC。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run`（非 compose、非 k8s） | `ds41-tp6-maint.sh` |
| 服务容器名 | `ds41-tp6-test-1204` | `ds41-tp6-maint.sh:6` |
| 客户端容器名 | `ds41-tp6-benchmark-1204` | `ds41-tp6-maint.sh:7` |
| 镜像 | `sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `ds41-tp6-maint.sh:5` |
| 端口 | 宿主机 `127.0.0.1:48161` → 容器 `8000` | `ds41-tp6-maint.sh` |
| 容器 label | `ds41.run=<run_dir>` | `ds41-tp6-maint.sh` |
| 客户端 SHA-256 | `e8c75b34e5ecbf1f0aca99cb1dfe9660f3838bbc79b81369321db80dbb5e5faa`（llm_decode_bench.py v0.7.9） | `results/manifest.json` `benchmark` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | aiserver03 `10.10.80.30` | `../../README.md:28` |
| 卡型与数量 | 6 × RTX PRO 6000 Blackwell Server Edition 96GB（SM120，PCIe 无 NVLink） | 同记录 `peak-20261204/README.md:5` |
| 驱动版本 | 580.178.04 | 同记录 `peak-20261204/README.md:6` |
| 每卡总显存 | 94.97 GiB（启动日志 `Free memory on device (93.08/94.97 GiB)`） | `server.log` |

注意：本轮自身的 `server.log` / 脚本**没有**记录卡型名称与驱动版本，上表卡型与驱动
取自同一记录目录下 peak 轮的 README（同一台机、同日），属**跨轮引用**而非本轮直接证据。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data2/DeepSeek-V4.1-Flash` | `ds41-tp6-maint.sh` |
| 容器内挂载 | `/models/DeepSeek-V4.1-Flash`，只读（`:ro`） | `ds41-tp6-maint.sh` |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `ds41-tp6-maint.sh` |
| 编译缓存卷 | `$run_dir/cache:/cache` | `ds41-tp6-maint.sh` |

## 关键启动参数（取自本轮 `server.log` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/models/DeepSeek-V4.1-Flash` |
| `served_model_name` | `DeepSeek-V4.1-Flash` |
| `tensor_parallel_size` | **6** |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，即为默认值；本轮未显式设置） |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | 131072 |
| `max_num_seqs` | **32** |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | 0.95 |
| `block_size` / `swa_block_size` | 256 / 128 |
| `max_cudagraph_capture_size` | 128 |
| `attention_backend` / `moe_backend` / `linear_backend` | B12X / b12x / b12x |
| `prefill_compute_share` | 0.4 |
| `load_format` / `safetensors_load_strategy` | `instanttensor` / `lazy` |
| `tokenizer_mode` / `reasoning_parser` / `tool_call_parser` | `deepseek_v41`（三者相同） |
| 推测解码 | `dspark`，`num_speculative_tokens=7`，`draft_tensor_parallel_size=6`，`enable_adaptive_verification=true`，`adaptive_verification_cost_scale=0.5`，`draft_sample_method=greedy` |
| Engram | `EngramConfig(cpu_offload=False, embedding_across_dp=False, dp_shared_memory=False, table_memory='ram', disk_resident_scales=False, projection_tp=False)` |

脚本侧环境变量（`ds41-tp6-maint.sh`）：`PROFILE=ds41-flash`、
`HARDWARE_PROFILE=rtx-pro-6000-pcie`、`TP=6`、`PORT=8000`、`B12X_AUTOTUNE=0`、
`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0`、`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0`。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | 404.60 s | `server.log:405` |
| `/v1/models` 校验 | 通过（含 `DeepSeek-V4.1-Flash`） | `ds41-tp6-maint.sh` 断言 + 本目录无 `models.json` |
| 冒烟 | 通过（`smoke.json` 有非空文本） | `smoke.json` |
| GPU KV cache | **14,409,722 tokens**；131,072 tokens/请求时最大并发 **109.94x** | `server.log:295` |
| 每卡可用 KV 显存 | 35.08 GiB（TP0 报告，其余 rank 35.06–35.08） | `server.log:293` |
| 权重+非 torch 占用 | 52.84 GiB/卡 | `server.log` `Free memory on device` 行 |
| 峰值激活 / CUDA graph | 0.80 GiB / 1.68–1.70 GiB | 同上 |
| Engram 主机内存映射 | 188.83 GiB packed tables across TP6，主机可用 1447.78 GiB，预留 4 GiB | `server.log:28` |
| PCIe all-reduce | `algorithm=oneshot, one-shot max=0, fused max=0, two-shot bf16 max=off, DMA min=6291456` | `server.log` |

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 脚本只在两处读显存，且都没有落盘：

- 腾退阶段轮询 `nvidia-smi --query-gpu=memory.used`，仅用于判断是否全 0，未保存输出
  （`ds41-tp6-maint.sh:79`）。
- 收尾阶段打印一次 `nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv`
  到标准输出（`ds41-tp6-maint.sh:48`），但本轮**没有** `maintenance.log`，该输出未归档。

因此本轮无任何整卡显存占用数值。仅有上表 vLLM 启动自报的分配量（权重、激活、
CUDA graph、KV），这些**不是**整卡总占用，不能当作显存占用采样使用。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

## 腾退与恢复

| 项 | 值 | 证据 |
|---|---|---|
| 校验的 deployment | `cg-local/d-705400127`、`cg-local/d-769001443`、`cg-tenant/d-20`，均要求 `1/1` | `ds41-tp6-maint.sh:8`、`:52` |
| 停用的 singlenodedeployment | `d-705400127-v1`、`d-769001443-v1`、`d-705400127-v2`、`d-769001443-v2`（`spec.enabled=false`） | `ds41-tp6-maint.sh:9`、`:66` |
| 缩容 | `cg-tenant/d-20` → replicas 0 | `ds41-tp6-maint.sh:70` |
| 恢复机制 | `trap restore EXIT` + `trap 'exit 130' INT TERM` | `ds41-tp6-maint.sh:64` |
| 恢复结果 | **缺失**（无 `Finished` 行、无 `finished` 文件、无 `maintenance.log`） | — |
| 测试前 deployment 快照 | **缺失**（脚本会写 `<name>-before.json`，但本目录无这些文件） | — |

## 本轮测试配置（供对照）

`--suite legacy --rounds 1 --kv-budget 14409722`，host `http://127.0.0.1:48161`，
并发 `1,2,4,8,16,32`，`results/manifest.json` 中 2 个 job（decode + prefill）
`exit_code` 均为 0。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `finished` 文件、无 `Finished` 行）。
2. 四个时点的 `nvidia-smi` 显存采样（本轮无 `maintenance.log`，收尾输出未归档）。
3. 恢复结果与退出码（`work_exit` / `restore_exit`）。
4. 测试前 deployment 快照 `*-before.json`。
5. `pipeline_parallel_size` 的显式取值（`non-default args` 未列出）。
6. `models.json`（脚本写入后未保留在本目录）。
7. 卡型名称与驱动版本的本轮直接证据（现为跨轮引用 peak 轮 README）。
