# pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1

Qwen3.6-35B-A3B-NVFP4 在 aiserver03 单张 RTX PRO 6000 Blackwell
（96 GB，PCIe 无 NVLink）上的 vLLM 0.29.0 TP1/PP1 性能测试，含基础矩阵与峰值吞吐两套。

| 轮次 | 日期 | 卡 | MTP | 前缀缓存 | 目录 |
|---|---|---|---|---|---|
| 基准 | 2026-12-06 | GPU5 | MTP-2 | 开（vLLM 默认） | `full-20261206` / `peak-20261206` |
| 本轮 | 2026-12-07 | GPU2 | **MTP-3** | **关闭** | `full-20261207-gpu2-mtp3-nopc` / `peak-20261207-gpu2-mtp3-nopc` |

## 本轮（GPU2 · MTP-3 · 关闭前缀缓存）

| 项 | 值 |
|---|---|
| 模型 | `Qwen3.6-35B-A3B-NVFP4`（`/data2/Qwen3.6-35B-A3B-NVFP4`，modelopt MIXED_PRECISION） |
| 引擎 | vLLM 0.29.0，TP1 / PP1，**MTP-3** 推测解码，FP8 KV cache，**`--no-enable-prefix-caching`** |
| 硬件 | aiserver03 `10.10.80.30`，**GPU2**，驱动 580.178.04，PCIe 无 NVLink |
| 上下文 | `max_model_len=262144`，`max_num_batched_tokens=8192`，`gpu_memory_utilization=0.85` |
| 槽位 / KV | full：`max_num_seqs=64`、`max_cudagraph_capture_size=256`、KV 4,755,486 tokens；peak：`max_num_seqs=128`、`max_cudagraph_capture_size=512`、KV 4,732,184 tokens |
| 轮次 | `full-20261207-gpu2-mtp3-nopc`（5 轮，decode `0,4k,32k,128k,256k` × `1,2,4,8,16,32`，冷 prefill `8k,32k`）；`peak-20261207-gpu2-mtp3-nopc`（3 轮，仅 `0,32k` × `1..128`） |

脚本：[`full-20261207-gpu2-mtp3-nopc/bench-full.sh`](full-20261207-gpu2-mtp3-nopc/bench-full.sh)、
[`peak-20261207-gpu2-mtp3-nopc/bench-peak.sh`](peak-20261207-gpu2-mtp3-nopc/bench-peak.sh)；
部署参数见各目录 `deployment.md` / `deployment.json` / `server.log`。

### 基础矩阵结论（`full-20261207-gpu2-mtp3-nopc`，5 轮中位数）

| 场景 | C1 合计 TPS | C8 合计 TPS | C32 合计 TPS | C1 单请求 TPS |
|---|---:|---:|---:|---:|
| 0（77 tok） | 327.97 | INVALID | 3459.94 | 326.94 |
| 4K | 328.03 | 1585.02 | 3387.02 | 330.03 |
| 32K | 305.11 | INVALID | 2553.19 | 322.94 |
| 128K | 289.44 | 930.90 | 1338.20 | 290.57 |
| 256K（252928 tok） | INVALID | 658.14 | INVALID | INVALID |

冷 prefill（C1，5 轮中位数）：8K TTFT 0.284 s / 28814 tok/s；32K TTFT 1.377 s / 23798 tok/s。
MTP-3 有效接受长度 `server_accept_len_effective` 全程 2.48–2.76 tok/step（中位 2.58）。
完整表格见 [`full-20261207-gpu2-mtp3-nopc/results/summary.md`](full-20261207-gpu2-mtp3-nopc/results/summary.md)，
逐轮指标见 `results/samples.csv`，原始 JSON 与日志同目录。

### 本轮无效格子说明

`work_exit=1`，30 格中 26 格 `ok`，4 格 INVALID，原始数据已核对：

- **256K × C32 全部 5 轮缺失**：计划阶段即因 KV 预算超限被跳过
  （`32 × (252928 + 8192) = 8,355,840 > 4,755,486`），记录在 `manifest.json` 的
  `kv_budget_exceeded`。属容量受限，如实记为「受 KV 预算限制，256K 最高实测并发为 16」。
