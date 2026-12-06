# 部署记录：DeepSeek-V4.1-Flash-NVFP4 TP8 / RTX PRO 5000 / oneshot-on（首轮）

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
本轮是 nvfp4 记录中证据最完整的一轮：有 `validation-status.json` 的精确 UTC 时间、
ready/final 两个时点的 `gpu.csv`、容器 JSON 与完整启动日志。

## 时间（UTC，有明确时区）

| 项 | 值 | 证据 |
|---|---|---|
| 容器创建 | 2026-10-13T06:18:12.709505219Z | `ready-container.json` `Created` |
| 容器启动 | 2026-10-13T06:18:12.845141215Z | `ready-container.json` `State.StartedAt` |
| 验证脚本起跑 | 2026-10-13T06:18:13.182481+00:00 | `validation-status.json` `started_utc` |
| 服务就绪 | 2026-10-13T06:54:34.886611+00:00 | `validation-status.json` `ready_utc` |
| 客户端发现检查 | 2026-10-13T06:56:02.644671+00:00 | `client-discovery.json` `checked_utc` |
| tuned 套件 manifest 创建 | 2026-10-13T06:54:42.931097Z | `benchmarks/bench-tuned-20261013T065442Z/manifest.json` |
| full 套件 manifest 创建 | 2026-10-13T07:05:03.995552Z | `benchmarks/bench-full-20261013T070503Z/manifest.json` |
| 验证完成（两套测试结束） | 2026-10-13T07:24:00.447416+00:00 | `validation-status.json` `updated_utc` |

启动到就绪约 36 分钟（06:18:12 → 06:54:34）。`server-startup.log` 内时间戳为
`MM-DD HH:MM:SS` 无时区格式（06:18:31 起），与上面 UTC 时刻一致。

本轮**没有**「脚本起跑时刻」与独立的 `Finished` 行；`validation-status.json` 的
`started_utc` / `updated_utc` 是最接近的权威时间证据。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | docker compose（远端 `/home/devv/ds41-flash-nvfp4-tp8`） | `../../README.md` |
| 容器名 | `ds41-flash-nvfp4-tp8` | `../../compose.yaml` |
| 镜像 ID | `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e` | `ready-container.json` `Config.Image` |
| 容器 ID | `028aa15510d7644c23a5…` | `ready-container.json` `Id` |
| 启动命令 | `--checkpoint original --engram-table-memory ram --mode dspark --draft-tokens 7 --adaptive-verification=true --adaptive-verification-cost-scale 0.5` | `ready-container.json` `Config.Cmd` |
| 端口 | `network_mode: host`，`PORT=8000` | `../../compose.yaml` |
| 重启次数 / OOM | 0 / `OOMKilled=False` | `ready-container.json`、`final-container.json` |
| 兼容补丁挂载 | `./overlays/quant_config.py` → `/opt/venv/lib/python3.12/site-packages/vllm/models/deepseek_v4_1/quant_config.py:ro` | `../../compose.yaml` |
| API base | `http://127.0.0.1:8000`（loopback 客户端）；Tailscale `http://100.91.163.25:8000` | `client-discovery.json` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `devv@100.91.163.25` | `../../README.md` |
| 卡型与数量 | 8 × NVIDIA RTX PRO 5000 72GB Blackwell | `ready-gpu.csv` `name` 列 |
| 驱动版本 | 595.99.02 | `ready-gpu.csv` `driver_version` 列 |
| 每卡总显存 | 73415 MiB | `ready-gpu.csv` `memory.total` 列 |
| 功耗上限 | 300.00 W/卡 | `ready-gpu.csv` `power.limit` 列 |

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| Checkpoint | `/data/DeepSeek-V4.1-Flash-NVFP4` → `/models/DeepSeek-V4.1-Flash-NVFP4:ro` | `../../compose.yaml` |
| Revision | `3431dde3247c13b5957f682b1e3c6fcae2566079` | `../../README.md` |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `ready-container.json` `Config.Env` |
| runtime 缓存卷 | `ds41-flash-nvfp4-tp8-runtime` → `/cache`（本轮为**新建卷**，故首次调优 36 分钟） | `../../compose.yaml`；`../../README.md` |
| 分片校验 | 84 个仓库文件大小符合、48 个 safetensors 分片存在（未验证哈希） | `../checkpoint/checkpoint-validation.json` |

## 关键启动参数（取自 `server-startup.log` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/models/DeepSeek-V4.1-Flash-NVFP4` |
| `served_model_name` | `DeepSeek-V4.1-Flash-NVFP4` |
| `tensor_parallel_size` | **8** |
| `pipeline_parallel_size` | **缺失**（`non-default args` 未列出，本轮未显式设置） |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | 131072（`client-discovery.json` `max_model_len`） |
| `max_num_seqs` | 32 |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | 0.95 |
| 推测解码 | `dspark`，`--draft-tokens 7`，`--adaptive-verification=true`，`--adaptive-verification-cost-scale 0.5` |
| Engram | `--engram-table-memory ram` |

