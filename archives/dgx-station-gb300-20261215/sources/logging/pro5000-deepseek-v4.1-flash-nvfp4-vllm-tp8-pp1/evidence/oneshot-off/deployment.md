# 部署记录：DeepSeek-V4.1-Flash-NVFP4 TP8 / RTX PRO 5000 / oneshot-off（复测）

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

## 时间（UTC）

| 项 | 值 | 证据 |
|---|---|---|
| 容器创建 | 2026-10-14T01:50:45.443658972Z | `ready-container-oneshot-off.json` `Created` |
| 容器启动 | 2026-10-14T01:50:45.665671998Z | `ready-container-oneshot-off.json` `State.StartedAt` |
| 首个结果文件时间戳 | 2026-10-14T02:02:57.275586 | `benchmarks/bench-nvfp4-oneshot-off-ctx-20261013/decode-1.json` `metadata.timestamp` |
| manifest 创建时刻 | 20261014T015841.604292Z | `benchmarks/.../manifest.json` `created_utc` |
| 最后结果文件时间戳 | 2026-10-14T03:34:28.979051 | `benchmarks/.../prefill-5.json` `metadata.timestamp` |
| 测试结束时刻 | **缺失**（无 `Finished` 行、无 `finished` 文件） | — |
| 脚本起跑时刻 | **缺失**（无独立脚本时间戳） | — |

容器启动（01:50:45Z）到 manifest 创建（01:58:41Z）约 8 分钟，与
`../../reports/performance-oneshot-off-20261013.md` 记载的「容器起至就绪约 7 分钟」一致
（本轮复用已缓存 runtime 卷）。

时区说明：`container.json` 带 `Z`；结果文件 `metadata.timestamp` **不带时区后缀**，
但与 manifest 的 `created_utc` 落在同一时段，按 UTC 记。`../../README.md` 记为
「2026-10-13（America/New_York）」，与 UTC 2026-10-14 早期是同一时刻的两种记法。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | docker compose（远端 `/home/devv/ds41-flash-nvfp4-tp8`） | `../../README.md` |
| 容器名 | `ds41-flash-nvfp4-tp8` | `../../compose.yaml` |
| 镜像 ID | `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e` | `ready-container-oneshot-off.json` `Config.Image` |
| 容器 ID | `5abb2600cc8228e167b0…`（**与首轮 `028aa155…` 不同**，即重建过容器） | `ready-container-oneshot-off.json` `Id` |
| 启动命令 | `--checkpoint original --engram-table-memory ram --mode dspark --draft-tokens 7 --adaptive-verification=true --adaptive-verification-cost-scale 0.5` | 同上 `Config.Cmd` |
| 端口 | `network_mode: host`，`PORT=8000` | `../../compose.yaml` |
| 重启次数 / OOM | 0 / `OOMKilled=False` | `ready-`/`final-container-oneshot-off.json` |
| API base | `http://127.0.0.1:8000`（loopback 客户端） | `benchmarks/.../manifest.json` job 命令 |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `devv@100.91.163.25` | `../../README.md` |
| 卡型与数量 | 8 × NVIDIA RTX PRO 5000 72GB Blackwell | `ready-gpu-oneshot-off.csv` `name` 列 |
| 每卡总显存 | 73415 MiB | `ready-gpu-oneshot-off.csv` `memory.total` 列 |
| 功耗上限 | 300.00 W/卡 | `ready-gpu-oneshot-off.csv` `power.limit` 列 |
| 驱动版本 | **缺失**（本轮两个 `gpu.csv` 均无 `driver_version` 列） | — |

注：首轮 `ready-gpu.csv` 有 `driver_version` 列（595.99.02），本轮 csv 列集不同，
不能直接沿用；本轮驱动版本标为缺失。

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| Checkpoint | `/data/DeepSeek-V4.1-Flash-NVFP4` → `/models/DeepSeek-V4.1-Flash-NVFP4:ro` | `../../compose.yaml` |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `ready-container-oneshot-off.json` `Config.Env` |
| runtime 缓存卷 | `ds41-flash-nvfp4-tp8-runtime` → `/cache`（**复用首轮已缓存卷**） | `../../compose.yaml`；`../../reports/performance-oneshot-off-20261013.md` |

## 关键启动参数

**本轮无 `server.log` / 启动日志**，`non-default args` 不可得。以下取自容器
`Config.Env` 与 `Config.Cmd`（不是 vLLM 解析后的最终参数）：

