# 部署记录：DeepSeek-V4-Flash-0731 / RTX PRO 6000 / v10 KK TP2 B12X util 0.965 最后记录配置

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

**轮次说明**：回到 v2 的 TP2/GPU0/1/B12X 默认配置，仅 util 从 0.975 降为 0.965；本版本仅整理本地文件，未核验远端当前运行状态

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 脚本起跑时刻 | **缺失**（无 `finished` 文件、无脚本时间戳） | — |
| 首个结果文件时间戳 | 2026-10-11T05:47:54.534839 | `experiments/standard/decode.json` `metadata.timestamp` |
| 最后结果文件时间戳 | 2026-10-11T07:41:07.562893 | `experiments/context/cells3/ctx-256k-C1.json` `metadata.timestamp` |
| 结果文件数 | 53 | `experiments/` |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |
| 记录日期 | 2026-10-11 | `config.json` `record_dates` |

说明：结果文件 `metadata.timestamp` **不带时区后缀**；本版本无其它带时区时间证据，**具体时区无法确定**。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run`（`scripts/deploy-tp*.sh` 系列） | `../README.md`；`../scripts/` |
| 镜像 | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `config.json` |
| profile / 硬件 profile | `ds4-flash` / `rtx-pro-6000-pcie` | `config.json` |
| GPU | [0, 1] | `config.json` |
| 端口 | 48000 | `config.json` |
| 重启策略 | unless-stopped | `config.json` |
| 容器名 / ID / 启动时刻 | **缺失**（无 `container.json` / `deployment-state.json`） | — |
| 重启次数 / OOM | **缺失** | — |
| 压测工具 | `llm_decode_bench.py`（本机直接调用） | 结果 JSON `startup_diagnostics.args` |

服务地址（结果 JSON `metadata.server`）：`http://10.10.80.30:48000`。

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `pindev@10.10.80.30`（aiserver03） | `../README.md`；结果 JSON `metadata.server` |
| 使用 GPU | [0, 1] | `config.json` |
| 卡型全称 | **缺失**（本版本无 `nvidia-smi` 快照） | — |
| 驱动版本 | **缺失**（本版本无 `nvidia-smi` 快照） | — |
| 每卡总显存 / 功耗上限 | **缺失** | — |

注：同记录 v2 的 `gpu-before.txt` 记 RTX PRO 6000 Blackwell Server Edition、驱动 580.178.04、97887 MiB、600 W（2026-10-11 03:38 采集）。本版本**无**该快照，不能直接引用为证据。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 权重路径 | `/data2/DeepSeek-V4-Flash-0731` | `config.json` |
| served model name | `DeepSeek-V4-Flash-0731` | `config.json` |
| 容器内挂载 | **缺失**（本版本无容器/挂载证据） | — |
| 离线开关 | **缺失**（本版本无 env 证据） | — |

## 关键启动参数

**本版本无 vLLM 启动日志，`non-default args` 不可得。** 下表为 `config.json` 记载的**计划配置**，不是实测解析值：

| 参数 | 值 |
|---|---|
| `tp` | 2 |
| `dcp` | 1 |
| `mode` | dspark |
| `draft_tokens` | 5 |
| `gpu_memory_utilization` | 0.965 |
| `max_model_len` | 1048576 |
| `max_num_seqs` | 8 |
| `max_num_batched_tokens` | 4096 |
| `max_cudagraph_capture_size` | 48 |
| `block_size` | 256 |
| `allreduce_mode` | default |
| `tp_allreduce_backend` | ['B12X_PCIE', 'PYNCCL'] |
| `dtype` / `kv_cache_dtype` | **缺失**（`config.json` 未记；`../v2/.../resolved-profile.json` 为 bfloat16 / fp8，但那是 v2 的证据） |
| `pipeline_parallel_size` | **缺失** |
| Engram | **缺失** |
| `attention_backend` / `moe_backend` / `linear_backend` | **缺失**（`config.json` 仅记 `kernel: B12X`） |

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| GPU KV cache | **1,145,270 tokens**（`config.json` 记载） | `config.json` `reported_kv_cache_tokens` |
| 结果 JSON `--kv-budget` | 1145270 | 结果 JSON `startup_diagnostics.args.kv_budget` |
| `init engine` 耗时 | **缺失**（无启动日志） | — |
| KV 最大并发 | **缺失** | — |
| 每卡可用 KV 显存 | **缺失** | — |
| 权重 / 激活 / CUDA graph 占用 | **缺失** | — |
| Engram / PCIe all-reduce 生效值 | **缺失** | — |
| 冒烟 | `[smoke] RESULT: PASS (3/3 cases)`；`[smoke] RESULT: PASS (3/3 cases)` | `experiments/**/smoke.log` |

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 本版本无 `gpu.csv`、无 `hardware.txt`、无任何整卡快照。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

