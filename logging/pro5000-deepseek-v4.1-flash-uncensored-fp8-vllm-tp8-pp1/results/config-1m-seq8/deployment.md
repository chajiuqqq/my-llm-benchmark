# 部署记录：DeepSeek-V4.1-Flash-UNCENSORED-FP8 TP8 / RTX PRO 5000 / 1M 上下文（8 slots）

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

**状态：本轮只做了部署 + 就绪检查 + 冒烟，没有跑性能测试。**
性能数据（`../decode-*.json` / `../prefill-*.json`）属于**另一套配置**（131072 / 32 slots），
见 `../deployment.md`，不可与本轮混用。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 服务进程首条日志 | 11-11 03:12:55（容器内时钟，无时区） | `startup.log:1` |
| `init engine` 完成 | 11-11 03:22:11，耗时 286.34 s | `startup.log` |
| API 就绪 | 03:22:11 之后（该行无时间戳） | `startup.log` |
| `/v1/models` 创建时间戳 | `created=1794367350`（Unix 秒） | `models.json` |
| 脚本起跑时刻 | **缺失**（无脚本时间戳） | — |
| 测试结束时刻 | **缺失**（无 `Finished` 行；本轮无性能测试） | — |

`/v1/models` 的 `created=1794367350` 换算为 2026-11-11T03:22:30Z，与 `startup.log`
的 03:22:11 就绪时刻吻合，可作为本轮**唯一带时区**的时间证据。

本轮启动（03:12:55）到就绪（03:22:11）约 9 分钟，快于 131072 轮的约 43 分钟
（`init engine` 286.34 s vs 2321.71 s），因为复用了已编译缓存。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | docker compose（远端 `/home/devv/ds41-uncensored-tp8`） | `../../README.md` |
| 容器名 | `ds41-uncensored-tp8` | `../../compose.yaml` |
| 镜像 | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `../../compose.yaml` |
| 端口 | `network_mode: host`，`PORT=8000` | `../../compose.yaml` |
| 容器 ID / 启动时刻 | **缺失**（无 `container.json`） | — |
| 重启次数 / OOM | **缺失**（本轮无容器状态证据；README 仅记 131072 轮为 0） | — |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `devv@100.110.78.23` | `../../README.md` |
| 卡型与数量 | 8 × NVIDIA RTX PRO 5000 72GB Blackwell | `../../hardware.txt` |
| 驱动版本 | 595.99.02 | `../../hardware.txt`（采集于 01:45:39+00:00，**早于本轮**） |
| 每卡总显存 | 73415 MiB | 同上 |

注：`../../hardware.txt` 采集时刻早于本轮启动（03:12），属同机同日快照，非本轮采样。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data/DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8` | `../../compose.yaml` |
| 容器内挂载 | `/models/DeepSeek-V4.1-Flash`，只读 | `../../compose.yaml` |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `../../compose.yaml` |
| 持久缓存 | `/data/ds41-uncensored-tp8/cache` → `/cache`（**复用**，故启动快） | `../../compose.yaml` |

## 关键启动参数（取自本轮 `startup.log` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/models/DeepSeek-V4.1-Flash` |
| `served_model_name` | `DeepSeek-V4.1-Flash-UNCENSORED` |
| `tensor_parallel_size` | **8** |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，本轮未显式设置） |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | **1048576** |
| `max_num_seqs` | **8** |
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

相对 131072 轮的**配置差异**：`max_model_len` 131072 → **1048576**、
`max_num_seqs` 32 → **8**。`../../compose.yaml` 当前内容与本轮一致。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | 286.34 s | `startup.log` |
| `/v1/models` | 200，`max_model_len=1048576` | `models.json` |
| GPU KV cache | **11,371,288 tokens**；1,048,576 tokens/请求时最大并发 **10.84x** | `startup.log` |
| 每卡可用 KV 显存 | 11.72 GiB | `startup.log` |
| 权重+非 torch 占用 | 53.59 GiB/卡 | `startup.log` `Free memory on device` |
| 峰值激活 / CUDA graph | 0.80 GiB / 1.56–1.57 GiB | 同上 |
| 每卡启动时可用显存 | 69.53 / 71.12 GiB | 同上 |
| Engram 主机内存映射 | 188.83 GiB packed tables across TP8，主机可用 986.02 GiB，预留 4 GiB | `startup.log` |
| PCIe all-reduce | `algorithm=oneshot, one-shot max=0, fused max=0, two-shot bf16 max=off, DMA min=6291456` | `startup.log` |
| 冒烟 | 通过（短请求返回 703） | `smoke.json`；`../../README.md` |

**未实测**：`../../README.md` 明确「未实测完整 1M 输入或 8 路满长请求」，
10.84x 是引擎估算并发容量，不是实测。

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 本目录无 `gpu.csv`；
`../../hardware.txt` 无 `memory.used` 列，且采集于本轮之前。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失**（`hardware.txt` 早于本轮且无 `memory.used`） |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失**（本轮无性能测试） |
| 测试结束且容器清理后 | **缺失** |

`startup.log` 的 `Free memory on device` 等是 vLLM 启动自报分配量，**不是**整卡总占用。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 是否涉及腾退 | **证据未显示**：无 k8s 腾退/恢复脚本、无 `maintenance.log`、无 `*-before.json` |
| 恢复结果 | 不适用（未执行腾退） |

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（本轮无性能测试，无 `Finished` 行）。
2. 四个时点的 `nvidia-smi` 显存采样。
3. 容器 ID、容器启动时刻、重启次数、OOM 状态（无 `container.json`）。
4. `pipeline_parallel_size` 显式取值（`non-default args` 未列出）。
5. 本轮无性能数据；1M 满长输入与 8 路满长并发**未实测**。
