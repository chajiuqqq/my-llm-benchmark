# 部署记录：DeepSeek-V4-Flash-Vision-Exp TP2 / RTX PRO 6000 / v2（GPU0/1，端口 48000）

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 服务进程首条日志 | 11-03 06:11:13（容器内时钟，无时区） | `evidence/startup.log:1` |
| `init engine` 完成 | 11-03 06:20:33，耗时 483.74 s | `evidence/startup.log:311` |
| API 就绪 | 06:20:33 之后（该行无时间戳） | `evidence/startup.log:352` |
| manifest 创建时刻 | 20261103T062839.319600Z | `results/quick-20261103/manifest.json` `created_utc` |
| 首个 decode 结果 | 2026-11-03T06:31:47.869806 | `results/quick-20261103/decode.json` |
| decode 4k | 2026-11-03T06:34:55.021599 | `results/quick-20261103/decode-4k.json` |
| decode 32k | 2026-11-03T06:38:02.585058 | `results/quick-20261103/decode-32k.json` |
| decode 128k | 2026-11-03T06:41:10.397245 | `results/quick-20261103/decode-128k.json` |
| prefill | 2026-11-03T06:42:45.309063 | `results/quick-20261103/prefill.json` |
| TTFT 探测（8k/200k/500k） | **缺失**（`ttft-c1-*.json` 无时间戳字段） | `results/ttft-c1-long.json` |
| 脚本起跑时刻 | **缺失**（`deploy.sh` / `bench.sh` 未记录时间戳） | — |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |

共享流程测试窗口约 06:31:47 → 06:42:45。`metadata.timestamp` 与 `created_utc`
均**不带时区后缀**（`created_utc` 带 `Z`），本轮无其它带时区证据。

TTFT 探测（`ttft_probe.py`）与共享流程测试的先后顺序**无法从证据确定**：
`ttft-c1-*.json` 只有 `concurrency` / `metric` / `results`，无时间戳。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run`（非 compose、非 k8s） | `deploy.sh` |
| 容器名 | `ds4-vision-tp2-01-20261103` | `deploy.sh`；`config.json` |
| 镜像 | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `deploy.sh`；`config.json` |
| GPU | `--gpus "device=0,1"` | `deploy.sh` |
| 端口 | `48000`（`--network host`） | `deploy.sh`；`config.json` |
| 重启策略 | `unless-stopped` | `deploy.sh`；`config.json` |
| runtime 卷 | `ds4-vision-tp2-45-runtime`（**复用 v1 的 JIT 缓存**） | `deploy.sh`；`config.json` |
| 容器 ID / 启动时刻 | **缺失**（无 `container.json`） | — |
| 重启次数 / OOM | **缺失**（无容器状态证据） | — |
| 压测工具 | `benchmark/run.py` → `llm_decode_bench.py`，`docker exec` 入容器 | `bench.sh`；`manifest.json` job 命令 |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `pindev@10.10.80.30`（aiserver03） | `README.md` |
| 卡型与数量 | 2 × RTX PRO 6000（GPU0/1，NUMA0） | `README.md`；`deploy.sh` |
| 驱动版本 | **缺失**（本记录无 `nvidia-smi` 快照、无 `hardware.txt`） | — |
| 每卡总显存 | 94.97 GiB | `evidence/startup.log` `Free memory on device (93.15/94.97 GiB)` |
| 功耗上限 | **缺失** | — |

注：同机其他记录（`pro6000-deepseek-v4.1-flash-vllm-tp6-pp1`）记驱动 580.178.04、
卡型为 RTX PRO 6000 Blackwell Server Edition 96GB，但那是 2026-12-04 的记录，
**不能作为本轮（2026-11-03）的证据**。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data2/DeepSeek-V4-Flash-Vision-Exp` | `deploy.sh`；`config.json` |
| 容器内挂载 | `/model`，只读 | `deploy.sh` |
| Revision | `6821d6ad3681a4b137b066b76094fa82ebd0a380` | `config.json` |
| HF 缓存挂载 | `/root/.cache/huggingface` → 同路径 | `deploy.sh` |
| 离线开关 | **缺失**（`deploy.sh` 未设 `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`） | — |
| bench client 挂载 | `/home/pindev/bench-client` → `/opt/lil/bench`，只读 | `deploy.sh` |