- **0 × C8（第 3 轮）`num_errors=8; loop_detected=True`**、**32K × C8（第 5 轮）`num_errors=8; loop_detected=True`**：
  服务侧过载，按流程「任一轮无效则整格 INVALID」标记，原始数值保留在 `samples.csv`。
- **32K × C2（第 3 轮）`underfilled=True`**、**4K × C2（第 4 轮）`underfilled=True`**、
  **256K × C1（第 4 轮）`effective concurrency <95% of target`**：同样按整格 INVALID 处理。

### 峰值吞吐与承载并发（`peak-20261207-gpu2-mtp3-nopc`，3 轮中位数）

#### 短提示（context=0，77 tok）

| 并发 | 合计 TPS | 增幅 | 单请求 TPS |
|---:|---:|---:|---:|
| 1 | 325.51 | — | 324.19 |
| 2 | 609.36 | +87.2% | 301.97 |
| 4 | 1024.81 | +68.2% | 259.53 |
| 8 | 1614.12 | +57.5% | 204.13 |
| 16 | 2418.27 | +49.8% | 153.61 |
| 32 | 3456.50 | +42.9% | 110.51 |
| 48 | 4087.87 | +18.3% | 87.51 |
| 64 | 4668.41 | +14.2% | 74.72 |
| 96 | 5218.25 | +11.8% | 55.82 |
| 128 | 5742.15 | +10.0% | 46.19 |

- **峰值档位 C128，合计 5742.15 tok/s；承载并发 128**。
- **两个终止条件在 C128 均未触发**：增幅 +10.0% 仍高于 5%，单请求 TPS 46.19 仍高于 20。
  即在本次实测范围内短提示场景**尚未到达系统峰值**，吞吐到 `max_num_seqs=128` 仍在增长；
  受槽位上限约束，最高实测并发为 128。

#### 长上下文（32K，32768 tok）

| 并发 | 合计 TPS | 增幅 | 单请求 TPS |
|---:|---:|---:|---:|
| 1 | 304.95 | — | 322.87 |
| 2 | 532.89 | +74.7% | 272.52 |
| 4 | 931.73 | +74.8% | 224.99 |
| 8 | 1364.32 | +46.4% | 154.94 |
| 16 | 1941.77 | +42.3% | 99.94 |
| 32 | 2565.32 | +32.1% | 56.27 |
| 48 | 2855.99 | +11.3% | 37.67 |
| 64 | 3107.10 | +8.8% | 28.34 |
| 96 | INVALID | — | — |
| 128 | — | — | — |

- **峰值档位 C64，合计 3107.10 tok/s；承载并发 64**。
- **C96 三轮均无效，不计入峰值档位**：第 1、3 轮 `num_errors=96; loop_detected=True`
  （服务侧过载），第 2 轮 `capacity_limited=True; underfilled=True; warmup_timed_out=True`。
  阶梯未能覆盖到拐点之后的一档有效数据，因此 **32K 场景「吞吐停滞」条件未被有效验证**；
  C64 是最后一个有效档位，其单请求 TPS 28.34 仍高于 20。
- **C128 三轮全部缺失**：计划阶段即因 KV 预算超限被跳过
  （`128 × (32768 + 8192) = 5,242,880 > 4,732,184`），记录在 `manifest.json` 的
  `kv_budget_exceeded`。受 KV 预算限制，32K 最高实测并发为 96。

单请求 TPS 全部取 `output_tps_per_user_avg`，未用 `aggregate_tps / C` 代替。

### 与 2026-12-06 基准轮（GPU5 · MTP-2 · 前缀缓存开）的对照

两轮除卡号、MTP、前缀缓存外口径一致，但**同时变了三个变量**，不能把差异归因给单一开关；
下表只作同口径参考，不作因果结论。

