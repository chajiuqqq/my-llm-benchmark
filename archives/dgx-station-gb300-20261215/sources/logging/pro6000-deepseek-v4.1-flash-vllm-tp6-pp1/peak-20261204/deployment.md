# 部署记录：DeepSeek-V4.1-Flash TP6 / RTX PRO 6000 / peak-20261204

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 脚本起跑时刻 | **缺失**（脚本未记录，仓库无 `finished` 文件） | — |
| 服务进程首条日志 | 2026-12-04 16:44:24（容器内时钟，无时区标注） | `server.log:1` |
| `init engine` 完成 | 2026-12-04 17:02:34，耗时 863.77 s | `server.log:451` |
| API 就绪（Application startup complete） | 17:02:34 之后（该行无时间戳） | `server.log:493` |
| 首个压测请求 | 17:02:40 起的请求日志（首个 decode 窗口） | `server.log:495` |
| 最后一条引擎状态行 | 2026-12-04 17:24:47 | `server.log` 末段 |
| manifest 创建时刻 | 2026-12-04T17:02:40.257661Z | `results/manifest.json` `created_utc` |
| 测试结束时刻 | **缺失**（无 `Finished` 行、无 `finished` 文件） | — |
| README 记载的收尾时刻 | `2026-12-04T17:29:00+00:00`，`work_exit=0 restore_exit=0` | `README.md:108` |

关于收尾时刻：`README.md:108` 引用了 `Finished 2026-12-04T17:29:00+00:00
work_exit=0 restore_exit=0`，但本目录 `maintenance.log` 在恢复阶段**被截断**——
最后一行是 `Waiting for deployment "d-705400127" rollout to finish: 0 of 1 updated
replicas are available...`，既无 `Finished` 行也无 `finished` 文件。因此该时刻与退出码
属**README 记载、原始日志缺失**，不能作为日志级证据。

`server.log` 内时间戳为容器内本地时间，格式 `MM-DD HH:MM:SS`，**不带时区**。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run`（非 compose、非 k8s） | `ds41-tp6-peak.sh` |
| 服务容器名 | `ds41-tp6-peak-1204` | `ds41-tp6-peak.sh:6` |
| 客户端容器名 | `ds41-tp6-peak-bench-1204` | `ds41-tp6-peak.sh:7` |
| 镜像 | `sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `ds41-tp6-peak.sh:5` |
| 端口 | 宿主机 `127.0.0.1:48162` → 容器 `8000` | `ds41-tp6-peak.sh` |
| 容器 label | `ds41.run=<run_dir>` | `ds41-tp6-peak.sh` |
| 客户端 SHA-256 | `e8c75b34e5ecbf1f0aca99cb1dfe9660f3838bbc79b81369321db80dbb5e5faa`（v0.7.9） | `results/manifest.json` `benchmark` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | aiserver03 `10.10.80.30` | `README.md:5` |
| 卡型与数量 | 6 × RTX PRO 6000 Blackwell Server Edition 96GB（SM120，PCIe 无 NVLink） | `README.md:5` |
| 驱动版本 | 580.178.04 | `README.md:6` |
| 每卡总显存 | 94.97 GiB（`Free memory on device (93.08/94.97 GiB)`） | `server.log` |

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data2/DeepSeek-V4.1-Flash` | `ds41-tp6-peak.sh` |
| 容器内挂载 | `/models/DeepSeek-V4.1-Flash`，只读（`:ro`） | `ds41-tp6-peak.sh` |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `ds41-tp6-peak.sh` |
| 编译缓存卷 | `$run_dir/cache:/cache` | `ds41-tp6-peak.sh` |

## 关键启动参数（取自本轮 `server.log` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/models/DeepSeek-V4.1-Flash` |
| `served_model_name` | `DeepSeek-V4.1-Flash` |
| `tensor_parallel_size` | **6** |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，本轮未显式设置） |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | 131072 |
| `max_num_seqs` | **128**（本轮相对 `results-20261204` 的唯一改动） |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | 0.95 |
| `block_size` / `swa_block_size` | 256 / 128 |
| `max_cudagraph_capture_size` | 128 |
| `attention_backend` / `moe_backend` / `linear_backend` | B12X / b12x / b12x |
| `prefill_compute_share` | 0.4 |
| `load_format` / `safetensors_load_strategy` | `instanttensor` / `lazy` |
| `tokenizer_mode` / `reasoning_parser` / `tool_call_parser` | `deepseek_v41`（三者相同） |
| 推测解码 | `dspark`，`num_speculative_tokens=7`，`draft_tensor_parallel_size=6`，`enable_adaptive_verification=true`，`adaptive_verification_cost_scale=0.5`，`draft_sample_method=greedy` |
| Engram | `table_memory='ram'`，`cpu_offload=False`，`disk_resident_scales=False`，`projection_tp=False` |

