# pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1

Qwen3.6-35B-A3B（NVFP4 + MTP2）在 aiserver03 单张 RTX PRO 6000 Blackwell
（96 GB，PCIe 无 NVLink）上的 vLLM 0.29.0 TP1/PP1 基础性能测试。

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

## 结论（5 轮中位数）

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

## 无效格子说明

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

## 与 GB10 记录的关系

可比对象为 [`gb10-qwen3.6-35b-a3b-vllm-tp1-pp1`](../gb10-qwen3.6-35b-a3b-vllm-tp1-pp1/REPORT.md)
（2026-11-18，单轮，GB10 统一内存，NVFP4-Fast + MTP2，262144 上下文）。
两者 checkpoint 与量化不完全相同（GB10 为 NIM `NVFP4-Fast` 配方，本轮为
modelopt `MIXED_PRECISION` + FP8 KV），且 GB10 仅单轮、并发到 C8，
**不能直接做同口径对比**；本记录只作为同模型在 PCIe 独显上的独立实测。

## 未做的事

- 未跑峰值吞吐与承载并发阶梯测试（`README.md` 第 6 节要求），需要时另起一轮。
- 未更新站点与 `reports/` 跨记录汇总。