| 场景 | 基准 C32 合计 TPS | 本轮 C32 合计 TPS | 基准 C1 单请求 TPS | 本轮 C1 单请求 TPS |
|---|---:|---:|---:|---:|
| 0 | 3392.43 | 3459.94 | 293.99 | 326.94 |
| 32K | 2841.27 | 2553.19 | 295.58 | 322.94 |
| 128K | 1861.37 | 1338.20 | 266.63 | 290.57 |

- 单请求 TPS 三档均上升（+11%～+12%），合计 TPS 在 32K / 128K 明显下降。
- 峰值短提示 C128：基准 6171.47 → 本轮 5742.15（-7.0%）；32K 峰值档位由 C96（3737.59）
  变为 C64（3107.10），本轮 C96 过载无效。

## 上一轮（2026-12-06，GPU5 · MTP-2 · 前缀缓存开）

| 项 | 值 |
|---|---|
| 模型 | `Qwen3.6-35B-A3B-NVFP4`（`/data2/Qwen3.6-35B-A3B-NVFP4`，modelopt MIXED_PRECISION） |
| 引擎 | vLLM 0.29.0，TP1 / PP1，MTP-2 推测解码，FP8 KV cache |
| 硬件 | aiserver03 `10.10.80.30`，GPU5，驱动 580.178.04 |
| 上下文 | `max_model_len=262144`，`max_num_seqs=64`，`max_num_batched_tokens=8192`，`gpu_memory_utilization=0.85` |
| KV cache | 4,747,504 tokens |
| 轮次 | `full-20261206`，5 轮，decode `0,4k,32k,128k,256k` × `1,2,4,8,16,32`，冷 prefill `8k,32k` |

部署脚本：[`deployment/qwen36-35b-a3b-nvfp4-pro6000-tp1-deploy.sh`](../../deployment/qwen36-35b-a3b-nvfp4-pro6000-tp1-deploy.sh)；
本记录专属 bench 脚本：[`full-20261206/bench-full.sh`](full-20261206/bench-full.sh)。

### 结论（5 轮中位数）

| 场景 | C1 合计 TPS | C8 合计 TPS | C32 合计 TPS | C1 单请求 TPS |
|---|---:|---:|---:|---:|
| 0（77 tok） | 292.15 | 1595.08 | 3392.43 | 293.99 |
| 4K | 298.00 | 1575.82 | 3315.21 | 298.41 |
| 32K | 291.05 | 1502.46 | 2841.27 | 295.58 |
| 128K | 256.04 | 1242.93 | 1861.37 | 266.63 |
| 256K（252928 tok） | 234.38 | 1019.48 | 1276.45（C16） | 235.83 |

冷 prefill（C1，5 轮中位数）：8K TTFT 0.308 s / 26631 tok/s；32K TTFT 1.408 s / 23276 tok/s。

完整表格见 [`full-20261206/results/summary.md`](full-20261206/results/summary.md)，
逐轮指标见 `results/samples.csv`，原始 JSON 与日志同目录。

### 无效格子说明

本轮 `work_exit=1`，原因有两类，均已核对原始数据：

- **256K × C32 全部 5 轮缺失**：计划阶段即因 KV 预算超限被跳过
  （`32 × (252928 + 8192) = 8,355,840 > 4,747,504`），记录在
  `manifest.json` 的 `kv_budget_exceeded`。属容量受限，如实记为「受 KV 预算限制，
  256K 最高实测并发为 16」，未降低并发或缩短输出。
- **32K × C2（第 3 轮）、128K × C2（第 3、4 轮）`underfilled=True`**：
  `effective_concurrency=1.9`、`num_errors=0`、`loop_detected=False`，
  原始数值保留在 `samples.csv`；按流程「任一轮无效则整格 INVALID」，
  这两格在汇总中标记 INVALID。

其余 27 格均为 `ok`。

### 峰值吞吐与承载并发（`peak-20261206`）

按根 `README.md` 第 6 节单独跑的一轮：固定上下文 `0` 与 `32k`，并发阶梯
`1,2,4,8,16,32,48,64,96,128`，3 轮取中位数。本轮为让阶梯能到 C128，
服务改用 `max_num_seqs=128`，并把 `--max-cudagraph-capture-size` 提到
`384`（MTP-2 下 decode_query_len=3，128 并发需 384 token 的 graph，否则高并发
会静默退回 eager）。KV cache 仍为 4,747,504 tokens。