脚本侧环境变量：`PROFILE=ds41-flash`、`HARDWARE_PROFILE=rtx-pro-6000-pcie`、`TP=6`、
`PORT=8000`、`B12X_AUTOTUNE=0`、`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0`、
`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0`。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | 863.77 s | `server.log:451` |
| `/v1/models` 校验 | 通过（含 `DeepSeek-V4.1-Flash`） | `models.json` |
| 冒烟 | 通过（`smoke.json` 有非空文本） | `smoke.json` |
| GPU KV cache | **13,713,898 tokens**；131,072 tokens/请求时最大并发 **104.63x** | `server.log:331` |
| 每卡可用 KV 显存 | 33.37 GiB（TP0 报告，其余 rank 33.37–33.43） | `server.log:324` |
| 权重+非 torch 占用 | 54.45–54.46 GiB/卡 | `server.log` `Free memory on device` 行 |
| 峰值激活 / CUDA graph | 0.81 GiB / 1.74–1.80 GiB | 同上 |
| Engram 主机内存映射 | 188.83 GiB packed tables across TP6，主机可用 1449.52 GiB，预留 4 GiB | `server.log:28` |
| PCIe all-reduce | `algorithm=oneshot, one-shot max=0, fused max=0, two-shot bf16 max=off, DMA min=6291456` | `server.log` |

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 脚本只在两处读显存，且都没有落盘：

- 腾退阶段轮询 `nvidia-smi --query-gpu=memory.used`（`ds41-tp6-peak.sh:79`），
  仅用于判断 6 张卡是否全 0，未保存输出。
- 收尾阶段打印一次 `nvidia-smi --query-gpu=index,memory.used,utilization.gpu
  --format=csv`（`ds41-tp6-peak.sh:48`）。本轮 `maintenance.log` 在此之前已被截断，
  该输出未归档。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

`README.md:109` 记载「GPU 占用回到测试前的 86799 / 0 / 0 / 0 / 24397 / 24397 MiB」，
这是**恢复完成后的整卡占用**，属 README 记载、原始采样缺失；且它对应的是
「恢复后」而非上表任一要求时点（测试结束且容器清理后这一时点在恢复完成之前）。

上表 vLLM 启动自报的分配量（权重、激活、CUDA graph、KV）**不是**整卡总占用，
不能替代 `nvidia-smi` 采样。

## 腾退与恢复

| 项 | 值 | 证据 |
|---|---|---|
| 校验的 deployment | `cg-local/d-705400127`、`cg-local/d-769001443`、`cg-tenant/d-20`，均要求 `1/1` | `ds41-tp6-peak.sh:8`、`:52` |
| 停用的 singlenodedeployment | `d-705400127-v1`、`d-769001443-v1`、`d-705400127-v2`、`d-769001443-v2` | `ds41-tp6-peak.sh:9`、`:66`；`maintenance.log` 前 4 行确认已 patch |
| 缩容 | `cg-tenant/d-20` → replicas 0 | `ds41-tp6-peak.sh:70`；`maintenance.log:5` 确认 `scaled` |
| 恢复机制 | `trap restore EXIT` + `trap 'exit 130' INT TERM` | `ds41-tp6-peak.sh:64` |
| 恢复动作已启动 | 是：`maintenance.log` 尾部有 4 个版本 `patched`、`d-20 scaled`、`d-705400127` rollout 等待 | `maintenance.log:44-53` |
| 恢复完成结果 | **日志缺失**（`maintenance.log` 截断，无 `Finished` 行、无 `finished` 文件） | — |
| README 记载的恢复结果 | 三个 deployment 均 `1/1`，`work_exit=0 restore_exit=0` | `README.md:108` |
| 测试前 deployment 快照 | **缺失**（脚本会写 `*-before.json`，本目录未保留） | — |

## 本轮测试配置（供对照）

`--suite legacy --rounds 3 --kv-budget 13713898 --model-context-limit 131072
--contexts 0 --concurrency 1,2,4,8,16,32,48,64,96,128 --cell-warmup-timeout 600
--prefill-contexts 8k`，host `http://127.0.0.1:48162`。
`results/manifest.json` 中 6 个 job（3 轮 decode + 3 轮 prefill）`exit_code` 均为 0。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `finished` 文件、无 `Finished` 行）。
2. 四个时点的 `nvidia-smi` 显存采样（收尾输出因 `maintenance.log` 截断未归档）。
3. 恢复完成的日志级证据（`maintenance.log` 截断；README 的 `Finished` 与 `1/1` 无原始日志支撑）。
4. 测试前 deployment 快照 `*-before.json`。
5. `pipeline_parallel_size` 的显式取值（`non-default args` 未列出）。
