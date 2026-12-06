# 部署记录：DeepSeek-V4-Flash-0731 TP2 / RTX PRO 6000 / v2 文档五轮

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

本轮是全仓库**显存证据最完整**的一轮：有测试前完整 `nvidia-smi`（`gpu-before.txt`）
与 30 分钟连续遥测（`gpu-telemetry.csv`，1800 行）。

## 时间

本轮时间证据有**三组**，需注意时区换算：

| 项 | 值 | 证据 |
|---|---|---|
| 测试前 `nvidia-smi` 采集 | `Sun Oct 11 03:38:04 2026`（本地时间，无时区标注） | `gpu-before.txt:4` |
| 容器启动（`deployment-state.json`） | 2026-10-11T03:51:45.228227674Z | `deployment-state.json` `started_at` |
| 五轮测试窗口 | 2026-10-11T00:26:05.462815 → 00:37:32.775591 | `decode-1.json` … `prefill-5.json` `metadata.timestamp` |
| 显存遥测窗口 | `2026/10/11 04:20:42.552` → `04:50:41.263`（本地时间） | `gpu-telemetry.csv` |
| `smoke.json` 服务端时间戳 | `created=1791692622` → 2026-10-11T00:23:42Z | `smoke.json` |
| 脚本起跑时刻 | **缺失**（`deploy.sh` / `bench.sh` 未记录时间戳） | — |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |

**时区换算说明**（重要）：

- `deployment-state.json` 的 `started_at`、结果 JSON 的 `metadata.timestamp`、
  `smoke.json` 的 `created` 都是 **UTC**（带 `Z` 或可换算）。
- `gpu-before.txt` 与 `gpu-telemetry.csv` 的时间戳**不带时区**，按其数值与
  UTC 证据的对应关系判断为 **UTC+8**（例：`gpu-before.txt` 03:38:04 本地
  = 2026-10-10T19:38:04Z，其文件 mtime 为 2026-10-10T23:38:04Z，
  **相差 4 小时而非 8 小时**）。

因此 `gpu-before.txt` / `gpu-telemetry.csv` 的**具体时区无法从证据确定**：
文件 mtime（23:38:04Z）与快照内时间戳（03:38:04）差 4 小时，与 UTC+8 不符。
本文件只记录原始时间戳，**不推断时区**。

另注：`deployment-state.json` 的容器 `started_at`（03:51:45Z）**晚于**
五轮测试窗口（00:26–00:37Z）。这说明该 JSON 记录的容器启动时刻与本轮测试
**不是同一次运行**，或两者时区基准不同。**本文件不据此下结论**，仅记录矛盾。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run`（非 compose、非 k8s） | `deploy.sh`；`deployment-state.json` |
| 容器名 | `ds4-0731-kk-tp2-20261010` | `deployment-state.json` |
| 容器 ID | `3bcdbc503fa85b903a85e2f5b33e428f57a37751ab204ab361b875dc9725863e` | `deployment-state.json` |
| 镜像 tag | `ghcr.io/local-inference-lab/vllm:karmic-kraken-beta-20260922-3221ccacf71002ea` | `deployment-state.json` |
| 镜像 ID | `sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `deployment-state.json` `image_id` |
| entrypoint | `/usr/local/bin/lil-entrypoint` | `deployment-state.json` |
| GPU | `DeviceIDs: ["0", "1"]` | `deployment-state.json` `devices` |
| 端口 | `48000`（`PORT=48000`，`--host 0.0.0.0`） | `deployment-state.json`；`resolved-profile.json` |
| 容器状态 / 重启次数 | `running` / `0` | `deployment-state.json` |
| 旧容器 | `ds4-0731-r27` 已 `docker stop`（**未删除**，状态 `exited`） | `deployment-state.json`；`README.md` |
| 镜像传输 | 远端拉取 45 秒未完成，改本机 `docker pull` + `docker save | pigz | ssh docker load`，约 11.9 GiB | `README.md` |
| 压测工具 | `llm_decode_bench.py`（本机 `bench.sh` 调用） | `bench.sh`；`bench.log` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `pindev@10.10.80.30` | `README.md` |
| 卡型 | NVIDIA RTX PRO 6000 Blackwell Server Edition | `gpu-before.txt:10` |
| 架构 | Blackwell | `gpu-before.txt` |
| 驱动版本 | **580.178.04** | `gpu-before.txt:5` |
| CUDA 版本（nvidia-smi 报） | 13.0 | `gpu-before.txt:6` |
| 可见 GPU 数 | 7 | `gpu-before.txt:8` |
| 每卡总显存 | 97887 MiB | `gpu-before.txt:112` |
| 功耗上限 | 600.00 W（Min 300 / Max 600） | `gpu-before.txt:198-202` |
| GPU0/1 拓扑 | NUMA0，NODE | `README.md` |

