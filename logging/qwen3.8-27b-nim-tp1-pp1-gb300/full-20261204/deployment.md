# 部署记录：Qwen3.8-27B / NIM 2.1.0（vLLM 0.31.1.dev20） / GB300 TP1 PP1 / full-20261204

**状态：已执行，但本轮记录不完整。** 测试数据齐全（`results/` 30 个 job，退出码全 0），
服务启动参数与就绪情况有 `evidence/server.log` 佐证；但**测试时间窗口与四个时点显存
采样是事后从文件时间与当前现场补的，不是测试期间现场采集**，且缺少 `maintenance.log`
（腾退/恢复）与本轮专属 `bench.sh`。按 `AGENTS.md`，本轮**不完整，不得据其出报告或
做跨记录对比**。

本记录于 2026-12-05 从 `/home/gb3admin/gb300-benchmark/benchmark/nim-qwen38` 迁入
（`cp -a`，原始数据未改动）；服务侧证据为迁移后从仍在运行的容器 `nim-qwen38` 现场采集。
源仓库的执行命令见 `evidence/source-command.txt`。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 服务启动时刻 | 2026-12-04T09:58:52+00:00（容器 StartedAt） | `evidence/container-inspect.json` |
| 服务就绪时刻 | 2026-12-04 10:02:52 UTC（`Application startup complete`） | `evidence/server.log:255` |
| 脚本起跑时刻 | **未现场采集**；`results/manifest.json` `created_utc=20261204T101239Z` | `results/manifest.json` |
| 首轮结果落盘 | 2026-12-04T18:17:29+08:00（`decode-1.json` mtime） | `results/decode-1.json` |
| 测试结束时刻 | **未现场采集**；最后落盘 2026-12-04T20:02:14+08:00（`manifest.json`/`summary.md` mtime） | `results/manifest.json` |

时间戳说明：容器与引擎日志用 UTC（`12-04 09:58`–`10:02`），结果文件 mtime 用 `+08:00`。
两者一致：`20261204T101239Z` = 18:12:39+08:00，早于首轮落盘 18:17:29+08:00 约 5 分钟
（首轮含 15s 预热 + 7 个并发档 × 30s）。**结束时刻无脚本现场记录，只能用文件 mtime 近似。**

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker compose`（project `nim-qwen38`，service `nim`，compose 2.40.3） | `deployment/nim-qwen38-gb300/docker-compose.yaml` |
| 容器名 | `nim-qwen38` | `evidence/container-inspect.json` |
| 镜像 | `tgcr-gz.turing-agi.com/public/nim-base-container/vllm-model-free-nim-spark:3.0.4` | 同上 |
| 镜像 digest | `sha256:19f6eb588cbcf98ff65cad91fe5bf7ec9795c0764fbf7fe91a26517b8155b1cb` | 同上（`Image` 字段） |
| 端口 | `network_mode: host`；NIM 前端 `8000`、vLLM 后端 `8001`（`NIM_SERVER_PORT=8000` / `NIM_BACKEND_PORT=8001`） | 同上 |
| 挂载 | `/data/Qwen3.8-27B` → `/mnt/models/Qwen3.8-27B`（rw）；`inject.sh` → `/opt/nim-fix/inject.sh`（ro）；命名卷 `nim-qwen38-cache` → `/opt/nim/.cache` | 同上 |
| 其他 | `ipc: host`、`shm_size: 16g`、`seccomp=unconfined`、`restart: unless-stopped`、healthcheck `/v1/health/live` | 同上 |
| GPU 分配 | `device_ids: ["0"]`，单卡 | 同上 |

**部署脚本与现场不一致（必须知道）**：仓库 `deployment/nim-qwen38-gb300/` 里的
`docker-compose.yaml` 没有权重挂载、`NIM_MODEL_PATH`/`NIM_SERVED_MODEL_NAME` 默认值为空，
且 `inject.sh` 是早期版本（无 `patch_config` 拆分、无等 nginx 起来再 reload）。现场运行
容器的 compose 文件在 `/home/gb3admin/nim-qwen38-gb300/`（工作目录见
`evidence/container-inspect.json` 的 `com.docker.compose.project.working_dir`），
**本轮实际生效的是那一份**；逐行差异见 `evidence/deployment-diff.txt`。要复现本轮需先按
现场版本修正 `deployment/nim-qwen38-gb300/`。

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机名 / IP | `gb3admin` / `172.200.9.163`（另有 `172.17.0.1` docker0） | `evidence/hostname.txt` |
| 架构 | aarch64，内核 `6.17.0-1018-nvidia-64k` | `results/decode-1.json` `startup_diagnostics.uname` |
| 卡型 / 卡数 | 1 × NVIDIA GB300，256703 MiB | `evidence/nvidia-smi-now.csv` |
| 驱动 | 595.58.03（容器要求 CUDA ≥ 13.0） | 同上 |
| NVLink | 单卡场景无跨卡互联；`nvidia-smi topo -m` 无 `NV#` 条目 | `evidence/nvidia-smi-topo.txt` |
| P2P override | 未配置（`ForceP2P`/`RMForceP2PType` 等为空，modprobe 文件不存在） | `results/decode-1.json` `nvidia_p2p_override` |

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 权重主机路径 | `/data/Qwen3.8-27B` | `evidence/container-inspect.json` `Binds` |
| 容器内路径 | `/mnt/models/Qwen3.8-27B`（NIM 侧 symlink 到 `/opt/nim/.cache/workspace`） | `evidence/server.log` |
| 挂载方式 | bind mount，**rw** | `evidence/container-inspect.json` |
| 权重精度 | BF16（`dtype=torch.bfloat16`，`quantization=None`） | `evidence/server.log:119` |
| `HF_HUB_OFFLINE` | **未设置**（容器 env 无该变量）；模型由 `NIM_MODEL_PATH` 本地提供，profile 由 NIM 从 `/opt/nim/.cache` 解析，未触发 HF 下载 | `evidence/container-inspect.json` `Env` |

