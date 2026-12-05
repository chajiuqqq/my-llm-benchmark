# 部署记录：DeepSeek-V4.1-Flash TP6 / RTX PRO 6000 / full-20261204

**状态：尚未执行。** 本目录当前只有 `ds41-tp6-full.sh`，无 `server.log`、
`models.json`、`smoke.json`、`maintenance.log`、`results/`。
下面「计划值」全部来自脚本本身，**不是实测**；运行期字段一律标缺失。

## 时间

| 项 | 值 |
|---|---|
| 脚本起跑时刻 | **缺失**（未执行） |
| 测试结束时刻 | **缺失**（未执行） |
| manifest 创建时刻 | **缺失**（无 `results/manifest.json`） |

## 计划部署参数（来自 `ds41-tp6-full.sh`，非实测）

| 项 | 计划值 | 证据 |
|---|---|---|
| 方式 | `docker run` | `ds41-tp6-full.sh` |
| 服务容器名 | `ds41-tp6-full-1204` | `ds41-tp6-full.sh:6` |
| 客户端容器名 | `ds41-tp6-full-bench-1204` | `ds41-tp6-full.sh:7` |
| 镜像 | `sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `ds41-tp6-full.sh:5` |
| 端口 | `127.0.0.1:48163` → 容器 `8000` | `ds41-tp6-full.sh:85` |
| `MAX_MODEL_LEN` | 131072 | `ds41-tp6-full.sh:89` |
| `MAX_NUM_SEQS` | 128 | `ds41-tp6-full.sh:89` |
| `MAX_NUM_BATCHED_TOKENS` | 4096 | `ds41-tp6-full.sh:89` |
| 套件 | `--suite full --rounds 5`，客户端 `timeout 240m` | `ds41-tp6-full.sh:106`、`:108` |
| 权重挂载 | `/data2/DeepSeek-V4.1-Flash` → `/models/DeepSeek-V4.1-Flash:ro` | `ds41-tp6-full.sh` |

计划值与 `peak-20261204` 的差异：仅端口（48163 vs 48162）、容器名、套件与轮数
（full/5 vs legacy/3）、`--model-context-limit 131072` 显式传入；`MAX_NUM_SEQS=128`
与 peak 轮一致。**实际生效参数须以执行后的 `server.log` 为准。**

## 实际启动参数

**缺失**（无 `server.log`，`non-default args` 不可得）。

## 服务就绪情况

**缺失**：无 `init engine` 耗时、无 `models.json`、无 `smoke.json`、无 KV cache tokens。

## 显存占用

**四个时点全部缺失**（未执行）。脚本同样只在腾退轮询（`ds41-tp6-full.sh:79`）与
收尾打印（`ds41-tp6-full.sh:48`）读显存，均未落盘——**执行前应先按 `AGENTS.md`
补上采样与落盘，否则本轮会重复前两轮的缺失。**

## 腾退与恢复

| 项 | 计划值 | 证据 |
|---|---|---|
| 校验的 deployment | `cg-local/d-705400127`、`cg-local/d-769001443`、`cg-tenant/d-20` | `ds41-tp6-full.sh:8` |
| 停用的版本 | `d-705400127-v1`、`d-769001443-v1`、`d-705400127-v2`、`d-769001443-v2` | `ds41-tp6-full.sh:9` |
| 缩容 | `cg-tenant/d-20` → 0 | `ds41-tp6-full.sh:70` |
| 恢复机制 | `trap restore EXIT` + `trap 'exit 130' INT TERM` | `ds41-tp6-full.sh:64` |
| 恢复结果 | **缺失**（未执行） | — |

## 缺失项汇总

1. 全部时间字段（未执行）。
2. 实际启动参数（无 `server.log`）。
3. 服务就绪与 KV cache（无日志、无 `models.json`、无 `smoke.json`）。
4. 四个时点 `nvidia-smi` 显存采样。
5. 腾退与恢复结果。
6. `results/manifest.json` 与全部测试数据。
