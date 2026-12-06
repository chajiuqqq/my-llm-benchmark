# 部署记录：DeepSeek-V4-Flash-Vision-Exp TP2 / RTX PRO 6000 / v1（GPU4/5，端口 48010）

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

**状态：已停止。** 本轮为 v1，后续 v2 见
`../pro6000-deepseek-v4-flash-vision-vllm-tp2-pp1/deployment.md`（GPU0/1、端口 48000、8 槽）。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 服务进程首条日志 | 11-03 03:15:20（容器内时钟，无时区） | `evidence/startup.log:1` |
| auto-fit 完成 | 11-03 03:25:29 | `evidence/startup.log:248` |
| `init engine` 完成 | 11-03 03:31:32，耗时 864.70 s | `evidence/startup.log:372` |
| API 就绪 | 03:31:32 之后（该行无时间戳） | `evidence/startup.log:413` |
| manifest 创建时刻 | 20261103T034230.719863Z | `results/quick-20261103/manifest.json` `created_utc` |
| 首个 decode 结果 | 2026-11-03T03:44:55.604618 | `results/quick-20261103/decode.json` |
| decode 4k | 2026-11-03T03:47:16.475267 | `results/quick-20261103/decode-4k.json` |
| decode 32k | 2026-11-03T03:49:47.188520 | `results/quick-20261103/decode-32k.json` |
| decode 128k | 2026-11-03T03:52:46.477336 | `results/quick-20261103/decode-128k.json` |
| prefill | 2026-11-03T03:54:16.330421 | `results/quick-20261103/prefill.json` |
| 脚本起跑时刻 | **缺失**（`deploy.sh` / `bench.sh` 未记录时间戳） | — |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |
| 服务停止时刻 | **缺失**（README 记「已停止」，无执行记录） | — |

共享流程测试窗口约 03:44:55 → 03:54:16。`metadata.timestamp` 不带时区后缀；
`created_utc` 带 `Z`，本轮无其它带时区证据。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run`（非 compose、非 k8s） | `deploy.sh` |
| 容器名 | `ds4-vision-tp2-45-20261103` | `deploy.sh`；`config.json` |
| 镜像 | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `deploy.sh`；`config.json` |
| 镜像 tag | `karmic-kraken-beta-20260922-3221ccacf71002ea` | `config.json` |
| GPU | `--gpus "device=4,5"` | `deploy.sh` |
| 端口 | `48010`（`--network host`） | `deploy.sh`；`config.json` |
| 重启策略 | **`no`**（测试部署，不随主机重启拉起） | `deploy.sh`；`config.json` |
| runtime 卷 | `ds4-vision-tp2-45-runtime`（**本轮为全新卷**，故首次全量编译） | `deploy.sh`；`config.json` |
| 容器 ID / 启动时刻 | **缺失**（无 `container.json`） | — |
| 重启次数 / OOM | **缺失**（无容器状态证据） | — |
| 压测工具 | `benchmark/run.py` → `llm_decode_bench.py` v0.7.9，`docker exec` 入容器 | `bench.sh`；`manifest.json` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `pindev@10.10.80.30`（aiserver03） | `README.md` |
| 使用 GPU | GPU4/5 | `deploy.sh`；`config.json` |
| 每卡总显存 | 94.97 GiB | `evidence/startup.log` `Free memory on device (…/94.97 GiB)` |
| 卡型全称 | **缺失**（本记录无 `nvidia-smi` 快照） | — |
| 驱动版本 | **缺失**（本记录无 `nvidia-smi` 快照） | — |
| 功耗上限 | **缺失** | — |

**同卡邻居（重要）**：GPU4 上另有 `bge-m3` 嵌入服务，约 2.5 GiB 占用，全程在线。
这是本轮把 `GPU_MEMORY_UTILIZATION` 从 profile 默认 0.975 降到 0.95 的原因。
`evidence/startup.log:365` 显示 GPU4 启动时可用 90.64 GiB，GPU5 为 93.15 GiB
（差值即 bge-m3 占用）。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data2/DeepSeek-V4-Flash-Vision-Exp` | `deploy.sh`；`config.json` |
| 容器内挂载 | `/model`，只读 | `deploy.sh` |
| Revision | `6821d6ad3681a4b137b066b76094fa82ebd0a380`（与 profile 固定 revision 一致） | `config.json`；`README.md` |
| HF 缓存挂载 | `/root/.cache/huggingface` → 同路径 | `deploy.sh` |
| bench client 挂载 | `/home/pindev/bench-client` → `/opt/lil/bench`，只读 | `deploy.sh` |
| 离线开关 | **缺失**（`deploy.sh` 未设 `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`） | — |

