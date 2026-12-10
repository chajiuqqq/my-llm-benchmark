# Qwen3.6-35B-A3B 报告索引

整理日期 2026-12-06。汇总本仓库内该模型的**全部**实测与公开数据来源。
**索引本身不含新测试**；各条目的口径以对应文件为准。

模型：`Qwen3.6-35B-A3B`（35B 总参 / 约 3B 激活 MoE，原生上下文 262,144，Apache-2.0，2026-04-16 发布）。

## 1. 我的实测（4 条记录）

| 记录 | 硬件 | 精度 / 推测解码 | 引擎 | 上下文 / 槽位 | 轮次 | 覆盖 |
|---|---|---|---|---|---|---|
| [`pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../../logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md) | 1× RTX PRO 6000 Blackwell 96GB（aiserver03，PCIe 无 NVLink） | NVFP4（modelopt MIXED_PRECISION）+ FP8 KV | vLLM 0.29.0 | 262,144 | **5 轮**（full）+ **3 轮**（peak） | 两轮：2026-12-06 基准轮（GPU5 · **MTP-2** · 前缀缓存开）；2026-12-07 重测轮（GPU2 · **MTP-3** · **前缀缓存关**）。decode 0/4K/32K/128K/256K × C1–C32；冷 prefill 8K/32K；峰值阶梯 0/32K × C1–C128 |
| [`gb10-qwen3.6-35b-a3b-vllm-tp1-pp1`](../../logging/gb10-qwen3.6-35b-a3b-vllm-tp1-pp1/REPORT.md) | 1× NVIDIA GB10（GIGABYTE AI TOP ATOM，128GB 统一内存） | NVFP4-Fast（unsloth@04147e3a）/ **MTP draft 2** | vLLM 0.24.0（NIM 1.7.0） | 262,144 / `max_num_seqs 16` | **单轮** | decode 0/4K/32K/128K/~242K × C1–C8；冷 prefill 4K–242K |
| [`gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../../logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md) | 1× NVIDIA GB10（spark-189a，121.69 GiB 统一内存） | NVFP4（nv-community，NVIDIA recipe）/ **MTP draft 3** | vLLM 0.34.0 | 262,144 / `max_num_seqs 64` | **5 轮**（full）+ **3 轮**（peak） | decode 0/4K/32K/128K/256K × C1–C32；冷 prefill 8K/32K；**峰值阶梯 0/32K × C1–C128** |
| [`gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../../logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md) | 1× NVIDIA GB300 256,703 MiB（gb3admin，单卡无 NVLink） | NVFP4（modelopt MIXED_PRECISION）+ FP8 KV / **MTP draft 3** | vLLM 0.34.0 | 262,144 / `max_num_seqs 128` | **5 轮**（full）+ **3 轮**（peak） | decode 0/4K/32K/128K/256K × C1–C32；冷 prefill 8K/32K；峰值阶梯 0/32K × C1–C128；**前缀缓存关闭** |

### 1.0a 三方对照（Spark / Pro 6000 / GB300）

[`three-way-spark-pro6000-gb300.md`](three-way-spark-pro6000-gb300.md) 是最新的跨硬件对照，
包含**主要指标横向对比（含峰值吞吐）**与 **step 耗时对比**；
配图 [`three-way-card.png`](three-way-card.png)（数据 `three-way-card-data.json`）。

Pro 6000 用的是 **2026-12-07 重测轮**（GPU2 · MTP-3 · 关闭前缀缓存）——
该轮把 MTP 档位和前缀缓存都对齐到了 Spark / GB300，是三方唯一能近似同口径的一组。

| 记录 | 峰值档位（0K） | 合计 TPS | 单请求 TPS | step 耗时 | 是否达拐点 |
|---|---:|---:|---:|---:|---|
| Spark GB10 | C64 | 833.09 | 14.06 | 3.102 ms | **是**（C48 单请求 17.10 < 20） |
| RTX PRO 6000 | C128 | 5742.15 | 46.19 | 0.443 ms | 否（+10.0%，槽位上限） |
| GB300 | C128 | 13202.79 | 105.56 | 0.194 ms | 否（+7.7%，槽位上限） |

**接受长度三方几乎相同**（中位数 2.595 / 2.569 / 2.588，区间互相重叠），
差异全部落在 step 耗时上；step 耗时 = `1000 / server_steps_per_s`，
已与 `server_engine_steps / measurement_seconds` 独立比对，全部格子偏差 < 1%。

**峰值倍数必须按同槽位读**：峰值口径 6.89×（Pro 6000 ÷ Spark）不能直读，
同槽位 C64 口径是 **5.60×**；GB300 ÷ Pro 6000 同为 C128，可直接比 **2.30×**。

### 1.0 唯一测到峰值拐点的一条

前两条**都没测到峰值**（Pro 6000 在 C32 仍 +38.7%，旧 GB10 在 C8 仍 +66.3%）。
第三条是本仓库**唯一**完整跑到拐点并给出承载并发数的记录，
详见 [`spark-gb10-nvfp4-full-and-peak.md`](spark-gb10-nvfp4-full-and-peak.md)。

| 上下文 | 峰值档位 | 触发条件 | 峰值时合计 TPS | 承载并发 | 承载时合计 TPS |
|---|---:|---|---:|---:|---:|
| 0 | C48 | 单用户 17.10 < 20 | 763.47 | **C32** | 665.07 |
| 32K | C8 | 单用户 16.72 < 20 | 175.91 | **C4** | 138.09 |

### 1.1 关键数值对照（单路 C1 / 合计 C8，tok/s）

| 上下文 | Pro 6000 单路 | Pro 6000 C8 合计 | GB10 单路 | GB10 C8 合计 |
|---|---:|---:|---:|---:|
| 0（77 tok） | 293.99 | 1595.08 | 73.00 | 302.36 |
| 4K | 298.41 | 1575.82 | 69.69 | 292.28 |
| 32K | 295.58 | 1502.46 | 66.98 | 264.32 |
| 128K | 266.63 | 1242.93 | 57.00 | 200.48 |
| 256K | 235.83 | 1019.48 | 50.06* | 161.84* |

*\* GB10 的 256K 档实测输入 248,180 tokens（目标 252,928，-1.88%），超出 `summarize.py` ±0.5% 容差，
原始 `summary.md` 标 INVALID；该格 0 错误、有效并发完整。Pro 6000 的 256K 档精确命中 252,928。*

### 1.2 接受长度与换算非 MTP

两份记录都落盘了 `accepted_length` 与 `steps_per_s`，可用 `TPS ÷ accept length` 换算非 MTP，
并用 `steps_per_s` 独立校验（Pro 6000 最大偏差 1.60%、均值 0.19%；GB10 0.00%）。

| 记录 | 接受长度范围 | C1 单路 MTP | C1 单路非 MTP |
|---|---|---:|---:|
| Pro 6000 | 2.23–2.33 | 293.99 | **131.62** |
| GB10 | 2.17–2.37 | 73.00 | **32.20** |

### 1.3 记录完整性

- **Pro 6000**：`work_exit=1`。256K×C32 因 KV 预算超限被跳过
  （32×(252928+8192)=8,355,840 > 4,747,504），256K 最高实测并发为 16；
  32K×C2、128K×C2 因 `underfilled` 标 INVALID。其余 27 格 `ok`。
- **GB10**：`deployment.md` / `deployment.json` / `gpu-memory.log` / `server.log` 齐备；
  256K 四格因输入偏差标 INVALID（见上）。

## 2. 公开数据来源（6 个）

| 来源 | 硬件 | 精度 / 推测解码 | 引擎 | 整理文件 |
|---|---|---|---|---|
| GPUwerk（2026-12-03 / 12-04） | DGX Spark（GB10） | NVFP4（nvidia@1355db6a0524）/ 无 MTP 与 MTP draft 3 | vLLM 0.34.1rc1 nightly | [`spark-gb10-gpuwerk.md`](spark-gb10-gpuwerk.md) |
| onprem.ai（2026-11-14） | 1× RTX PRO 6000 Blackwell | NVFP4（compressed-tensors）/ **EAGLE**（steps 3 / draft 4） | SGLang v0.5.17 | [`rtx-pro-6000-onprem-ai.md`](rtx-pro-6000-onprem-ai.md) |
| Millstone AI（2026-05-25） | 1× RTX PRO 6000 Blackwell 96GB | **FP8** / 无 MTP 与 MTP | vLLM（版本未公布） | [`rtx-pro-6000-millstoneai.md`](rtx-pro-6000-millstoneai.md) |
| NVIDIA 论坛 371810（2026-05-31 / 06-02） | DGX Spark / Jetson Thor / 6000 Pro | NVFP4（nvidia）/ MTP draft 3 | vLLM nightly；#11 楼为 0.22.1rc1 | [`rtx-pro-6000-nvidia-forum.md`](rtx-pro-6000-nvidia-forum.md) |
| note.com Pju（2026-05-04） | DGX Spark 兼容机（GB10） | **FP8 vs NVFP4**（RedHatAI）/ 无 MTP | vLLM 0.20.1 | [`spark-gb10-fp8-vs-nvfp4-note.md`](spark-gb10-fp8-vs-nvfp4-note.md) |
| 本仓库归档（GPU 未确认） | 未确认 | 未确认 | GenAI-Perf | [`../test-archive/qwen3.6-35b.md`](../test-archive/qwen3.6-35b.md) |

### 2.1 各来源与我方实测最接近的可比点

| 公开来源 | 可比指标 | 公开值 | 我方值 | 差异 |
|---|---|---:|---:|---:|
| onprem.ai（Pro 6000，EAGLE） | C1 单路 | 303.0 | 293.99 | **-3.0%** |
| NVIDIA 论坛（Pro 6000，Balanced） | 单路非 MTP（峰值÷接受长度） | 121.3 | 131.62 | **+8.5%** |
| GPUwerk（Spark，无 MTP） | C1 单路 | 82.0 | 73.00 | **-11.0%** |
| GPUwerk（Spark，MTP3） | C1 单路 | 120.0 | 73.00 | **-39.2%** |
| GPUwerk（Spark，无 MTP） | 单路非 MTP | 82.0 | 32.20 | **-60.7%** |

**Pro 6000 两侧都与公开数据接近（-3.0% / +8.5%），Spark 侧差距显著（-11% 至 -61%）。**
Spark 的变量：draft 2 vs 3、上下文 262K vs 32K、槽位 16 vs 64、vLLM 0.24 vs 0.34、checkpoint 不同。

## 3. 分析与方法文件

| 文件 | 内容 |
|---|---|
| [`cross-hardware-table.md`](cross-hardware-table.md) | 三方（我方 GB10 / Millstone / GPUwerk）单路 decode、TTFT、并发扩展、功耗、MTP 行为并置对照 |
| [`spark-gb10-mine-vs-gpuwerk.md`](spark-gb10-mine-vs-gpuwerk.md) | 我方 GB10 实测 vs GPUwerk Spark 的逐项对照与口径分析 |
| [`comparison-checklist.md`](comparison-checklist.md) | 跨硬件对比口径检查表：记录卡、12 项硬门槛、18 项必披露、6 类可移植相对量、7 条常见误读 |

## 4. 可视化产出

| 文件 | 内容 |
|---|---|
| `nvfp4-20261207-card.png` / `.html` / `-data.json` | **最新**：用新 GB10（MTP-3）与 Pro 6000 峰值数据重出的四组对比，含峰值/承载并发与长上下文衰减 |
| `nvfp4-fourway-card.png` / `.html` / `-data.json` | NVFP4 四组对比：Spark 实测/公开 × Pro 6000 实测/公开，MTP 与非 MTP 分开展示 |
| `comparison-card.png` / `.html` / `card-data.json` | 我方 GB10 vs GPUwerk Spark 对照长图 |

改图请改 JSON 后重新构建导出，不要手改生成的 HTML。

### 4.1 2026-12-07 复核更正（影响旧图与旧结论）

复核新 GB10 记录时发现三处需要更正，旧图 `nvfp4-fourway-card` 未纳入这些修正：

1. **「非 MTP 换算偏差 0.00%」不是独立校验。** `steps_per_s` 本身定义为
   `aggregate_tps ÷ accept_len_effective`（`benchmark/llm_decode_bench.py:9462`），
   两者相除恒等。真正的独立依据是 `accept_len_effective` 来自 vLLM 的
   draft / accepted 计数器；**没有任何一条记录真正关掉 MTP 复测过**。
2. **Pro 6000 vs onprem.ai 的 -3.0% 属于口径误用**，已从新图移除。onprem.ai 用
   SGLang + **EAGLE**（页面标 MTP），单路是 `1 ÷ ITL_p50` 中位数，
   303.0 取自 max-decode workload（输入约 285 tok / 输出 1,024）。
3. **两卡都走 Marlin weight-only FP4。** Pro 6000 的 `server.log` 同样有
   「GPU does not have native support for FP4」警告（2 处），MoE 后端同为 MARLIN。
   **不能用它解释 Spark 慢**；真实差异是 KV 预算（1.99M vs 4.75M tokens）
   与 `gpu_memory_utilization` 0.6 vs 0.85。

另：我方两条记录的**实际输出长度不同**（均 `max_tokens=8192` + EOS 放行 + 30 s 窗口，
但 Pro 6000 单路写满 8,192，GB10 只写 3,593–3,986 即被窗口截断）。

## 5. 跨来源口径速查

| 维度 | 我方 Pro 6000 | 我方 GB10 | GPUwerk | onprem.ai | Millstone | NVIDIA 论坛 |
|---|---|---|---|---|---|---|
| 权重精度 | NVFP4 | NVFP4-Fast | NVFP4 | NVFP4 | **FP8** | NVFP4 |
| KV dtype | FP8 | 未列 | FP8 | fp8_e5m2 / 默认 | **全精度** | FP8 |
| 推测解码 | MTP draft 2 | MTP draft 2 | 无 / MTP draft 3 | **EAGLE** | 无 / MTP | MTP draft 3 |
| 上下文上限 | 262,144 | 262,144 | 32,768 | 1,048,576（YaRN 外推）/ 262,144 | 未公布 | 65,536 |
| 并发槽位 | 64 | 16 | 64 | 4 / 64 | 未公布 | **4** |
| 前缀缓存 | 开启 | 开启 | 关闭 | 未说明 | 关闭 | 开启 |
| 输出长度 | max 8192，EOS 放行 | max 8192，EOS 放行 | 512 | 1024 | 1024，EOS 关闭 | 1,000 / 8,000 |
| 统计口径 | 稳态 30 s | 稳态 30 s | 全程 wall | plateau 判定 | 跑到收敛 | 全程 wall |
| 轮数 | 5 轮中位数 | 单轮 | 每档 2 轮 | 跑到平台 | 跑到收敛 | 单轮 |
| 单路定义 | `per_user_tps` | `per_user_tps` | `decode_mean` | **1 ÷ ITL_p50** | 报告值 | `Peak output` |

## 6. 使用建议

1. **引用单条数字前**先看 `comparison-checklist.md` §2 的 12 项硬门槛；
   不一致则不能相减，只能各自披露或改比形状（§4 的 6 类相对量）。
2. **跨硬件比绝对值前**确认硬件量级：Pro 6000 是 96GB 独显工作站卡，
   GB10 是 128GB LPDDR5X 统一内存桌面 SoC。
3. **非 MTP 数字**分两类：我方两份有 `steps_per_s` 可交叉验证；
   NVIDIA 论坛无该字段，其换算为推算值。
4. **TTFT 口径**：我方 GB10 的 Decode 表 TTFT 是热前缀（开启前缀缓存），
   冷 Prefill TTFT 才是同类口径。