| 参数 | 值 | 来源 |
|---|---|---|
| `MODEL` | `/models/DeepSeek-V4.1-Flash-NVFP4` | `Config.Env` |
| `SERVED_MODEL_NAME` | `DeepSeek-V4.1-Flash-NVFP4` | `Config.Env` |
| `TP` | 8 | `Config.Env` |
| `MAX_MODEL_LEN` | 131072 | `Config.Env` |
| `MAX_NUM_SEQS` | 32 | `Config.Env` |
| `MAX_NUM_BATCHED_TOKENS` | 4096 | `Config.Env` |
| `GPU_MEMORY_UTILIZATION` | 0.95 | `Config.Env` |
| `B12X_AUTOTUNE` | 1 | `Config.Env` |
| `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` | **0** | `Config.Env` |
| `VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE` | **0** | `Config.Env` |
| 推测解码 | `--mode dspark --draft-tokens 7 --adaptive-verification=true --adaptive-verification-cost-scale 0.5` | `Config.Cmd` |
| Engram | `--engram-table-memory ram` | `Config.Cmd` |
| `dtype` / `kv_cache_dtype` | **缺失**（无启动日志） | — |
| `pipeline_parallel_size` | **缺失**（无启动日志） | — |

本轮相对首轮的**唯一配置差异**：两个 oneshot 阈值由默认 98304 改为 **0**。
`../../reports/performance-oneshot-off-20261013.md` 记载「容器内变量读回为 `0` / `0`」。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| 启动到就绪 | 约 7 分钟（复用缓存卷；首轮约 36 分钟） | `../../reports/performance-oneshot-off-20261013.md` |
| GPU KV cache | **7,450,435 tokens**（本轮 `--kv-budget`）；每卡 KV 18.13 GiB | `benchmarks/.../manifest.json`；同上报告 |
| KV 最大并发 | **缺失**（无启动日志，无 `Maximum concurrency` 行） | — |
| `init engine` 耗时 | **缺失**（无启动日志） | — |
| 权重 / 激活 / CUDA graph 占用 | **缺失**（无启动日志） | — |
| Engram 主机内存映射 | **缺失**（无启动日志） | — |
| PCIe all-reduce 生效值 | **缺失**（无启动日志确认；仅容器 Env 为 0） | — |
| 冒烟 | 8 组全通过 | `smoke-oneshot-off.json` |

## 显存占用（本轮有真实采样）

| 时点 | 采样文件 | `memory.used` | 其他 |
|---|---|---|---|
| 服务就绪后 | `ready-gpu-oneshot-off.csv` | 70181–70225 MiB/卡 | 利用率 99%，功耗 173.26–185.28 W |
| 测试结束后 | `final-gpu-oneshot-off.csv` | 70207–70229 MiB/卡 | 利用率 0%，功耗 3.18–11.58 W |

**缺失项**：

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失**（本轮未停止容器） |

另注：

- `ready-gpu-oneshot-off.csv` 的「就绪后」采样显示利用率 99%、功耗 ~175 W，
  与首轮 `ready-gpu.csv` 的空闲态（利用率低、功耗 ~10 W）**状态不同**，说明该采样
  很可能落在压测进行中而非纯就绪瞬间；本文件按文件名前缀归为「就绪后」，
  但**实际时点无法从证据确定**。
- `final-gpu-oneshot-off.csv` **只有 4 列**（index、memory.used、utilization、power.draw），
  无表头行，与 `ready-gpu-oneshot-off.csv` 列集不同；无 `name` / `memory.total` /
  `driver_version` / 温度 / 时钟。
- 两个 csv 均**无时间戳列**。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 是否涉及腾退 | **证据未显示**：本记录无 k8s 腾退/恢复脚本、无 `maintenance.log`、无 `*-before.json` |
| 服务停止 | 本轮未停止：`final-container-oneshot-off.json` 仍 `running`，`RestartCount=0` |
| 恢复结果 | 不适用（未执行腾退） |

## 本轮测试配置（供对照）

`--suite full --rounds 5 --kv-budget 7450435`，并发 `1,2,4,8,16,32`，
上下文 `0 / 4k / 32k / 128k(121856)`，prefill `8k,32k`。
`manifest.json` 共 25 个 job，`exit_code` 全部为 0。

`bench-nvfp4-oneshot-off-ctx-run.log` 记录 3 个无效/缺失样本（保留，不入中位数）：

- `decode-1.json` / ctx=0 / C4：`capacity_limited=True`
- `decode-4k-4.json` / ctx=4096 / C4：`capacity_limited=True`
- `decode-128k-4.json` / ctx=121856 / C8：`capacity_limited=True`

## 缺失项汇总

1. 脚本起跑时刻与测试结束时刻（无 `Finished` 行、无 `finished` 文件）。
2. 本轮启动日志（`server.log`）：`non-default args`、`init engine` 耗时、KV 最大并发、
   权重/激活/CUDA graph 占用、Engram、PCIe all-reduce 生效值、`dtype`、`kv_cache_dtype`、
   `pipeline_parallel_size` 全部不可得。
3. 「测试前」与「测试进行中」两个时点的 `nvidia-smi` 采样。
4. `ready-gpu-oneshot-off.csv` 的实际时点（利用率 99% 与「就绪后」不符，无法确定）。
5. 两个 `gpu.csv` 的时间戳列；`final-gpu-oneshot-off.csv` 的表头与多数字段。
6. 本轮驱动版本（本轮 csv 无 `driver_version` 列）。
