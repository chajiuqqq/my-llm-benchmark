# DeepSeek-V4.1-Flash / TP6 RTX PRO 6000：系统峰值吞吐与承载并发测试

测试日期：2026-12-04（UTC）。主机 `aiserver03`（`10.10.80.30`），6 × RTX PRO 6000
Blackwell Server Edition 96GB（SM120，PCIe 无 NVLink），驱动 580.178.04。
容器 `ds41-tp6-peak-1204`，镜像
`sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522`，
端口 `127.0.0.1:48162`。

本轮目的：上一条记录 `results-20261204` 只跑了 legacy 单轮 C1–C32，C32 合计
1257.12 tok/s 仍在增长，**没有峰值数据**。本轮按仓库 README 第 6 节把并发阶梯拉到
C128，定位吞吐拐点与承载并发。

## 配置

与 `results-20261204` 相同的部署参数，**唯一改动是 `MAX_NUM_SEQS` 由 32 提到 128**：

| 项 | 值 |
|---|---|
| TP / PP / DCP | 6 / 1 / 1 |
| `MAX_MODEL_LEN` | 131072 |
| `MAX_NUM_SEQS` | **128**（上一条记录为 32） |
| `MAX_NUM_BATCHED_TOKENS` | 4096 |
| `GPU_MEMORY_UTILIZATION` | 0.95 |
| `B12X_AUTOTUNE` | 0 |
| oneshot 阈值 | `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0`、`..._FUSED_ADD_RMS_NORM_MAX_SIZE=0` |
| 推测解码 | dspark `--draft-tokens 7`、`--adaptive-verification=true`、`--adaptive-verification-cost-scale 0.5` |
| Engram | `--engram-table-memory ram` |
| KV cache | 13,713,898 logical tokens（`Maximum concurrency for 131,072 tokens per request: 104.63x`） |

提槽位的原因：工具会把「请求并发 > 服务槽位导致排队」判为 `capacity_limited` →
INVALID，`MAX_NUM_SEQS=32` 时 C48 以上无法得到有效格子。

启动日志确认 `tensor_parallel_size=6`、`pipeline_parallel_size=1`、`max_num_seqs=128`、
`Using B12X PCIe all-reduce (algorithm=oneshot, one-shot max=0, fused max=0, two-shot bf16 max=off, DMA min=6291456)`。

## 测试口径

镜像内 `llm_decode_bench.py` v0.7.9（SHA-256
`e8c75b34e5ecbf1f0aca99cb1dfe9660f3838bbc79b81369321db80dbb5e5faa`，与 `benchmark/README.md`
记录一致），远端 loopback 客户端，15 秒预热、30 秒稳态窗口，respect EOS、
max_tokens=8192、temperature 1、exact `/tokenize` 校准，关闭硬件监控与 resume。

- decode：context=0（实际输入 91 tokens），并发 1,2,4,8,16,32,48,64,96,128，**3 轮取中位数**
- 冷 prefill：8K，3 轮
- `--kv-budget 13713898`、`--model-context-limit 131072`、`--suite legacy`

10 个 decode 单元格与 prefill 单元格三轮全部 `ok`：无请求错误、无容量限制、无排队、
无预热超时、无 underfilled，`planned_cells` 中 `kv_budget_exceeded` 为 0，6 个 job
退出码均为 0。

## 结果（3 轮中位数）

| 并发 | 合计 TPS | 单请求 TPS | TPOT avg ms | 有效并发 | 队列 | 相对上一档 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 197.94 | 197.91 | 5.05 | 1.0 | 0 | — |
| 2 | 288.84 | 142.61 | 7.01 | 2.0 | 0 | +45.93% |
| 4 | 418.44 | 104.47 | 9.58 | 4.0 | 0 | +44.87% |
| 8 | 590.80 | 74.20 | 13.49 | 8.0 | 0 | +41.19% |
| 16 | 812.06 | 52.03 | 19.28 | 16.0 | 0 | +37.45% |
| 32 | 1290.61 | 40.93 | 24.46 | 32.0 | 0 | +58.93% |
| 48 | 1517.73 | 32.26 | 31.05 | 48.0 | 0 | +17.60% |
| 64 | 1710.64 | 27.29 | 36.69 | 64.0 | 0 | +12.71% |
| **96** | **1857.03** | 19.62 | 51.03 | 96.0 | 0 | +8.56% |
| 128 | 1781.33 | 14.02 | 71.39 | 128.0 | 0 | −4.08% |

