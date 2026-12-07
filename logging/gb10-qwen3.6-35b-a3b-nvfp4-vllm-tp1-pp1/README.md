# gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1

Qwen3.6-35B-A3B-NVFP4（ModelScope `nv-community` checkpoint）在 spark-189a 单张
NVIDIA GB10（121.69 GiB 统一内存）上的 vLLM 0.34.0 TP1/PP1 基础性能测试与峰值吞吐测试。

| 项 | 值 |
|---|---|
| 模型 | `Qwen3.6-35B-A3B-NVFP4`（`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`，modelopt，W4A16_NVFP4 experts + FP8 attention/linear） |
| 引擎 | vLLM 0.34.0（官方 `vllm/vllm-openai:latest`，经国内加速源拉取），TP1 / PP1，MTP-3 推测解码，**前缀缓存关闭** |
| 硬件 | spark-189a `10.10.20.79`，1 × NVIDIA GB10，驱动 580.196.07 |
| 上下文 | `max_model_len=262144`，`max_num_seqs=64`，`max_num_batched_tokens=8192`，`gpu_memory_utilization=0.6`，`kv_cache_dtype=auto` |
| KV cache | 1,985,248 tokens（full 轮）／1,948,983 tokens（首次启动） |
| 轮次 | `full-20261206`（5 轮，decode `0,4k,32k,128k,256k` × `1,2,4,8,16,32`，冷 prefill `8k,32k`）；`peak-20261207`（3 轮，`0,32k` × `1..128`） |

部署脚本：[`deployment/qwen36-35b-a3b-nvfp4-gb10-spark189a-tp1-deploy.sh`](../../deployment/qwen36-35b-a3b-nvfp4-gb10-spark189a-tp1-deploy.sh)；
本记录专属 bench 脚本：[`bench-full.sh`](bench-full.sh)、[`bench-peak.sh`](bench-peak.sh)。

## 基础矩阵结论（`full-20261206`，5 轮中位数）

| 场景 | C1 合计 TPS | C8 合计 TPS | C32 合计 TPS | C1 单请求 TPS |
|---|---:|---:|---:|---:|
| 0（77 tok） | 105.49 | 351.23 | 658.90 | 106.94 |
| 4K | 99.47 | 319.07 | 442.73 | 100.70 |
| 32K | 65.70 | 178.06 | 108.36 | 66.01 |
| 128K | 31.62 | 67.18 | — | 32.18 |
| 256K（252928 tok） | 18.10 | — | — | 18.52 |

完整表格见 [`full-20261206/results/summary.md`](full-20261206/results/summary.md)，
逐轮指标见 `results/samples.csv`，原始 JSON 与日志同目录。
MTP-3 有效接受长度（`accepted_length`）全程 2.37–2.92 tok/step。

### 无效格子说明

`work_exit=1`，全部源于 KV 预算不足，原始数据已核对：

- **128K × C16/C32、256K × C8/C16/C32 全部 5 轮缺失**：计划阶段即因 KV 预算超限被跳过
  （KV 预算 1,985,248 tokens；`32 × (131072 + 8192) = 4,456,448`、
  `8 × (252928 + 8192) = 2,088,960` 均超限），记录在 decode 日志的
  `∅ = skipped/hidden because the cell does not fit in KV cache`。
  属容量受限，如实记为「受 KV 预算限制，128K 最高实测并发为 8，256K 最高实测并发为 4」，
  未降低并发或缩短输出。

其余 24 格均为 `ok`。

## 峰值吞吐与承载并发（`peak-20261207`，3 轮中位数）

### context=0（短提示）

| 并发 | 合计 TPS | 单请求 TPS | 相对上一档增幅 |
|---:|---:|---:|---:|
| 1 | 102.71 | 106.08 | — |
| 2 | 171.28 | 86.07 | +66.8% |
| 4 | 246.70 | 62.96 | +44.0% |
| 8 | 350.12 | 45.00 | +41.9% |
| 16 | 493.76 | 32.27 | +41.0% |
| 32 | 665.07 | 22.17 | +34.7% |
| 48 | 763.47 | **17.10** | +14.8% |
| 64 | 833.09 | **14.06** | +9.1% |

- **峰值档位 C48**：触发条件为**单用户 TPS 低于 20**（17.10 tok/s）；
  吞吐此时仍在增长（+14.8%），C64 继续增至 833.09 TPS（+9.1%），但单用户进一步降到 14.06。
- **承载并发数 C32**：峰值判定触发之前最后一个同时满足「增幅 ≥ 5%」且
  「单用户 TPS ≥ 20」的档位（665.07 TPS，单用户 22.17 tok/s）。
- C96 / C128 无效：`num_errors=32/128`，`failure_reason=ReadTimeout`，
  C128 另有 `loop_detected=True`；属服务侧过载，不计入峰值档位。

### context=32K

| 并发 | 合计 TPS | 单请求 TPS |
|---:|---:|---:|
| 1 | 62.24 | 63.95 |
| 2 | 110.68 | 52.36 |
| 4 | 138.09 | 30.47 |
| 8 | 175.91 | **16.72** |
| 16 | 153.83 | 6.21 |
| 32 | 107.95 | 2.32 |

- **峰值档位 C8**：单用户 TPS 16.72 < 20；此后吞吐不再增长，C16（153.83）、
  C32（107.95）单调下降。
- **承载并发数 C4**：138.09 TPS，单用户 30.47 tok/s。
- C48 无效（`num_errors=4`、`ReadTimeout`）；C64/C96/C128 因 KV 预算不足在计划阶段跳过。

## 口径与限制

- GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A；
  四个时点的原始输出仍完整保存在各轮 `gpu-memory.log`，实际占用以 `server.log`
  的 KV 池（1,985,248 tokens / 42.95 GiB）与 OS MemTotal 为准。
- 测试期间主机运行 GNOME 桌面（Xorg / gnome-shell / Firefox），占用少量显存；
  测试前 GPU 上无其它推理负载，本轮未停用或缩容任何 deployment / 版本。
- `max_num_seqs=64`，C96 / C128 超出槽位上限，属配置容量上限而非硬件拐点。
- 与 [`gb10-qwen3.6-35b-a3b-vllm-tp1-pp1`](../gb10-qwen3.6-35b-a3b-vllm-tp1-pp1/REPORT.md)
  （2026-11-18，NIM NVFP4-Fast + MTP2，单轮）**不能直接同口径对比**：checkpoint
  （`nv-community` NVFP4 vs `unsloth` NVFP4-Fast）、引擎（NIM 1.7.0 / vLLM 0.24.0 vs
  vLLM 0.34.0）、推测解码长度（MTP2 vs MTP3）、前缀缓存（开 vs 关）均不同。
  本记录只作为该 checkpoint 在 GB10 上的独立实测。

## 未做的事

- 未更新站点与 `reports/` 跨记录汇总。