## 关键启动参数

全部来自 `evidence/server.log`（本轮实际生效值）：

| 项 | 值 | 证据行 |
|---|---|---|
| TP / PP / DP / DCP | 1 / 1 / 1 / 1 | `server.log:119` |
| 上下文上限 | `max_model_len=262144`（`max_seq_len=262144`） | `server.log:111`、`:119` |
| 槽位 `max_num_seqs` | **日志未打印**（vLLM 0.31 该项不进 engine config 行），未显式传参，取引擎默认 | `server.log:119` 无该字段 |
| batched tokens | `max_num_batched_tokens=16384`（chunked prefill 开启） | `server.log:51`、`:114` |
| 显存利用率 | `gpu_memory_utilization=0.92`（等效 0.9173，未含 CUDA graph profiling） | `server.log:124`、`:212` |
| KV dtype | `kv_cache_dtype=auto` → 实际 `torch.bfloat16`；FlashInfer `decode_backend=trtllm-gen`，arch `sm103` | `server.log:119`、`:183` |
| 推测解码 | 无（`speculative_config=None`） | `server.log:119` |
| Engram | 无相关参数 | — |
| 前缀缓存 | `enable_prefix_caching=True` | `server.log:119` |
| CUDA graph | `max_cudagraph_capture_size=1024`，capture sizes 1–1024 | `server.log:119` |
| 服务名 | `served_model_name=Qwen3.8-27B` | `server.log:111` |
| NIM 层 | NIM 2.1.0，`BACKEND_TYPE=vllm`，vLLM `0.31.1.dev20+g879b71e69`，CUDA 13.0.2 | `server.log:7`、`:119` |
| nginx 补丁 | `client_max_body_size 512M`、`client_body_buffer_size 50M`（NIM 2.1.0 无 `NIM_PROXY_CLIENT_MAX_BODY_SIZE`，由 `inject.sh` 注入并 reload） | `deployment/nim-qwen38-gb300/inject.sh` |

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| 启动到就绪 | 容器起 09:58:52 → startup complete 10:02:52，共 **240 s**；其中 `init engine` 109.81 s（编译 26.80 s） | `evidence/server.log:214`、`:255` |
| `/v1/models` 校验 | 通过（迁移后现场复采）：`id=Qwen3.8-27B`、`max_model_len=262144` | `evidence/models.json` |
| 冒烟 | 通过（迁移后现场复采，`temperature=0`、`max_tokens=64`）：`completion_tokens=64`、`prompt_tokens=59` | `evidence/smoke.json` |
| KV cache tokens | **2,775,958**（`Available KV cache memory: 172.79 GiB`；262144-token 请求最大并发 10.59x） | `evidence/server.log:190`、`:192` |
| `/v1/version` | NIM release 2.1.0 | `evidence/version.json` |

注意：测试时客户端以 `--kv-budget 2700000` 运行，**低于实际 2,775,958**，导致 128k/255k
的 C32/C48/C64 六个单元格被判 `kv_budget_exceeded` 直接跳过（`results/manifest.json`
`planned_cells`）。这些格子不是服务失败，是预算给小了。

## 显存占用

**四个时点缺失 3 个**（AGENTS.md 要求测试前 / 就绪后 / 测试中 / 清理后各一份原始
`nvidia-smi`）。测试期间未做任何采样，事后无法补采（服务未重启、无历史显存记录）。
`gpu-memory.log` 只有迁移后的一份当前采样：

| 时点 | 值 | 状态 |
|---|---|---|
| 测试前（腾退后/服务启动前） | — | **缺失** |
| 服务就绪后 | — | **缺失** |
| 测试进行中 | — | **缺失** |
| 测试结束且容器清理后 | — | **缺失**（容器未清理，仍在运行） |
| 事后补采（2026-12-05T11:20+08:00，服务空闲） | GPU0 GB300：240807 / 256703 MiB，util 0%，34℃，206.5 W | `gpu-memory.log`、`evidence/nvidia-smi-now.csv` |