## 关键启动参数（取自 `evidence/startup.log` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/model` |
| `served_model_name` | `DeepSeek-V4-Flash-Vision-Exp` |
| `tensor_parallel_size` | **2** |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，本轮未显式设置） |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | `-1`（auto；日志确认 auto-fit 后为 **1,048,576**） |
| `max_num_seqs` | **8** |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | **0.965** |
| `block_size` | 256 |
| `max_cudagraph_capture_size` | **32**（解析为 `[1, 2, 4, 8, 16, 24, 32]`） |
| `attention_backend` / `moe_backend` | B12X / b12x |
| `prefill_compute_share` | `auto` |
| `prefill_policy` / `max_parallel_prefills` | `decode-aware` / `auto` |
| `load_format` | `instanttensor` |
| `tokenizer_mode` / `reasoning_parser` / `tool_call_parser` | `deepseek_v4`（三者相同） |
| 推测解码 | `dspark`，`num_speculative_tokens=3`，`draft_sample_method=probabilistic` |
| `override_generation_config` | `{'temperature': 1.0, 'top_p': 0.95, 'max_new_tokens': 16384}` |
| Engram | **缺失**（本轮 `non-default args` 未提取到 `engram_config`） |

`linear_backend`、`swa_block_size` 本轮未提取到，标为缺失。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | 483.74 s（复用 v1 JIT 卷；v1 约 997 s） | `evidence/startup.log:311`；`config.json` |
| `/v1/models` | 200，`max_model_len=1048576` | `manifest.json` `model_context_limit` |
| GPU KV cache | **1,104,453 tokens**；1,048,576 tokens/请求时最大并发 **1.05x** | `evidence/startup.log:189` |
| auto-fit | `full model context length 1048576 fits in available GPU memory` | `evidence/startup.log:188` |
| 每卡可用 KV 显存 | 7.32 GiB | `evidence/startup.log:186` |
| 权重+非 torch 占用 | 82.65 GiB/卡 | `evidence/startup.log:304` |
| 峰值激活 / CUDA graph | 1.25 GiB / 0.29–0.30 GiB | `evidence/startup.log:304`、`:307` |
| 每卡启动时可用显存 | 93.15 / 94.97 GiB | 同上 |
| PCIe all-reduce | `algorithm=oneshot, one-shot max=65536, fused max=86016, two-shot bf16 max=off, DMA min=6291456` | `evidence/startup.log:64` |
| 冒烟 | 4/4 通过（文本 3 + 图片 1） | `config.json` `smoke_test` |
| 图片输入专项 | 4/4 通过（108 / 312 多模态 token） | `results/vision-input-20261103.json` |
| 16k 输出上限 | 请求 `max_tokens=20000` → 实际 16384、`finish=length` | `config.json` `output_cap_check` |

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 本记录无 `gpu.csv`、无 `hardware.txt`、
无 `nvidia-smi` 快照。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

`evidence/startup.log` 的 `Free memory on device (93.15/94.97 GiB)` 等是 vLLM
启动自报的分配量，**不是**整卡总占用，不能替代 `nvidia-smi` 采样。

## 腾退与恢复

| 项 | 值 | 证据 |
|---|---|---|
| 是否涉及 k8s 腾退 | **证据未显示**：无 `maintenance.log`、无 `*-before.json` | — |
| 接管端口 | 停止（**未删除**）`ds4-0731-kk-tp2-u965-20261011`，占用其 GPU0/1 与端口 48000 | `README.md`；`config.json` `notes` |
| 恢复方式 | `docker stop ds4-vision-tp2-01-20261103` + `docker start ds4-0731-kk-tp2-u965-20261011` | `README.md` 运维段 |
| 恢复是否已执行 | **缺失**（无执行记录） | — |
| 旧容器改名机制 | `deploy.sh` 会把同名旧容器改名为 `<name>-prev-<UTC 时间戳>` | `deploy.sh` |

## 本轮测试配置（供对照）

`benchmark/run.py --suite full --rounds 1`，并发 `1,2,4,8`，`--kv-budget 1104453`，
`--model-context-limit 1048576`，`--max-tokens 8192`，host `http://127.0.0.1:48000`。
`manifest.json` 共 5 个 job（4 个 decode + 1 个 prefill），`exit_code` 全部为 0。

**128k/C8 为 INVALID**：`8 × (131072 + 8192) = 1,114,112 > 1,104,453`（超 0.9%），
工具按 KV 超预算跳过并记入 manifest；这是容量边界，不是部署故障。

另有 `ttft_probe.py` 独立测 8k/200k/500k TTFT（非共享流程口径），结果在
`results/ttft-c1-long.json` / `ttft-c1-8k.json`，**无时间戳**。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `Finished` 行）。
2. `ttft-c1-*.json` 的时间戳，及其与共享流程测试的先后顺序。
3. 四个时点的 `nvidia-smi` 显存采样（本记录无任何整卡快照）。
4. 驱动版本、卡型全称、功耗上限（本记录无 `nvidia-smi` 证据）。
5. 容器 ID、容器启动时刻、重启次数、OOM 状态（无 `container.json`）。
6. `pipeline_parallel_size`、`engram_config`、`linear_backend`、`swa_block_size` 的本轮取值。
7. `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`（`deploy.sh` 未设置）。
8. 端口 48000 接管后是否已恢复 `ds4-0731` 文本服务（无执行记录）。