**硬件口径提醒**：`README.md` 明确「文档测表使用显存 +6000 的 Max-Q 325W 卡，
不能当作相同硬件条件」；本机每卡 600 W 上限、97887 MiB，与文档参考机不同。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data2/DeepSeek-V4-Flash-0731` | `deployment-state.json` `mounts` |
| 容器内挂载 | `/model`，只读（`RW: false`） | `deployment-state.json` |
| HF 缓存挂载 | `/root/.cache/huggingface` → 同路径 | `deployment-state.json` |
| runtime 卷 | `ds4-0731-kk-tp2-20261010-runtime` → `/cache`（独立卷） | `deployment-state.json`；`README.md` |
| 离线开关 | **缺失**（`selected_env` 与 argv 均无 `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`） | — |
| revision 校验 | config / generation_config / safetensors index 的 SHA256 与仓库文档样本一致；**未做全部权重逐字节比对** | `README.md` |
| revision 注意 | 下载记录 repository SHA `7872f01b…` 与文档 profile revision `9e165c30…` **不同**，不能声称 checkpoint revision 完全一致 | `README.md` |

## 关键启动参数（取自 `resolved-profile.json` 的 `argv`，65 项）

| 参数 | 值 |
|---|---|
| `model` | `/model` |
| `served_model_name` | `DeepSeek-V4-Flash-0731` |
| `tensor_parallel_size` | **2** |
| `pipeline_parallel_size` | **1**（argv 显式 `--pipeline-parallel-size 1`） |
| `decode_context_parallel_size` | 1 |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | 1048576 |
| `max_num_seqs` | 8 |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | 0.975 |
| `block_size` | 256 |
| `max_cudagraph_capture_size` | 48 |
| `attention_backend` / `moe_backend` | B12X / b12x |
| `compilation_config` | `{"cudagraph_mode":"FULL_AND_PIECEWISE","custom_ops":["all"]}`（运行期降级为 `FULL_DECODE_ONLY`） |
| `load_format` | `instanttensor` |
| `enable_prefix_caching` / `enable_chunked_prefill` / `async_scheduling` | 均为开 |
| `prefix_cache_retention_interval` | 4096 |
| `scheduler_reserve_full_isl` | 关（`--no-scheduler-reserve-full-isl`） |
| `enable_flashinfer_autotune` | 开 |
| `tokenizer_mode` / `reasoning_parser` / `tool_call_parser` | `deepseek_v4`（三者相同） |
| `override_generation_config` | `{"temperature":1.0,"top_p":1.0}` |
| `default_chat_template_kwargs` | `{"thinking":true,"reasoning_effort":"high"}` |
| 推测解码 | `dspark`，`num_speculative_tokens=5`，`draft_sample_method=probabilistic`，`rejection_sample_method=standard`，`model=/model` |
| Engram | **缺失**（argv 与 `selected_env` 均无 `--engram-table-memory`） |
| TP allreduce 后端 | `['B12X_PCIE', 'PYNCCL']` | `README.md` |
| `swa_block_size` / `linear_backend` / `prefill_compute_share` | **缺失**（argv 未含） |

容器环境变量（`deployment-state.json` `selected_env`）：`TP=2`、`DCP=1`、
`PORT=48000`、`MAX_NUM_SEQS=8`、`MAX_NUM_BATCHED_TOKENS=4096`、
`MAX_MODEL_LEN=1048576`、`PROFILE=ds4-flash`、
`HARDWARE_PROFILE=rtx-pro-6000-pcie`、`GPU_MEMORY_UTILIZATION=0.975`。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| vLLM 版本 | `0.1.dev21691+g622912b9b`（`service_fingerprint` 亦含 `-tp2-c1a6bb5c`） | `README.md`；`smoke.json` |
| NCCL | 2.31.2 | `README.md` |
| `init engine` 耗时 | **缺失**（本目录 `startup-stack*.log` 是 py-spy 进程栈，**不是** vLLM 启动日志） | — |
| GPU KV cache tokens | **缺失**（无 vLLM 启动日志；`README.md` 未给本轮值） | — |
| 每卡可用 KV 显存 | **缺失** | — |
| 权重 / 激活 / CUDA graph 占用 | **缺失** | — |
| PCIe all-reduce 生效值 | **缺失**（无 vLLM 启动日志确认） | — |
| 冒烟 | 通过（返回 `4`） | `smoke.json` |
| 服务指标快照 | 有（Prometheus） | `server-before.prom` |

## 显存占用（本轮有真实采样）

### 测试前（`gpu-before.txt`，完整 `nvidia-smi`）

采集时刻 `Sun Oct 11 03:38:04 2026`（无时区标注）。**7 张卡**，
`gpu-before.txt` 中可解析出 **2 张卡**的显存块（GPU `0B:00.0` 与 `5C:00.0`）：

| GPU | 卡型 | 总显存 | 已用 | 功耗上限 |
|---|---|---|---|---|
| `0B:00.0` | RTX PRO 6000 Blackwell Server Edition | 97887 MiB | **0 MiB** | 600.00 W |
| `5C:00.0` | RTX PRO 6000 Blackwell Server Edition | 97887 MiB | **0 MiB** | 600.00 W |

**限制**：`gpu-before.txt` 声明 `Attached GPUs: 7`，但文件内只完整包含 2 张卡的
段（`Reserved` / `Used` / `Free` / 功耗等字段齐全）；其余 5 张卡的显存占用
**无法从该文件解析**，标为缺失。

### 测试进行中（`gpu-telemetry.csv`，1800 行）

时间 `2026/10/11 04:20:42.552` → `04:50:41.263`（无时区标注），每卡 900 行：

| GPU | `memory.used` 范围 | 采样数 |
|---|---|---|
| 0 | 95061 – 97061 MiB | 900 |
| 1 | 95061 – 97073 MiB | 900 |

利用率 `utilization.gpu` 范围 0–100 %，说明覆盖了压测期。

**时点归属问题**：该遥测窗口（04:20–04:50）与五轮测试窗口
（UTC 00:26–00:37）**不重合**；若遥测为 UTC+8，则对应 UTC 20:20–20:50（前一日），
仍不重合。因此**该遥测不能确认为本轮五轮测试期间的采样**，本文件按原始时间戳
如实记录，不做归因。

### 缺失时点

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **部分**：有 `gpu-before.txt`，但仅 2/7 张卡可解析 |
| 服务就绪后 | **缺失** |
| 测试进行中 | **存疑**：`gpu-telemetry.csv` 存在但时间窗口与测试不重合 |
| 测试结束且容器清理后 | **缺失** |

## 腾退与恢复

| 项 | 值 | 证据 |
|---|---|---|
| 是否涉及 k8s 腾退 | **证据未显示**：无 `maintenance.log`、无 `*-before.json` | — |
| 旧容器处理 | `ds4-0731-r27` 执行 `docker stop`，**未删除**，原挂载与缓存保留 | `README.md`；`deployment-state.json`（`state: exited`） |
| 其他 GPU 负载 | 未停止 | `README.md` |
| 回滚命令 | `docker stop ds4-0731-kk-tp2-20261010` + `docker start ds4-0731-r27` | `README.md` |
| 回滚是否已执行 | **缺失**（无执行记录） | — |
| 端口冲突 | 两套服务共用端口 48000 与部分 GPU，**不能同时启动** | `README.md` |

## 本轮测试配置（供对照）

五轮，每轮 C1/C8 分别预热后测 30 秒，冷 32K prefill 测约 30 秒，取窗口中位数；
`summarize.py` 汇总并检查错误、循环、容量受限与预热超时，**不丢弃失败样本**。

结果文件（`metadata.timestamp`，UTC）：`decode-1..5.json` 00:26:05 → 00:36:38，
`prefill-1..5.json` 00:27:03 → 00:37:32。`server` 均为 `http://10.10.80.30:48000`
（**注意**：是 LAN IP，非 loopback）。

本轮**无 `manifest.json`**（未走 `benchmark/run.py` 的 manifest 流程）。

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `Finished` 行）。
2. `gpu-before.txt` / `gpu-telemetry.csv` 时间戳的时区（与文件 mtime 差 4 小时，与 UTC+8 不符）。
3. `deployment-state.json` 容器 `started_at`（03:51:45Z）晚于测试窗口（00:26–00:37Z）的矛盾未解释。
4. vLLM 启动日志（本目录 `startup-stack*.log` 是 py-spy 进程栈）：`init engine` 耗时、
   KV cache tokens、每卡可用 KV、权重/激活/CUDA graph 占用、PCIe all-reduce 生效值全部缺失。
5. `gpu-before.txt` 中其余 5 张卡的显存占用（文件声明 7 卡，仅 2 卡可解析）。
6. 服务就绪后、测试结束且清理后两个时点的显存采样。
7. `gpu-telemetry.csv` 与本轮测试的时间对应关系（窗口不重合）。
8. `engram_config`、`swa_block_size`、`linear_backend`、`prefill_compute_share` 的取值。
9. `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE`（未设置）。
10. 回滚是否已执行。