脚本：[`peak-20261206/bench-peak.sh`](peak-20261206/bench-peak.sh)，
部署参数见同目录 `deployment.md` / `server.log`。

#### 短提示（context=0，77 tok）

| 并发 | 合计 TPS | 增幅 | 单请求 TPS |
|---:|---:|---:|---:|
| 1 | 299.69 | — | 302.74 |
| 2 | 575.34 | +92.0% | 287.83 |
| 4 | 1007.05 | +75.0% | 255.09 |
| 8 | 1595.88 | +58.5% | 201.85 |
| 16 | 2470.35 | +54.8% | 157.22 |
| 32 | 3473.97 | +40.6% | 110.82 |
| 48 | 4250.94 | +22.4% | 90.55 |
| 64 | 4880.87 | +14.8% | 77.88 |
| 96 | 5416.62 | +11.0% | 57.75 |
| 128 | 6171.47 | +13.9% | 49.37 |

- **峰值档位 C128，合计 6171.47 tok/s；承载并发 128**。
- **两个终止条件在 C128 均未触发**：增幅 +13.9% 仍高于 5%，单请求 TPS 49.37
  仍高于 20。即在本次实测范围内短提示场景**尚未到达系统峰值**，吞吐到
  `max_num_seqs=128` 仍在增长；受槽位上限约束，最高实测并发为 128。

#### 长上下文（32K，32768 tok）

| 并发 | 合计 TPS | 增幅 | 单请求 TPS |
|---:|---:|---:|---:|
| 1 | 289.99 | — | 294.48 |
| 2 | 550.57 | +89.9% | 280.48 |
| 4 | 940.34 | +70.8% | 236.60 |
| 8 | 1498.30 | +59.3% | 188.19 |
| 16 | 2212.51 | +47.7% | 137.04 |
| 32 | 2886.37 | +30.5% | 86.53 |
| 48 | 3227.62 | +11.8% | 62.67 |
| 64 | 3784.31 | +17.2% | 53.48 |
| 96 | 3737.59 | **-1.2%** | 33.92 |
| 128 | — | — | — |

- **峰值档位 C96，合计 3737.59 tok/s；承载并发 64**。
- **触发条件为吞吐停滞**：C96 相对 C64 增幅 -1.2%，低于 5% 阈值。
  单请求 TPS 33.92 仍高于 20，未触发该条件。
- **C128 三轮全部缺失**：计划阶段即因 KV 预算超限被跳过
  （`128 × (32768 + 8192) = 5,242,880 > 4,747,504`），记录在
  `manifest.json` 的 `kv_budget_exceeded`。受 KV 预算限制，32K 最高实测并发为 96。

单请求 TPS 全部取 `output_tps_per_user_avg`，未用 `aggregate_tps / C` 代替。

## 与 GB10 记录的关系

可比对象为 [`gb10-qwen3.6-35b-a3b-vllm-tp1-pp1`](../gb10-qwen3.6-35b-a3b-vllm-tp1-pp1/REPORT.md)
（2026-11-18，单轮，GB10 统一内存，NVFP4-Fast + MTP2，262144 上下文）。
两者 checkpoint 与量化不完全相同（GB10 为 NIM `NVFP4-Fast` 配方，本轮为
modelopt `MIXED_PRECISION` + FP8 KV），且 GB10 仅单轮、并发到 C8，
**不能直接做同口径对比**；本记录只作为同模型在 PCIe 独显上的独立实测。
另可参考 [`gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md)
（spark-189a，vLLM 0.34.0，MTP-3 + 关闭前缀缓存）；该轮为 GB10 统一内存、
`kv_cache_dtype=auto`、`gpu_memory_utilization=0.6`，与本轮硬件和 KV 口径均不同，
同样不能直接对比。

## 未做的事

- 未更新站点与 `reports/` 跨记录汇总。
