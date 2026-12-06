# 部署记录：DeepSeek-V4.1-Flash-UNCENSORED-FP8 TP8 / RTX PRO 5000 / 131072 上下文（性能轮）

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

**重要区分**：本目录有两套配置，性能数据（`decode-*.json` / `prefill-*.json`）来自
**131072 上下文 / 32 slots**；`results/config-1m-seq8/` 是后续调整的
**1048576 上下文 / 8 slots**，**无性能数据**。两者不可混用。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 硬件快照采集 | 2026-11-11T01:45:39+00:00 | `../hardware.txt` 末行 |
| 服务进程首条日志 | 11-11 02:07:17（容器内时钟，无时区） | `startup.log:1` |
| `init engine` 完成 | 11-11 02:50:27，耗时 2321.71 s | `startup.log:1104` |
| API 就绪 | 02:50:27 之后（该行无时间戳） | `startup.log:1145` |
| 首轮 decode C1 | `date=20261111-025212`，duration 12.48 s | `decode-c1.json` |
| 首轮 decode C8 | `date=20261111-025307`，duration 41.09 s | `decode-c8.json` |
| 首轮 decode C32 | `date=20261111-025439`，duration 79.19 s | `decode-c32.json` |
| 首轮 prefill 8K | `date=20261111-025456`，duration 4.18 s | `prefill-8192.json` |
| 首轮 prefill 32K | `date=20261111-025524`，duration 13.64 s | `prefill-32768.json` |
| 第二轮 decode C1 | `date=20261111-025802`，duration 12.31 s | `decode-c1-r2.json` |
| 第二轮 decode C8 | `date=20261111-025854`，duration 38.51 s | `decode-c8-r2.json` |
| 第二轮 decode C32 | `date=20261111-030023`，duration 76.37 s | `decode-c32-r2.json` |
| 脚本起跑时刻 | **缺失**（`bench.sh` 未记录时间戳） | — |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |

说明：`vllm bench serve` 的 `date` 字段格式为 `YYYYMMDD-HHMMSS`，**不带时区**；
`../hardware.txt` 末行 `2026-11-11T01:45:39+00:00` 是本目录**唯一带时区**的时间戳。
README 记日期为「2026-11-11（Asia/Taipei）」，但证据本身不足以确定 `date` 字段的时区。

首轮压测窗口约 02:52:12 → 02:55:24，第二轮 02:58:02 → 03:01:39。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | docker compose（远端 `/home/devv/ds41-uncensored-tp8`） | `../README.md` |
| 容器名 | `ds41-uncensored-tp8` | `../compose.yaml` |
| 镜像 | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `../compose.yaml` |
| 镜像 tag | `karmic-kraken-beta-20260922-3221ccacf71002ea` | `../README.md` |
| 端口 | `network_mode: host`，`PORT=8000` | `../compose.yaml` |
| 重启策略 | `unless-stopped` | `../compose.yaml` |
| 重启次数 / OOM | 0 / 无 OOM | `../README.md` |
| 容器 ID / 启动时刻 | **缺失**（无 `container.json`） | — |
| 压测工具 | `vllm bench serve`（**不是** `llm_decode_bench.py`），`docker exec` 入容器 | `../bench.sh` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `devv@100.110.78.23`（原 `10.10.43.130:22` 在密钥交换前断开） | `../README.md` |
| 卡型与数量 | 8 × NVIDIA RTX PRO 5000 72GB Blackwell | `../hardware.txt` |
| 驱动版本 | 595.99.02 | `../hardware.txt` `driver_version` 列 |
| 每卡总显存 | 73415 MiB | `../hardware.txt` `memory.total` 列 |
| 功耗上限 | 300.00 W/卡 | `../hardware.txt` `power.limit` 列 |
| GPU UUID | 8 个均已记录 | `../hardware.txt` `uuid` 列 |
| CPU / 内存 | 双路 Xeon 6515P，1 TiB RAM | `../README.md` |
| Docker 版本 | 29.9.3 | `../hardware.txt` 倒数第二行 |

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data/DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8` | `../compose.yaml` |
| 容器内挂载 | `/models/DeepSeek-V4.1-Flash`，只读 | `../compose.yaml` |
| 来源 | `dealignai/DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8`（HF） | `../README.md` |
| 分片 | 48 分片、475.250845 GiB；header data_offsets 与实际大小一致，**未做全文件哈希** | `../README.md` |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `../compose.yaml` |
| 持久缓存 | `/data/ds41-uncensored-tp8/cache` → `/cache` | `../compose.yaml` |

## 关键启动参数（取自本轮 `startup.log` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/models/DeepSeek-V4.1-Flash` |
| `served_model_name` | `DeepSeek-V4.1-Flash-UNCENSORED` |
| `tensor_parallel_size` | **8** |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，本轮未显式设置） |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | **131072** |
| `max_num_seqs` | **32** |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | 0.95 |
| `block_size` / `swa_block_size` | 256 / 128 |
| `max_cudagraph_capture_size` | 128 |
| `attention_backend` / `moe_backend` / `linear_backend` | B12X / b12x / b12x |
| `prefill_compute_share` | 0.4 |
| `load_format` / `safetensors_load_strategy` | `instanttensor` / `lazy` |
| `tokenizer_mode` / `reasoning_parser` / `tool_call_parser` | `deepseek_v41`（三者相同） |
| 推测解码 | `dspark`，`num_speculative_tokens=7`，`draft_tensor_parallel_size=8`，`enable_adaptive_verification=true`，`adaptive_verification_cost_scale=0.5`，`draft_sample_method=greedy` |
| Engram | `table_memory='ram'`，`cpu_offload=False`，`disk_resident_scales=False`，`projection_tp=False` |