## 腾退与恢复

| 项 | 值 |
|---|---|
| 腾退对象 | **无**。本机单卡 GB300，未停用/缩容任何 deployment 或版本 |
| `maintenance.log` | **缺失**（源仓库没有留任何脚本全流程输出） |
| 恢复结果 | 无需恢复；容器 `nim-qwen38` 至今 `Up 17 hours (healthy)`，未清理（`evidence/docker-ps-now.txt`） |
| 清理后显存 | **缺失**（容器未清理） |

## 测试口径

- 客户端：`llm_decode_bench.py` v0.7.9，SHA-256
  `e8c75b34e5ecbf1f0aca99cb1dfe9660f3838bbc79b81369321db80dbb5e5faa`，与本仓库
  `benchmark/llm_decode_bench.py` 一致。
- 编排：`/home/gb3admin/gb300-benchmark/benchmark/run.py`（SHA-256
  `950aae911a642a73b20eda9dea439fb7fad1d9be8fa29f94dfa6cd7da7ab447f`），**与本仓库
  `benchmark/run.py`（`95d93b6a…`）不同**（本仓库版本多了失败诊断与日志尾部回显）；
  `summarize.py` 亦不同（源 `0f92cae1…` vs 本仓库 `a03870a0…`）。
- 参数：`--suite full --rounds 5 --kv-budget 2700000 --model-context-limit 131072
  --concurrency 1,4,8,16,32,48,64 --contexts 0,4k,32k,128k,255k --host
  http://localhost:8000 --model Qwen3.8-27B`；15s 预热、30s 稳态、`max_tokens=8192`、
  `temperature=1`、respect EOS、`--cell-warmup-timeout-seconds 600`。
- `--model-context-limit 131072` 与服务实际 262144 不一致，因此 128k/255k 两档都被压到
  输入目标 121856，**255k 场景实际与 128k 完全相同**。

## 数据有效性（重要）

`results/samples.csv` 共 175 行，仅 **69 行 ok**（0 档 34 行、4k 档 35 行）：

| 档位 | 状态 | 原因 |
|---|---|---|
| 0 | 34 ok + 1 无效 | `decode-4.json` C48 触发 loop guard（`num_errors=40; loop_detected=True`） |
| 4k | 35 ok | — |
| 32k | 35 行全部 `observed input outside exact-target tolerance` | 实际输入 32159（目标 32768，偏差 1.86% > 0.5% 容差） |
| 128k | 20 行容差外 + 15 行 missing | 实际输入 119037（目标 121856，偏差 2.3%）；C32/48/64 因 `kv_budget_exceeded` 未跑 |
| 255k | 同上 | 与 128k 同一输入目标，同样失败 |

根因：NIM 前端**没有暴露 `/tokenize`**（vLLM 后端 8001 有，NIM 8000 端口返回 404），
客户端 `exact` 校准失败并回退到单点估算（`6.17 chars/token`），长上下文输入长度全部
偏离目标。见 `results/decode-32k-1.log:27`。

结论：本轮只有 **ctx=0 与 4k** 两档 decode 数据可用；32k/128k/255k 三档与全部 32k prefill
样本**不能作为长上下文结论使用**。

可用数据（5 轮中位数，合计 TPS，见 `results/summary.md`）：

| 输入 | C1 | C4 | C8 | C16 | C32 | C48 | C64 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0（实际 119） | 90.01 | 341.29 | 662.17 | 1232.58 | 2262.16 | INVALID | 3800.69 |
| 4k（实际 4098） | 89.52 | 339.71 | 656.87 | 1215.32 | 2190.91 | 2916.42 | 3608.78 |

冷 prefill（客户端口径，5 轮中位数）：8k 24724 tok/s / TTFT 0.332 s（有效）；
32k 23951 tok/s / TTFT 1.343 s（**样本无效，不可用**）。

## 缺失项汇总

1. 测试开始/结束时刻无脚本现场采集，仅能用 `manifest.json` 与文件 mtime 近似。
2. 四个时点 `nvidia-smi` 采样缺失 3 个（只剩事后补采的当前一份）。
3. `maintenance.log` 缺失（腾退/恢复流程未留任何日志；本轮实际未腾退）。
4. 本轮专属 `bench.sh` 缺失（测试是直接手敲 `run.py`，命令见
   `evidence/source-command.txt`），无 trap 收尾、无时间戳与显存落盘。
5. `max_num_seqs` 实际取值无日志证据。
6. `results/manifest.json` 内全部路径仍指向源仓库 `/home/gb3admin/gb300-benchmark/...`，
   未修正（记录目录只增不改）。
7. 32k/128k/255k decode 与 32k prefill 样本无效，长上下文结论不可用。
8. `deployment/nim-qwen38-gb300/` 的 compose/inject 与现场实际运行版本不一致。