冷 prefill 8K：13012 tok/s（TTFT 0.63 s，prompt 8194 tokens）。

## 峰值判定

按仓库 README 第 6 节口径（吞吐增幅 < 5% 或单请求 TPS < 20 tok/s 即触发）：

- **峰值档位 C96**，合计 **1857.03 tok/s**，触发条件为**单请求 TPS 19.62 < 20**。
- C128 同时触发两条：吞吐 −4.08%（< 5%）且单请求 14.02 tok/s，确认已过拐点。
- **承载并发 = C64**：C64 仍满足增幅 +12.71% ≥ 5% 且单请求 27.29 tok/s ≥ 20，
  是峰值触发前最后一个有效档位。

阶梯覆盖到拐点之后一档（C128），满足「拐点后至少一档」的要求。

## 与 8 × RTX PRO 5000 的对比

Pro 5000 基线取 `../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1` 的 **v6**
（`bench-oneshot-off-ctx-20261013`，5 轮中位数，`MAX_NUM_SEQS=32`，KV 5,244,362）。

| 并发 | TP6 PRO 6000（6 卡） | TP8 PRO 5000（8 卡） | 总吞吐比 | 每卡吞吐 TP6 / PRO 5000 |
|---:|---:|---:|---:|---:|
| 1 | 197.94 | 185.36 | 1.068 | 32.99 / 23.17（×1.42） |
| 2 | 288.84 | 330.68 | 0.873 | 48.14 / 41.33（×1.17） |
| 4 | 418.44 | 464.36 | 0.901 | 69.74 / 58.05（×1.20） |
| 8 | 590.80 | 631.67 | 0.935 | 98.47 / 78.96（×1.25） |
| 16 | 812.06 | 784.49 | 1.035 | 135.34 / 98.06（×1.38） |
| 32 | 1290.61 | 1252.36 | 1.031 | 215.10 / 156.54（×1.37） |

口径限制（不能忽略）：

- **严格可比范围只有 C1–C32。** Pro 5000 记录的槽位是 32，最高只测到 C32 且吞吐
  仍在增长（+59.6%），因此 C48 以上只有 TP6 单边数据，**Pro 5000 没有峰值数据**。
- 两边**卡数不同**（6 vs 8）、**显存不同**（96GB vs 72GB）、**KV 预算不同**
  （13,713,898 vs 5,244,362）、**槽位不同**（128 vs 32）、**轮数不同**（3 vs 5）、
  **日期与驱动不同**（2026-12-04 / 580.178.04 vs 2026-10-13 / 595.99.02）。
  因此总吞吐比不能归因于单一硬件因素。
- 每卡吞吐 = 同一并发下合计 TPS ÷ 卡数，**不是**单请求速度。
- 吞吐含推测解码接受长度影响，两边均开启 dspark K7 自适应验证。

## 现场恢复

脚本 `ds41-tp6-peak.sh` 临时停用 `cg-local` 的 4 个 singlenodedeployment 版本并把
`cg-tenant/d-20` 缩容，跑完后自动恢复。收尾日志：
`Finished 2026-12-04T17:29:00+00:00 work_exit=0 restore_exit=0`，三个 deployment
均 `1/1`，GPU 占用回到测试前的 86799 / 0 / 0 / 0 / 24397 / 24397 MiB。

## 文件

| 文件 | 内容 |
|---|---|
| `ds41-tp6-peak.sh` | 本轮部署 + 测试 + 恢复脚本 |
| `server.log` | 服务启动日志 |
| `models.json` / `smoke.json` | `/v1/models` 与冒烟生成 |
| `maintenance.log` | 脚本全流程输出（含恢复） |
| `results/manifest.json` | 计划、命令、退出码、客户端 SHA-256 |
| `results/samples.csv` | 每轮每格原始指标 |
| `results/summary.md` | 按并发汇总的中位数 |
| `results/decode-{1,2,3}.json/.log` | 三轮 decode 原始数据与日志 |
| `results/prefill-{1,2,3}.json/.log` | 三轮冷 prefill 原始数据与日志 |
