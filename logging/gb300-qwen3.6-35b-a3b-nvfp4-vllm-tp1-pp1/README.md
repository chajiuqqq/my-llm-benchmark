# gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1

Qwen3.6-35B-A3B-NVFP4 在 `gb3admin` 单张 NVIDIA GB300 上的 vLLM 0.34.0 TP1/PP1
基础性能测试与峰值吞吐测试，**MTP-3 推测解码、前缀缓存关闭**。

| 项 | 值 |
|---|---|
| 模型 | `Qwen3.6-35B-A3B-NVFP4`（`/data/Qwen3.6-35B-A3B-NVFP4`，22G，modelopt `MIXED_PRECISION`，`kv_cache_quant_algo=FP8`） |
| 引擎 | vLLM 0.34.0（`docker.1ms.run/vllm/vllm-openai:latest`），TP1 / PP1，MTP-3，**前缀缓存关闭** |
| 硬件 | `gb3admin` `172.200.9.163`，1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，单卡无 NVLink |
| 上下文 | `max_model_len=262144`，`max_num_seqs=128`，`max_num_batched_tokens=8192`，`gpu_memory_utilization=0.9`，`kv_cache_dtype=fp8` |
| KV cache | 17,068,925 tokens（两轮相同） |
| 启动到就绪 | 190 s（full）／191 s（peak） |
| 轮次 | `full-20261208`（5 轮，decode `0,4k,32k,128k,256k` × `1,2,4,8,16,32`，冷 prefill `8k,32k`）；`peak-20261208`（3 轮，`0,32k` × `1..128`） |

部署脚本：[`deployment/qwen36-35b-a3b-nvfp4-gb300-tp1-deploy.sh`](../../deployment/qwen36-35b-a3b-nvfp4-gb300-tp1-deploy.sh)；
本记录专属 bench 脚本：[`bench-full.sh`](bench-full.sh)、[`bench-peak.sh`](bench-peak.sh)
（每轮目录内各留一份副本；脚本自起服务，trap 收尾写 `deployment.md` / `deployment.json` / 四时点 `gpu-memory.log`）。

## 基础矩阵结论（`full-20261208`，5 轮中位数）

合计 TPS / 单请求 TPS（tok/s）；INVALID 格的原始值保留在 `results/samples.csv`。

| 场景 | C1 | C2 | C4 | C8 | C16 | C32 |
|---|---:|---:|---:|---:|---:|---:|
| 0（77 tok） | 624.94 / 626.75 | 1103.90 / 555.03 | 1915.09 / 486.15 | INVALID | 4935.12 / 310.93 | INVALID |
| 4K | 622.52 / 630.23 | INVALID | 1870.01 / 483.56 | 3080.30 / 390.65 | 4619.08 / 287.67 | 7335.15 / 226.50 |
| 32K | 586.71 / 617.06 | INVALID | 1700.13 / 434.08 | INVALID | INVALID | 6329.81 / 164.26 |
| 128K | INVALID | INVALID | INVALID | INVALID | 3303.25 / 148.42 | 4290.58 / 79.20 |
| 256K（252928 tok） | 401.55 / 493.52 | INVALID | INVALID | INVALID | 2507.59 / 88.49 | 3083.26 / 43.57 |

冷 prefill（C1，5 轮中位数，client 口径）：8K TTFT 0.168 s / 48760 tok/s；
32K TTFT 0.574 s / 57138 tok/s。

MTP-3 有效接受长度（`accepted_length`）全程 2.55–2.63 tok/step，与并发和上下文基本无关。

完整表格见 [`full-20261208/results/summary.md`](full-20261208/results/summary.md)，
逐轮指标见 `results/samples.csv`，原始 JSON 与日志同目录。

### 无效格子说明（`work_exit=1`）

两类原因，均已核对原始数据，**不是 KV 预算不足**（预算 17,068,925 tokens，
`32 × (252928 + 8192) = 8,355,840` 远未超限，manifest 的 `kv_budget_exceeded` 为空）：

- **生成内容循环（`loop_detected=True`）**：`decode-2.json` ctx=0 C32（`num_errors=32`）、
  `decode-4.json` ctx=0 C8（`num_errors=8`）。`ready_reason=loop_detected_during_measurement`，
  `loop_diagnostics` 记录了重复周期（模型在 temperature=1 下陷入复读）。属真实无效格子。
