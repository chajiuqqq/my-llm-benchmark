# 部署记录：DeepSeek-V4-Flash-0731 TP3 / RTX PRO 6000 / v1 旧 r27 基线

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 本轮对应的启动（`original-runtime.log` 最后一次） | 10-10 08:59:18 起 | `logs/original-runtime.log:25` |
| KV cache 分配完成 | 10-10 09:01:32 | `logs/original-runtime.log` 末段 |
| decode 测试 | 2026-10-10T05:27:03.077860 | `experiments/baseline/decode.json` |
| prefill 测试 | 2026-10-10T05:28:59.646826 | `experiments/baseline/prefill.json` |
| 记录日期 | 2026-10-10 | `config.json` `record_dates` |
| 脚本起跑时刻 | **缺失**（`bench.sh` 未记录时间戳） | — |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |

**时区说明**：`logs/original-runtime.log` 内时间戳为 `MM-DD HH:MM:SS`，无时区；
结果 JSON 的 `metadata.timestamp` 同样无时区后缀。启动（08:59:18）与测试
（05:27:03）**数值上不重合**，若日志为 UTC+8 则 08:59 本地 = 00:59Z，
仍早于测试 05:27Z。**两者的时区关系无法从证据确定**，本文件只记录原始值。

**重要**：`logs/original-runtime.log` 包含**四次不同启动**（08-14、09-10、09-18、10-10），
只有**最后一次（10-10 08:59:18）**对应本轮 v1 记录（KV 1,658,649）。
前三次的 KV 分别为 1,658,649（08-14）、1,658,649（09-10）、**1,763,552**（09-18），
不要混入本轮。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run`（旧 r27 镜像，非 KK） | `config.json`；`../v2/experiments/document-five-rounds/deployment-state.json` |
| 容器名 | `ds4-0731-r27` | `deployment-state.json` |
| 容器 ID | `df22e23d1dec58e49f24c8fe6e133c1cb37bd1d378bdd11f47006f262711c4c5` | `deployment-state.json` |
| 镜像 | `voipmonitor/vllm:gilded-gnosis-v20-vllm966d57c-sibbbdccc-fi801d57a-cu132-20260803-r27` | `config.json`；`deployment-state.json` |
| 镜像 ID | `sha256:2605fda01797f33239af4c95ec7449505fe57d9b9de9687792f5b8273d3201a7` | `deployment-state.json` |
| entrypoint | `/usr/local/bin/serve-ds4-flash.sh` | `deployment-state.json` |
| GPU | `CUDA_VISIBLE_DEVICES=0,1,2` | `deployment-state.json` `selected_env` |
| 端口 | `PORT=48000` | `deployment-state.json` |
| 容器状态 / 重启次数 | `exited` / `0` | `deployment-state.json` |
| 容器启动时刻 | 2026-10-10T08:58:31.510884116Z | `deployment-state.json` `started_at` |
| 压测工具 | `llm_decode_bench.py`（本机 `bench.sh` 直接调用，**非** `benchmark/run.py`） | `experiments/baseline/bench.sh` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `pindev@10.10.80.30`（aiserver03） | `../README.md`；`bench.sh` `--host` |
| 使用 GPU | GPU0/1/2 | `config.json` `gpus` |
| 卡型 | **缺失**（本记录无 `nvidia-smi` 快照） | — |
| 驱动版本 | **缺失**（本记录无 `nvidia-smi` 快照） | — |
| 每卡总显存 | **缺失** | — |
| 功耗上限 | **缺失** | — |

注：同记录 v2 的 `gpu-before.txt` 记 RTX PRO 6000 Blackwell Server Edition、
驱动 580.178.04、97887 MiB、600 W，但那是 **2026-10-11** 的快照，
**不能作为本轮（2026-10-10）的证据**。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data2` → `/root/models`（只读，`RW: false`） | `deployment-state.json` `mounts` |
| 容器内模型路径 | `/root/models/DeepSeek-V4-Flash-0731`（`MODEL_PATH`） | `deployment-state.json` `selected_env` |
| HF 缓存挂载 | `/root/.cache/huggingface` → 同路径 | `deployment-state.json` |
| 编译缓存 | `/home/pindev/Work/blackwell-llm-docker/examples/cache/ds4-v20-r27` → `/cache` | `deployment-state.json` |
| 临时目录 | `…/ds4-v20-r27/tmp` → `/container-tmp` | `deployment-state.json` |
| 离线开关 | **缺失**（`selected_env` 无 `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`） | — |

## 关键启动参数

本轮为旧 r27 镜像，**无 `resolved-profile.json`**，也**无 `non-default args` 行**
（r27 的 `Initializing a V1 LLM engine … with config:` 行被截断，未保存完整参数）。
以下取自容器 `selected_env` 与 `config.json`：