容器环境变量（`../compose.yaml`）：`PROFILE=ds41-flash`、
`HARDWARE_PROFILE=rtx-pro-6000-pcie`、`TP=8`、`B12X_AUTOTUNE=1`、
`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0`、`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0`。

**注意**：`../compose.yaml` 当前写的是 `MAX_MODEL_LEN=1048576` / `MAX_NUM_SEQS=8`
（即 1M 配置）。本轮 `startup.log` 实测为 131072 / 32，说明**该 compose 已被后续配置覆盖**，
不能用来描述本轮。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| 启动到就绪 | 约 2614 秒（首次 B12X autotune 占主要时间） | `../README.md` |
| `init engine` 耗时 | 2321.71 s | `startup.log:1104` |
| `/health` | 200 | `startup.log` 末段 |
| `/v1/models` | 200，`max_model_len=131072` | `../models.json` |
| GPU KV cache | **5,218,026 tokens**；131,072 tokens/请求时最大并发 **39.81x** | `startup.log` |
| 每卡可用 KV 显存 | 12.71 GiB | `startup.log` |
| 权重+非 torch 占用 | 52.38 GiB/卡 | `startup.log` `Free memory on device` |
| 峰值激活 / CUDA graph | 0.83 GiB / 1.75–1.77 GiB | 同上 |
| 每卡启动时可用显存 | 69.53 / 71.12 GiB | 同上 |
| Engram 主机内存映射 | 188.83 GiB packed tables across TP8，主机可用 986.24 GiB，预留 4 GiB | `startup.log` |
| PCIe all-reduce | `algorithm=oneshot, one-shot max=0, fused max=0, two-shot bf16 max=off, DMA min=6291456` | `startup.log` |
| 冒烟 | 11 项功能/边界样例（`smoke.json` 为 11 元素数组） | `smoke.json` |
| 镜像核查 | vLLM `0.1.dev21691+g622912b9b.cu134`、torch `2.14.0a0+…nv26.8`、b12x 1.3.0、CUDA 13.4、SM (12,0) | `../image-check.log` |

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 本目录无 `gpu.csv` / `*-gpu.csv`。

`../hardware.txt` 是一次整卡快照，但：

- 采集时刻 2026-11-11T01:45:39+00:00，**早于服务启动（02:07）**，属「测试前」；
- **只有** `index / name / uuid / memory.total / driver_version / power.limit`，
  **没有 `memory.used`**，因此无法给出显存占用。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **部分**：有 `hardware.txt` 快照，但**无 `memory.used`** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

`../README.md` 记载「稳态显存约 70.1 GiB / 73.4 GiB」「每卡权重 50.14 GiB」，
这是 README 记载值，**无对应采样文件**。`startup.log` 中的
`Free memory on device` 等是 vLLM 启动自报分配量，**不是**整卡总占用。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 是否涉及腾退 | **证据未显示**：无 k8s 腾退/恢复脚本、无 `maintenance.log`、无 `*-before.json` |
| 恢复结果 | 不适用（未执行腾退） |

## 本轮测试配置（供对照）

`vllm bench serve`，`--dataset-name random --random-input-len 128 --random-output-len 512`，
`--ignore-eos --seed 42`，并发 1/8/32，各 `num-prompts = concurrency × 4`；
prefill 为 8192 / 32768 输入、16 输出、4 prompts。
两轮（首轮 + `-r2`），所有结果 `failed=0`。

**口径限制**：本轮用的是 `vllm bench serve`，与仓库公共流程的
`llm_decode_bench.py`（15 秒预热 / 30 秒稳态窗口 / exact `/tokenize` 校准）**口径不同**，
不能与 `pro5000-deepseek-v4.1-flash-vllm-tp8-pp1` 等记录直接对比。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `Finished` 行）。
2. `date` 字段的时区（唯一带时区证据是 `hardware.txt` 的采集时刻）。
3. 四个时点的 `nvidia-smi` 显存采样；`hardware.txt` 无 `memory.used`。
4. 容器 ID、容器启动时刻的本轮证据（无 `container.json`）。
5. `pipeline_parallel_size` 显式取值（`non-default args` 未列出）。
6. `../compose.yaml` 已被 1M 配置覆盖，无法作为本轮部署参数的直接证据（须以 `startup.log` 为准）。