`../README.md` / `../reports/tp-sweep.md` 中的显存账（如「每 rank 约 2.4 GiB 余量」）是**报告记载值**，无对应采样文件。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 是否涉及 k8s 腾退 | **证据未显示**：无 `maintenance.log`、无 `*-before.json` |
| 恢复结果 | **缺失** |

本记录各版本共用端口 48000（v7 为 48001）与 GPU；`../reports/tp-sweep.md` 记载「现状（2026-10-11 10:30 UTC）：48000 上只跑 `ds4-0731-kk-tp2-u965-20261011`」，即 v10 为最后记录配置。

## 本轮测试配置（供对照）

共 53 个结果文件，时间戳 2026-10-11T05:47:54.534839 → 2026-10-11T07:41:07.562893。

| 文件 | 时间戳 | server | kv_budget | 并发 | 上下文 |
|---|---|---|---|---|---|
| `experiments/standard/decode.json` | 2026-10-11T05:47:54.534839 | http://10.10.80.30:48000 | 1145270 | 1,2,4,8 | 0 |
| `experiments/standard/prefill.json` | 2026-10-11T05:48:51.271399 | http://10.10.80.30:48000 | 1145270 | 1,2,4,8,16,32,64,128 | 0,16k,32k,64k,128k |
| `experiments/context/decode-ctx-mid.json` | 2026-10-11T05:55:51.546631 | http://10.10.80.30:48000 | 1145270 | 1,4 | 0,8k,32k,128k |
| `experiments/context/decode-ctx-long.json` | 2026-10-11T06:07:25.509084 | http://10.10.80.30:48000 | 1145270 | 1 | 256k,512k |
| `experiments/context/prefill-ctx.json` | 2026-10-11T06:10:37.420058 | http://10.10.80.30:48000 | 1145270 | 1,2,4,8,16,32,64,128 | 0,16k,32k,64k,128k |
| `experiments/context/re-C4-32k.json` | 2026-10-11T06:11:55.004775 | http://10.10.80.30:48000 | 1145270 | 4 | 32k |
| `experiments/context/re-C4-128k.json` | 2026-10-11T06:13:34.662338 | http://10.10.80.30:48000 | 1145270 | 4 | 128k |
| `experiments/context/re-C1-256k.json` | 2026-10-11T06:15:42.792596 | http://10.10.80.30:48000 | 1145270 | 1 | 256k |
| `experiments/context/re-C1-512k.json` | 2026-10-11T06:20:10.894551 | http://10.10.80.30:48000 | 1145270 | 1 | 512k |
| `experiments/standard/reruns/pass1.json` | 2026-10-11T06:23:46.184178 | http://10.10.80.30:48000 | 1145270 | 1,2,4,8 | 0 |
| `experiments/standard/reruns/pass2.json` | 2026-10-11T06:26:42.716885 | http://10.10.80.30:48000 | 1145270 | 1,2,4,8 | 0 |
| `experiments/context/cells/ctx-0-C1.json` | 2026-10-11T06:32:38.579648 | http://10.10.80.30:48000 | 1145270 | 1 | 0 |
| `experiments/context/cells/ctx-8k-C1.json` | 2026-10-11T06:33:40.760126 | http://10.10.80.30:48000 | 1145270 | 1 | 8k |
| `experiments/context/cells/ctx-32k-C1.json` | 2026-10-11T06:34:48.738810 | http://10.10.80.30:48000 | 1145270 | 1 | 32k |
| `experiments/context/cells/ctx-128k-C1.json` | 2026-10-11T06:36:25.112188 | http://10.10.80.30:48000 | 1145270 | 1 | 128k |
| `experiments/context/cells/ctx-256k-C1.json` | 2026-10-11T06:38:42.120072 | http://10.10.80.30:48000 | 1145270 | 1 | 256k |
| `experiments/context/cells/ctx-512k-C1.json` | 2026-10-11T06:42:47.416017 | http://10.10.80.30:48000 | 1145270 | 1 | 512k |
| `experiments/context/cells/ctx-0-C2.json` | 2026-10-11T06:43:49.593981 | http://10.10.80.30:48000 | 1145270 | 2 | 0 |
| `experiments/context/cells/ctx-8k-C2.json` | 2026-10-11T06:44:52.053720 | http://10.10.80.30:48000 | 1145270 | 2 | 8k |
| `experiments/context/cells/ctx-32k-C2.json` | 2026-10-11T06:46:04.188898 | http://10.10.80.30:48000 | 1145270 | 2 | 32k |
| `experiments/context/cells/ctx-128k-C2.json` | 2026-10-11T06:47:40.874787 | http://10.10.80.30:48000 | 1145270 | 2 | 128k |
| `experiments/context/cells/ctx-0-C4.json` | 2026-10-11T06:48:43.749749 | http://10.10.80.30:48000 | 1145270 | 4 | 0 |
| `experiments/context/cells/ctx-8k-C4.json` | 2026-10-11T06:49:50.819403 | http://10.10.80.30:48000 | 1145270 | 4 | 8k |
| `experiments/context/cells/ctx-32k-C4.json` | 2026-10-11T06:51:01.988026 | http://10.10.80.30:48000 | 1145270 | 4 | 32k |
| `experiments/context/cells/ctx-128k-C4.json` | 2026-10-11T06:52:40.174309 | http://10.10.80.30:48000 | 1145270 | 4 | 128k |
| `experiments/context/cells/ctx-256k-C4.json` | 2026-10-11T06:55:04.873351 | http://10.10.80.30:48000 | 1145270 | 4 | 256k |
| `experiments/context/cells/ctx-0-C8.json` | 2026-10-11T06:56:06.965407 | http://10.10.80.30:48000 | 1145270 | 8 | 0 |
| `experiments/context/cells/ctx-8k-C8.json` | 2026-10-11T06:57:12.458263 | http://10.10.80.30:48000 | 1145270 | 8 | 8k |
| `experiments/context/cells/ctx-32k-C8.json` | 2026-10-11T06:58:21.482521 | http://10.10.80.30:48000 | 1145270 | 8 | 32k |
| `experiments/context/cells-repeat/ctx-256k-C1.json` | 2026-10-11T07:00:49.368076 | http://10.10.80.30:48000 | 1145270 | 1 | 256k |
| `experiments/context/cells-repeat/ctx-8k-C8.json` | 2026-10-11T07:01:52.308954 | http://10.10.80.30:48000 | 1145270 | 8 | 8k |
| `experiments/context/cells-repeat/ctx-256k-C4.json` | 2026-10-11T07:04:12.617270 | http://10.10.80.30:48000 | 1145270 | 4 | 256k |
| `experiments/context/cells-repeat/ctx-0-C1.json` | 2026-10-11T07:05:14.576570 | http://10.10.80.30:48000 | 1145270 | 1 | 0 |
| `experiments/context/cells2/ctx-0-C8.json` | 2026-10-11T07:06:25.823888 | http://10.10.80.30:48000 | 1145270 | 8 | 0 |
| `experiments/context/cells2/ctx-8k-C8.json` | 2026-10-11T07:07:29.615514 | http://10.10.80.30:48000 | 1145270 | 8 | 8k |
| `experiments/context/cells2/ctx-32k-C8.json` | 2026-10-11T07:08:44.573225 | http://10.10.80.30:48000 | 1145270 | 8 | 32k |
| `experiments/context/cells2/ctx-0-C4.json` | 2026-10-11T07:09:47.344228 | http://10.10.80.30:48000 | 1145270 | 4 | 0 |
| `experiments/context/cells2/ctx-8k-C4.json` | 2026-10-11T07:10:50.419988 | http://10.10.80.30:48000 | 1145270 | 4 | 8k |
| `experiments/context/cells2/ctx-32k-C4.json` | 2026-10-11T07:12:00.154736 | http://10.10.80.30:48000 | 1145270 | 4 | 32k |
| `experiments/context/cells2/ctx-128k-C4.json` | 2026-10-11T07:13:39.068544 | http://10.10.80.30:48000 | 1145270 | 4 | 128k |
| `experiments/context/cells2/ctx-256k-C4.json` | 2026-10-11T07:16:04.502521 | http://10.10.80.30:48000 | 1145270 | 4 | 256k |
| `experiments/context/cells2/ctx-0-C2.json` | 2026-10-11T07:17:06.558881 | http://10.10.80.30:48000 | 1145270 | 2 | 0 |
| `experiments/context/cells2/ctx-8k-C2.json` | 2026-10-11T07:18:12.294814 | http://10.10.80.30:48000 | 1145270 | 2 | 8k |
| `experiments/context/cells2/ctx-32k-C2.json` | 2026-10-11T07:19:20.600470 | http://10.10.80.30:48000 | 1145270 | 2 | 32k |
| `experiments/context/cells2/ctx-128k-C2.json` | 2026-10-11T07:20:57.878551 | http://10.10.80.30:48000 | 1145270 | 2 | 128k |
| `experiments/context/cells2/ctx-0-C1.json` | 2026-10-11T07:21:59.833253 | http://10.10.80.30:48000 | 1145270 | 1 | 0 |
| `experiments/context/cells2/ctx-8k-C1.json` | 2026-10-11T07:23:02.189059 | http://10.10.80.30:48000 | 1145270 | 1 | 8k |
| `experiments/context/cells2/ctx-32k-C1.json` | 2026-10-11T07:24:10.613508 | http://10.10.80.30:48000 | 1145270 | 1 | 32k |
| `experiments/context/cells2/ctx-128k-C1.json` | 2026-10-11T07:25:49.105507 | http://10.10.80.30:48000 | 1145270 | 1 | 128k |
| `experiments/context/cells2/ctx-256k-C1.json` | 2026-10-11T07:28:06.729124 | http://10.10.80.30:48000 | 1145270 | 1 | 256k |
| `experiments/context/cells2/ctx-512k-C1.json` | 2026-10-11T07:32:11.532101 | http://10.10.80.30:48000 | 1145270 | 1 | 512k |
| `experiments/context/cells3/ctx-512k-C1.json` | 2026-10-11T07:38:49.395782 | http://10.10.80.30:48000 | 1145270 | 1 | 512k |
| `experiments/context/cells3/ctx-256k-C1.json` | 2026-10-11T07:41:07.562893 | http://10.10.80.30:48000 | 1145270 | 1 | 256k |

**本版本无 `manifest.json`**（未走 `benchmark/run.py` 的 manifest 流程）。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 finished 文件、无 Finished 行）。
2. 四个时点的带时间戳 nvidia-smi 显存采样（本版本无任何整卡快照）。
3. vLLM 启动日志（non-default args、init engine 耗时、KV 最大并发、权重/激活/CUDA graph 占用、Engram、PCIe all-reduce 生效值）。
4. 容器 ID、容器启动时刻、重启次数、OOM 状态（无 container.json / deployment-state.json）。
5. manifest.json（无 created_utc、suite、rounds、jobs 退出码）。
6. pipeline_parallel_size 显式取值（无启动日志可证）。
7. 卡型全称、驱动版本、每卡总显存、功耗上限的本轮证据。