注：本轮 `non-default args` 行含 `speculative_config=SpeculativeConfig(...)` 这类 repr，
未做逐字段解析；上表 `dtype` / `kv_cache_dtype` 取自该行，
`max_model_len` 取自 `client-discovery.json`，
`max_num_seqs` / `max_num_batched_tokens` / `gpu_memory_utilization` 取自容器 `Config.Env`。

容器环境变量（`ready-container.json` `Config.Env`）：`PROFILE=ds41-flash`、
`HARDWARE_PROFILE=rtx-pro-6000-pcie`、`TP=8`、`PORT=8000`、`B12X_AUTOTUNE=1`、
`MAX_MODEL_LEN=131072`、`MAX_NUM_SEQS=32`、`MAX_NUM_BATCHED_TOKENS=4096`、
`GPU_MEMORY_UTILIZATION=0.95`。

**注意：本轮容器 `Env` 中没有 `VLLM_PCIE_ONESHOT_*` 两个变量**（即走镜像/硬件
profile 默认 98304），`server-startup.log` 确认
`algorithm=oneshot, one-shot max=98304, fused max=98304`。
`../../compose.yaml` 里已写成 `0`，那是**后续（oneshot-off）**采用的配置。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| 模型加载 | 约 157 秒，每卡分配 44.87 GiB | `../../README.md` |
| `init engine` 耗时 | 1942.19 s | `server-startup.log` |
| GPU KV cache | **7,442,674 tokens**；131,072 tokens/请求时最大并发 **56.78x** | `server-startup.log` |
| 每卡可用 KV 显存 | 18.12 GiB | `server-startup.log` |
| 权重+非 torch 占用 | 46.99–47.01 GiB/卡 | `server-startup.log` `Free memory on device` |
| 峰值激活 / CUDA graph | 0.81 GiB / 1.73 GiB | `server-startup.log` |
| Engram 主机内存映射 | 188.83 GiB packed tables across TP8，主机可用 1473.54 GiB，预留 4 GiB | `server-startup.log` |
| PCIe all-reduce | `algorithm=oneshot, one-shot max=98304, fused max=98304, two-shot bf16 max=off, DMA min=6291456` | `server-startup.log` |
| `/health` | 200 | `client-discovery.json` |
| `/v1/models` | 200，含 `DeepSeek-V4.1-Flash-NVFP4`，`max_model_len=131072` | `client-discovery.json` |
| 冒烟 | 8 组全通过，`smoke_exit_code=0` | `smoke.json`、`smoke.log`、`validation-status.json` |
| vLLM 版本 | `0.1.dev21823+g19f2c20ed` | `server-startup.log` |

## 显存占用（本轮有真实采样）

本轮有**两个时点**的整卡 `nvidia-smi` 采样，字段含驱动版本、总显存、已用显存、
功耗、温度、SM 与显存时钟：

| 时点 | 采样文件 | `memory.used` | 其他 |
|---|---|---|---|
| 服务就绪后 | `ready-gpu.csv` | 70131–70195 MiB/卡 | 温度 31–32 °C，功耗 3.99–34.56 W，SM 180–330 MHz（空闲态） |
| 测试结束后 | `final-gpu.csv` | 70161–70207 MiB/卡 | 温度 50–52 °C，功耗 68.49–80.53 W，SM 2587–2625 MHz（刚跑完） |

`../../README.md` 记载的「首轮就绪 70,131–70,195 MiB」「测试后 70,161–70,207 MiB」
与上表一致。

**仍缺失的两个时点**：

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失**（本轮无该时点采样） |
| 测试进行中 | **缺失**（本轮无该时点采样） |

另注：两个 `gpu.csv` 本身**无时间戳列**，时点归属依据文件名（`ready` / `final`）
与 `validation-status.json` 的 `ready_utc` / `updated_utc` 推断，非文件自带。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 是否涉及腾退 | **证据未显示**：本记录无 k8s 腾退/恢复脚本、无 `maintenance.log`、无 `*-before.json` |
| 服务停止 | 本轮未停止：测试后容器仍 `running`，`final-container.json` 与 `ready-container.json` 的 `StartedAt` 相同、`RestartCount=0` |
| 恢复结果 | 不适用（未执行腾退） |

## 本轮测试配置（供对照）

两套测试，`validation-status.json` 记录 `exit_code` 均为 0、`all_benchmark_cells_valid=true`：

| 套件 | 目录 | manifest `created_utc` | KV budget | jobs |
|---|---|---|---|---|
| tuned | `benchmarks/bench-tuned-20261013T065442Z/` | 2026-10-13T06:54:42.931097Z | 7,442,674 | 4，全部 `exit_code=0` |
| full | `benchmarks/bench-full-20261013T070503Z/` | 2026-10-13T07:05:03.995552Z | 7,442,674 | 5，全部 `exit_code=0` |

共 36 个正式 decode 窗口全部通过有效性检查，两个 prefill 完成（`../../README.md`）。

## 缺失项汇总

1. 脚本起跑时刻与独立 `Finished` 行（以 `validation-status.json` 的 `started_utc` / `updated_utc` 代替）。
2. 「测试前」与「测试进行中」两个时点的 `nvidia-smi` 采样。
3. `gpu.csv` 自身的时间戳列（时点靠文件名与状态 JSON 推断）。
4. `pipeline_parallel_size` 显式取值（`non-default args` 未列出）。