## 关键启动参数（取自 `evidence/startup.log` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/model` |
| `served_model_name` | `DeepSeek-V4-Flash-Vision-Exp` |
| `tensor_parallel_size` | **2** |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，本轮未显式设置） |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | `-1`（auto；auto-fit 后降为 **814,336**） |
| `max_num_seqs` | **4** |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | **0.95** |
| `block_size` | 256 |
| `max_cudagraph_capture_size` | **16**（auto 解析） |
| `attention_backend` / `moe_backend` | B12X / b12x |
| `load_format` | `instanttensor` |
| `tokenizer_mode` / `reasoning_parser` / `tool_call_parser` | `deepseek_v4`（三者相同） |
| 推测解码 | `dspark`，`num_speculative_tokens=3`，`draft_sample_method=probabilistic` |
| Engram | **缺失**（本轮 `non-default args` 未提取到 `engram_config`） |

`prefill_policy` / `prefill_compute_share` / `max_parallel_prefills` /
`override_generation_config` / `linear_backend` / `swa_block_size` 本轮未提取到，标为缺失。
（v2 才显式设置调度三元组与 16k 输出上限。）

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | 864.70 s（全新卷首次全量编译） | `evidence/startup.log:372` |
| 启动到就绪 | 约 16 分钟 | `README.md` |
| auto-fit | `reduced from 1048576 to 814336 to fit in available GPU memory (6.1 GiB available for KV cache)` | `evidence/startup.log:248` |
| GPU KV cache | **814,460 tokens**；814,336 tokens/请求时最大并发 **1.00x** | `evidence/startup.log:249` |
| 每卡可用 KV 显存 | 6.1 GiB | `evidence/startup.log:245` |
| 权重+非 torch 占用 | 82.62–82.63 GiB/卡 | `evidence/startup.log:365`、`:368` |
| 峰值激活 / CUDA graph | 1.24 GiB / 0.14 GiB | 同上 |
| 每卡启动时可用显存 | GPU4 90.64 / GPU5 93.15（共 94.97 GiB） | 同上 |
| PCIe all-reduce | `algorithm=oneshot, one-shot max=65536, fused max=86016, two-shot bf16 max=off, DMA min=6291456` | `evidence/startup.log:64` |
| 冒烟 | 4/4 通过（capital / arithmetic / instruction / vision） | `config.json` `smoke_test` |
| 图片输入专项 | 4/4 通过（108 / 312 多模态 token） | `results/vision-input-20261103.json` |

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 本记录无 `gpu.csv`、无 `hardware.txt`。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

`README.md` 记载「部署后 GPU4 空余从 ~95G 降到 ~2G 余量、GPU5 约 3.5G 余量」，
这是 README 记载值，**无对应采样文件**。`evidence/startup.log` 的
`Free memory on device` 等是 vLLM 启动自报分配量，**不是**整卡总占用。

## 腾退与恢复

| 项 | 值 | 证据 |
|---|---|---|
| 是否涉及 k8s 腾退 | **证据未显示**：无 `maintenance.log`、无 `*-before.json` | — |
| 同机其他服务 | GPU0/1（ds4-0731）、GPU2（qwen3-8b）、GPU3（qwen3.8-27b）未受干扰；GPU4 上 bge-m3 保持在线 | `README.md` |
| 服务停止 | 已停止（**无停止时刻记录**） | `README.md` |
| 恢复 | 不适用（本轮为测试部署，`--restart no`，未接管其他服务端口） | — |
| 旧容器改名机制 | `deploy.sh` 会把同名旧容器改名为 `<name>-prev-<UTC 时间戳>` | `deploy.sh` |

## 本轮测试配置（供对照）

`benchmark/run.py --suite full --rounds 1`，并发 `1,2,4`，`--kv-budget 814460`，
`--model-context-limit 814336`，`--max-tokens 8192`，host `http://127.0.0.1:48010`。
`manifest.json` 共 5 个 job（4 个 decode + 1 个 prefill），`exit_code` 全部为 0。

并发上限取 C4：`MAX_NUM_SEQS=4` 只有 4 个解码槽，跑 C8 时服务端
`running_reqs` 到不了 8，warmup 会空等 600 s 后判 INVALID。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `Finished` 行）。
2. 服务停止时刻（README 记「已停止」，无执行记录）。
3. 四个时点的 `nvidia-smi` 显存采样（本记录无任何整卡快照）。
4. 卡型全称、驱动版本、功耗上限。
5. 容器 ID、容器启动时刻、重启次数、OOM 状态（无 `container.json`）。
6. `pipeline_parallel_size`、`engram_config`、`prefill_policy`、
   `prefill_compute_share`、`max_parallel_prefills`、`override_generation_config`、
   `linear_backend`、`swa_block_size` 的本轮取值。
7. `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`（`deploy.sh` 未设置）。