| 参数 | 值 | 来源 |
|---|---|---|
| `TP_SIZE` | **3** | `deployment-state.json` `selected_env` |
| `DCP_SIZE` | 1 | 同上 |
| `DSPARK_TOKENS` | 5 | 同上 |
| `MODE` | `dspark` | 同上 |
| `GPU_MEMORY_UTILIZATION` | **0.88** | 同上 |
| `PORT` | 48000 | 同上 |
| `MODEL_PATH` | `/root/models/DeepSeek-V4-Flash-0731` | 同上 |
| `MAX_MODEL_LEN` | **1000000** | 同上 |
| `MAX_NUM_BATCHED_TOKENS` | **8192** | 同上 |
| `MAX_NUM_SEQS` | **16** | 同上 |
| TP allreduce 后端 | `['PYNCCL']`（B12X oneshot 因 `unsupported world size 3` 初始化失败后回退） | `logs/original-runtime.log` |
| vLLM 版本 | `0.11.2.dev280+gilded.gnosis.v20.vllm966d57c.sibbbdccc.fi801d57a.cu132.20260803.r27` | `logs/original-runtime.log:25` |
| `dtype` / `kv_cache_dtype` | **缺失**（config 行被截断） | — |
| `block_size` / `max_cudagraph_capture_size` / `attention_backend` / `moe_backend` | **缺失** | — |
| `pipeline_parallel_size` | **缺失** | — |
| Engram | **缺失**（r27 无 Engram 集成记录） | — |

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | **缺失**（r27 日志无该行） | — |
| GPU KV cache | **1,658,649 tokens**（本轮 10-10 启动） | `logs/original-runtime.log` 末段 |
| 每卡可用 KV 显存 | 17.99 GiB | 同上 |
| KV 最大并发 | **缺失**（r27 日志无 `Maximum concurrency` 行） | — |
| 权重 / 激活 / CUDA graph 占用 | **缺失**（r27 日志无 `Free memory on device` 行） | — |
| all-reduce | B12X PCIe oneshot 初始化失败（`unsupported world size 3`），回退 `['PYNCCL']` | `logs/original-runtime.log` |
| 冒烟 | **缺失**（本轮无 `smoke.json` / `smoke.log`） | — |
| `/v1/models` 校验 | **缺失** | — |

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 本记录无 `gpu.csv`、无 `hardware.txt`、
无任何整卡快照。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

`logs/original-runtime.log` 中的 `Available KV cache memory: 17.99 GiB` 是 vLLM
启动自报的 KV 池大小，**不是**整卡总占用。

## 腾退与恢复

| 项 | 值 | 证据 |
|---|---|---|
| 是否涉及 k8s 腾退 | **证据未显示**：无 `maintenance.log`、无 `*-before.json` | — |
| 容器当前状态 | `exited`（v2 轮执行了 `docker stop`，未删除） | `deployment-state.json`；`../v2/.../README.md` |
| 恢复命令 | `docker start ds4-0731-r27` | `../v2/.../README.md` |
| 恢复是否已执行 | **缺失**（无执行记录） | — |
| 端口冲突 | 与 v2/v10 的 KK 容器共用端口 48000 与 GPU0/1，不能同时启动 | `../v2/.../README.md` |

## 本轮测试配置（供对照）

`llm_decode_bench.py`（本机 `/tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py`），
`--host http://10.10.80.30:48000`，`--temperature 1 --token-targeting exact
--max-tokens 8192 --decode-warmup-seconds 15 --kv-budget 1658649`，
`--respect-eos --no-hw-monitor --no-resume`。

- decode：`--concurrency 1,2,4,8,16,32 --contexts 0 --duration 30`
- prefill：`--prefill-only --prefill-contexts 8k,32k --prefill-duration 30 --prefill-metric client`

**口径差异**：本轮直接调用 bench client，**未走 `benchmark/run.py`**，因此
**无 `manifest.json`**、无 `samples.csv`、无 `summary.md`。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `Finished` 行）。
2. 启动日志与测试时间戳的时区关系（数值不重合，无法确定）。
3. 四个时点的 `nvidia-smi` 显存采样（本记录无任何整卡快照）。
4. 卡型、驱动版本、每卡总显存、功耗上限。
5. `non-default args` / 完整启动参数（r27 的 config 行被截断）：`dtype`、`kv_cache_dtype`、
   `block_size`、`max_cudagraph_capture_size`、`attention_backend`、`moe_backend`、
   `pipeline_parallel_size`、Engram。
6. `init engine` 耗时、KV 最大并发、权重/激活/CUDA graph 占用。
7. 冒烟与 `/v1/models` 校验记录。
8. `manifest.json` / `samples.csv` / `summary.md`（未走 `benchmark/run.py`）。
9. `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`（未设置）。
10. 恢复 `ds4-0731-r27` 是否已执行。
