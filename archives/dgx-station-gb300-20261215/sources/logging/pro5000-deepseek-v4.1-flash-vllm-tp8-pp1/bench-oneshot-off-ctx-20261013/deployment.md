# 部署记录：DeepSeek-V4.1-Flash TP8 / RTX PRO 5000 / bench-oneshot-off-ctx-20261013

**轮次说明**：oneshot off 上下文 5 轮（v6，当前采用）——v6 完整验证。

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 脚本起跑时刻 | **缺失**（脚本未记录，无 `finished` 文件） | — |
| 首个结果文件时间戳 | 2026-10-13T15:19:43.437145 | `decode-1.json` `metadata.timestamp` |
| 最后结果文件时间戳 | 2026-10-13T16:48:41.049002 | `prefill-5.json` `metadata.timestamp` |
| manifest 创建时刻 | 20261013T151522.304645Z | `manifest.json` `created_utc` |
| 测试结束时刻 | **缺失**（无 `Finished` 行） | — |

说明：**本轮无 `server.log`。** 结果文件 `metadata.timestamp` **不带时区后缀**；本轮无带时区的时间证据，**具体时区无法确定**。

时间跨度（按结果文件时间戳，**不含**部署与启动耗时）：2026-10-13T15:19:43.437145 → 2026-10-13T16:48:41.049002。

## 部署方式

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | docker compose（远端 `/home/devv/ds41-flash-tp8/compose.yaml`） | `../../README.md` |
| 容器名 | `ds41-flash-tp8` | `../../README.md`；`manifest.json` job 命令 `docker exec ds41-flash-tp8` |
| 镜像 ID | **缺失**（无 `container.json`） | — |
| 容器启动时刻 / 重启次数 | **缺失** | — |
| API base | `http://127.0.0.1:8000`（loopback 客户端） | `manifest.json` / 结果 JSON `metadata.server` |

## 主机与硬件

| 项 | 值 | 证据 |
|---|---|---|
| 主机 | `aiserver-test` `100.91.163.25` | `../../README.md` |
| 卡型与数量 | 8 x NVIDIA RTX PRO 5000 72GB Blackwell | `../../README.md`；`gpu.csv` / `server-env.txt` 的 `name` 列 |
| 驱动版本 | 595.99.02 | `../../README.md`；nvfp4 同机 `ready-gpu.csv` `driver_version` 列 |
| 每卡总显存 | 71.12 GiB | `../../README.md`（本轮无 `server.log`） |

## 权重与离线

| 项 | 值 | 证据 |
|---|---|---|
| 宿主机权重路径 | `/data/DeepSeek-V4.1-Flash` | `../../README.md` |
| 容器内挂载 | `/models/DeepSeek-V4.1-Flash`，只读 | 同上 |
| 离线开关 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` | `compose-resolved.yaml` / `server-env.txt` |
| runtime 缓存卷 | `ds41-flash-tp8-runtime` → `/cache` | `../../README.md` |

## 关键启动参数

**缺失**：本轮无 `server.log`，`non-default args` 不可得，无法给出实测启动参数。

`server-env.txt` 记录的容器启动命令：`["--checkpoint","original","--engram-table-memory","ram","--mode","dspark","--draft-tokens","7","--adaptive-verification=true","--adaptive-verification-cost-scale","0.5"]`（**容器 `env` 中的模型参数见该文件**，但不是 vLLM 解析后的 `non-default args`）。

`server-env.txt` 记录镜像 `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`、`restarts=0`、`state=running`。

## 服务就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| `init engine` 耗时 | **缺失**（无 `server.log`） | — |
| GPU KV cache | **缺失**（无 `server.log`） | — |
| 每卡可用 KV 显存 / 权重占用 | **缺失** | — |
| Engram / PCIe all-reduce | **缺失** | — |
| 本轮 `--kv-budget` | 5244362 | `manifest.json` |
| 冒烟 | **缺失**（本轮无 `smoke.log` / `smoke.json`） | — |

## 显存占用

**四个时点的带时间戳 `nvidia-smi` 采样全部缺失。**

- `server-env.txt` 内含一次 `nvidia-smi`（**无时间戳**）：`memory.used` 70165–70205 MiB/卡，温度 27–28 °C，显存时钟 405 MHz、功耗上限 300 W。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

## 腾退与恢复

| 项 | 值 |
|---|---|
| 是否涉及腾退 | **证据未显示**：本记录目录无 k8s 腾退/恢复脚本、无 `maintenance.log`、无 `*-before.json` |
| 恢复结果 | **缺失** |

本轮服务为常驻 compose（`restart: unless-stopped`），测试通过 `docker exec` 在容器内跑客户端；记录中未见停用其他负载的动作。

## 本轮测试配置（供对照）

`--suite full --rounds 5`，`--kv-budget 5244362`，并发 `1,2,4,8,16,32`，`--model-context-limit 131072`。

`manifest.json` 共 25 个 job：`exit_code=0` 25 个，`exit_code` 缺失 0 个。

## 缺失项汇总

1. 脚本起跑时刻（无 finished 文件、无脚本时间戳）。
2. 测试结束时刻（无 Finished 行）。
3. 四个时点的带时间戳 nvidia-smi 采样。
4. 实际启动参数（无 server.log，non-default args 不可得）。
5. 服务就绪耗时、KV cache tokens、Engram/PCIe all-reduce 细节。
6. container.json（镜像 ID、容器启动时间、重启次数）。