- **调度器队列采样触发 `capacity_limited` / `underfilled`**：集中在 128K 与 256K 的
  中低并发档，以及 32K 的 C8/C16。原始数据显示 `avg_queue_reqs` 仅 0.10、
  `queue_fraction` 0.03–0.07、`max_running_reqs` 已达目标并发，
  即长输入 prefill 阶段的瞬时排队被判为容量受限，而非稳态容量瓶颈。

按流程「任一轮无效则整格 INVALID」，以上格子不进中位数。30 个 job 全部产出原始 JSON，
有效格子 17 个，INVALID 13 个。

## 峰值吞吐与承载并发（`peak-20261208`，3 轮中位数）

固定上下文 `0` 与 `32k`，并发阶梯 `1,2,4,8,16,32,48,64,96,128`。

### 短提示（context=0，77 tok）

| 并发 | 合计 TPS | 增幅 | 单请求 TPS |
|---:|---:|---:|---:|
| 1 | 621.53 | — | 624.72 |
| 2 | 1107.09 | +78.1% | 552.31 |
| 4 | 1899.74 | +71.6% | 483.69 |
| 8 | 3181.49 | +67.5% | 400.52 |
| 16 | 4907.05 | +54.2% | 309.67 |
| 32 | 7326.24 | +49.3% | 233.85 |
| 48 | 8768.44 | +19.7% | 185.05 |
| 64 | 10605.74 | +21.0% | 168.48 |
| 96 | 12260.78 | +15.6% | 129.93 |
| 128 | 13202.79 | +7.7% | 105.56 |

- **最高实测档位 C128，合计 13202.79 tok/s，单请求 105.56 tok/s。**
- **两个终止条件在 C128 均未触发**：增幅 +7.7% 仍高于 5%，单请求 TPS 105.56 远高于 20。
  即在本次实测范围内短提示场景**尚未到达系统峰值**，吞吐到 `max_num_seqs=128` 仍在增长；
  受槽位上限约束，最高实测并发为 128。
- 承载并发按判定规则无法给出（无峰值触发档位）；只看单请求 TPS ≥ 20 时 C128 仍满足。

### 长上下文（32K，32768 tok）

| 并发 | 合计 TPS | 增幅 | 单请求 TPS |
|---:|---:|---:|---:|
| 1 | 571.84 | — | 598.68 |
| 2 | 1007.11 | +76.1% | 521.32 |
| 4 | 1693.64 | +68.2% | 430.22 |
| 8 | 2555.46 | +50.9% | 319.68 |
| 16 | 3791.87 | +48.4% | 181.17 |
| 32 | 6319.53 | +66.7% | 164.62 |
| 48 | 7324.26 | +15.9% | 117.68 |
| 64 | 8521.13 | +16.3% | 96.89 |
| 96 | 9272.25 | +8.8% | 64.53 |
| 128 | 9933.76 | +7.1% | 48.93 |

- **最高实测档位 C128，合计 9933.76 tok/s，单请求 48.93 tok/s。**
- **两个终止条件同样均未触发**（+7.1% ≥ 5%，48.93 ≥ 20），32K 场景到 C128 也未到峰值。
- C1 / C4 / C8 / C16 在汇总中为 INVALID（同上，瞬时排队触发 `capacity_limited`）；
  表中数值为 `samples.csv` 中位数原始值，仅供趋势参考，**不能作为该档有效结果引用**。

单请求 TPS 全部取 `output_tps_per_user_avg`，未用 `aggregate_tps / C` 代替。

## 与其他记录的关系

- [`pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md)：
  同 checkpoint、MTP-2、**前缀缓存开启**、RTX PRO 6000 96 GB。
- [`gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md)：
  同 checkpoint、MTP-3、前缀缓存关闭、GB10 统一内存。

三条记录的硬件、推测解码长度与前缀缓存开关不同，**不能直接做同口径对比**；
本记录只作为该 checkpoint 在 GB300 上的独立实测。

## 未做的事

- 未更新站点与 `reports/` 跨记录汇总。
