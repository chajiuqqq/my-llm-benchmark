# C1 单路：Spark 我方实测 vs GPUwerk 公开 —— 口径对齐与差异归因

整理日期 2026-12-07。**本文只做口径对齐与归因，未重跑任何测试。**

对比对象：

| 侧 | 来源 |
|---|---|
| 我方 | `logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206`（5 轮中位数） |
| GPUwerk | https://gpuwerk.com/assets/benchmarks/gb10-2026-12-03/vllm-qwen36-mtp3.txt （原始日志，2 轮） |

## 0. 结论先行

我方 C1 单路 0K 档 **105.5 tok/s**（合计口径）/ **106.9 tok/s**（每用户口径），
GPUwerk 公开 **117.4 / 120.0 tok/s**，我方低 **10.1%–10.9%**。

**这个差距不能读成硬件或配置差距。** 两侧最实质的差异是 **prompt 内容**：

- 我方 0K 档用的是**单一长篇散文任务**（写数学史百科全书，77 tokens 指令）；
- GPUwerk 用的是 **12 条 prompt 的 4 类混合**（code / prose / json / reason），120.0 是它们的**算术平均**。

GPUwerk 自己的分类型数据显示 prose 类均值 **111.3 tok/s**，比我方高 **3.9%**；
而 code / json / reason 三类在 120.7–131.4。也就是说 GPUwerk 的 120.0 被三类高接受率任务拉高，
**与它自己的 prose 类相比差距只剩 3.9%**。

## 1. 逐项口径对照

| 维度 | 我方实测 | GPUwerk 公开 | 是否一致 |
|---|---|---|---|
| 硬件 | GB10，spark-189a，121.69 GiB 统一内存 | DGX Spark（GB10） | 同芯片 |
| 驱动 | 580.196.07 | 未在日志中标注 | **未确认** |
| checkpoint | `nv-community/Qwen3.6-35B-A3B-NVFP4` | `nvidia/Qwen3.6-35B-A3B-NVFP4@1355db6a0524` | **不同仓库** |
| 引擎 | vLLM 0.34.0（官方 `vllm-openai:latest`） | vLLM 0.34.1rc1 nightly（digest `3f80650e4049`） | 差一个 patch 版 |
| MTP | `{'method':'mtp','num_speculative_tokens':3}` | `{"method":"mtp","num_speculative_tokens":3,"moe_backend":"triton"}` | **draft 数一致；GPUwerk 额外指定 draft 侧 MoE 后端为 triton** |
| KV dtype | `auto` | `fp8`（显式） | **不同** |
| 上下文上限 | 262,144 | **32,768** | **不同** |
| 槽位 | 64 | 64 | 一致 |
| 前缀缓存 | 关闭 | 关闭（`--no-enable-prefix-caching`） | 一致 |
| `gpu_memory_utilization` | 0.6 | 0.6 | 一致 |
| MoE 后端 | MARLIN（target，自动选择） | MARLIN（target）/ triton（draft） | 基本一致 |
| 注意力后端 | FLASH_ATTN + FlashInfer 采样 | 未标注 | **未确认** |
| **prompt 内容** | **单一散文任务（数学史百科）** | **12 条 × 4 类混合** | **关键差异** |
| 输入长度 | 77 tokens（固定） | 50–93 tokens（均值 63.8） | 量级相近 |
| 输出长度 | 至 8192 上限，EOS 放行，实测 3,593–3,986 | **512（全部撞 `finish=length`）** | **不同** |
| 温度 | 1.0（默认） | **0** | **不同** |
| 压测方式 | 30 s 稳态窗口 + 15 s 预热 | 每 prompt 一条请求，12 条顺序跑完 | **不同** |
| 轮次 | 5 轮中位数 | 2 轮 | 不同 |
| 单路定义 | `output_tps_per_user_avg` | `(completion_tokens − 1) ÷ (末 token − 首 token)` | 两者都不含 prefill，语义相近 |
| 合计定义 | 稳态窗口内 completion tokens ÷ 窗口秒数 | 全部 completion tokens ÷ 整批 wall time | **不同** |

## 2. 差异分解

按影响从大到小排列。每条都标注可验证程度。

### 2.1 prompt 类型（主因，可量化）

GPUwerk 原始日志的 C1 分类型均值（2 轮 × 12 条，共 24 个样本）：

| 类型 | 样本数 | 均值 tok/s | 范围 |
|---|---:|---:|---|
| reason | 4 | **131.35** | 121.77–141.84 |
| json | 4 | 124.71 | 118.94–135.14 |
| code | 8 | 120.69 | 109.56–129.66 |
| prose | 8 | **111.26** | 103.00–116.90 |
| 全部 | 24 | 119.99 | 103.00–141.84 |

**同一次运行内，prose 与 reason 差 15.3%。** 我方的任务（写百科全书）属于 prose，
GPUwerk 的 prose 均值 111.26 对我方 106.94，差距收窄到 **3.9%**。

这与 anubhavgupta 的独立观察一致：同一 SGLang 配置下 code 162.7 tok/s、散文 77.1 tok/s，
差 2.1 倍。**推测解码的接受率高度依赖输出内容的可预测性**，跨报告比 TPS 必须看任务类型。

### 2.2 输出长度与 EOS（次因，可量化）

| 侧 | 输出长度 | 结束方式 |
|---|---|---|
| 我方 | 3,593–3,986（5 轮） | **自然 EOS** |
| GPUwerk | 512 | 全部 `finish=length`（撞上限） |

我方单条请求跑到 3.6–4.0K token 才自然结束，接受长度随序列演化；
GPUwerk 固定 512 token 截断。两者测的是不同长度区间上的接受率。

### 2.3 温度（次因，方向明确）

GPUwerk 用 `temperature 0`，我方用默认 `temperature 1.0`。
温度 0 是贪心解码，草稿 token 更容易被目标模型接受；温度 1.0 采样引入随机性，
接受率通常更低。我方五轮接受长度 **2.380–2.632**（接受率 0.460–0.544），
GPUwerk 的 SpecDecoding 日志在高并发段显示接受长度 **2.84–3.18**。

**注意：GPUwerk 日志里的 2.84–3.18 是 C64 高并发段的数值，不是 C1 的。**
该日志未单独落盘 C1 的接受长度，因此这一条**无法精确对齐**，只能作方向性判断。

### 2.4 KV dtype 与上下文上限（可能影响，未隔离）

| 项 | 我方 | GPUwerk |
|---|---|---|
| `kv_cache_dtype` | `auto` | `fp8`（显式） |
| `max_model_len` | 262,144 | 32,768 |
| KV cache 实际 | 1,985,248 tokens / 46.34 GiB | 未在日志中落盘具体值 |

两者 `gpu_memory_utilization` 同为 0.6，但上下文上限差 8 倍。
C1 单路场景 KV 占用极小，**对 decode 速度的直接影响应当有限**，
但 KV dtype 差异会改变注意力核的访存路径。这一条**未做隔离实验**，不能定量归因。

### 2.5 压测统计方式（影响均值口径）

GPUwerk 的 117.4（合计）是「12 条请求全部完成的总 token ÷ 总 wall time」，
**包含每条请求的 prefill 与 TTFT**（TTFT 中位 75 ms）。
我方的 105.5 是 30 s 稳态窗口内的纯 decode 速率，**不含 prefill**。

按 GPUwerk 自己的公式换算：12 条 × 512 token = 6,144 token，wall 52.36 s → 117.3 tok/s；
而 `decode_mean` 119.9 是逐条 `(512−1) ÷ (末−首)` 的平均，不含 TTFT。
**117.4 与 119.9 的 2.2% 差值就是 prefill 占比。** 我方两个口径（105.5 / 106.9）
差 1.4%，量级相当。

### 2.6 checkpoint 仓库不同（未隔离）

我方用 ModelScope `nv-community`，GPUwerk 用 HuggingFace `nvidia@1355db6a0524`。
两者都是 NVFP4，但量化配方是否逐层一致**未做权重比对**。
Google Doc 中 shahizat #376703 的实测显示，同为 NVFP4 的 unsloth-Fast 与 nvidia
在 100 并发下差 7.8%（435.84 vs 404.24），说明**同为 NVFP4 不同仓库可以有可观差异**。

### 2.7 引擎版本（影响很小）

vLLM 0.34.0 对 0.34.1rc1 nightly，仅差一个 patch 版本。
参考 note.com Pju 的记录，vLLM 0.20.1 → 0.34.0 之间的内核变化（如 `fuse_norm_quant`）
可以造成显著差异，但 0.34.0 与 0.34.1rc1 之间**不应有量级差异**。

### 2.8 散热与功耗（我方劣势，已核实）

| 项 | 我方 | GPUwerk |
|---|---|---|
| 测试中功耗 | **67.05 W**（单点采样） | 41.2 W（282 个样本中位） |
| 频率 | 未采集 | 2502 MHz（中位） |
| 温度 | 72 °C（单点） | 60 °C（中位） |
| 桌面环境 | **GNOME 桌面运行中**（Xorg / gnome-shell / Firefox） | 「测试时整机下线」 |

我方记录自述：测试期间主机运行 GNOME 桌面，占用少量显存。
GPUwerk 明确说明测试时整机下线。liviuyuki 实测 GB10 **热机后吞吐下降约 6%**，
并强调这比多数人追的优化效果都大。我方温度 72 °C 高于 GPUwerk 的 60 °C，
**热降频是合理但未隔离的解释**。

> 注意：我方 `gpu-memory.log` 只有 4 个时点的单点采样，不是连续采样，
> 因此 67.05 W / 72 °C **不能代表整轮中位数**，与 GPUwerk 的 282 样本中位数不可直接比。

## 3. 差距归因汇总

| 因素 | 影响方向 | 估计量级 | 可验证性 |
|---|---|---|---|
| prompt 类型（散文 vs 4 类混合） | 我方低 | **3.9%**（对 GPUwerk prose 类） | ✅ GPUwerk 原始日志可复算 |
| 温度 1.0 vs 0 | 我方低 | 方向明确，量级未隔离 | ⚠️ 缺 C1 接受长度 |
| 输出长度 3.6–4.0K vs 512 | 未定 | 未隔离 | ⚠️ 需同长度复测 |
| 散热 / 桌面负载 | 我方低 | 参照 liviuyuki 约 6% | ⚠️ 我方缺连续采样 |
| checkpoint 仓库不同 | 未定 | 参照 #376703 可达 7.8% | ❌ 未做权重比对 |
| KV dtype `auto` vs `fp8` | 未定 | 未隔离 | ❌ 需 A/B |
| 引擎 0.34.0 vs 0.34.1rc1 | 很小 | 应 < 1% | — |

**已量化的 prompt 类型只解释 3.9%。** 剩余约 6% 与未隔离但方向一致的热降频
（参照 liviuyuki 约 6%）量级吻合，但**两者不能简单相加当作严格解释**——
温度、输出长度、checkpoint 三个变量同样指向我方偏低，且都未隔离。

## 4. 若要真正对齐，需补跑

按性价比排序：

1. **用 GPUwerk 的 12 条 prompt 复跑我方配置**（`bench.py` 已公开，stdlib only）。
   这一步同时消掉 prompt 类型、温度（改 0）、输出长度（改 512）三个变量，
   是最高信息量的一次实验。
2. **把我方 `temperature` 改为 0** 复跑，单独隔离温度对接受长度的影响。
3. **`gpu-memory.log` 改为连续采样**（如 `nvidia-smi -l 2`），
   并在测试前停掉 GNOME 桌面，与 GPUwerk 的「整机下线」对齐。
4. **落盘 C1 的 SpecDecoding 接受长度**，让两侧接受率可直接比较。
5. 统一 `kv_cache_dtype` 为 `fp8`，做 A/B。
6. 比对 `nv-community` 与 `nvidia@1355db6a0524` 的量化配方（逐层 dtype 与 scale 形状）。

## 5. 引用建议

**可以说的**：

- 「同为 MTP-3 + vLLM 0.34.x + 关前缀缓存 + 64 槽 + `gpu_memory_utilization` 0.6，
  我方 C1 单路比 GPUwerk 低 10.1%，但 GPUwerk 的 120.0 是 4 类 prompt 混合的算术平均，
  其散文类均值 111.3，与我方差距收窄到 3.9%。」
- 「我方与 GPUwerk 的接受长度分别在 2.38–2.63 与 2.84–3.18（后者为高并发段），
  温度 0 与 1.0 的差异是可能原因之一，但未隔离。」

**不能说的**：

- 「我方硬件/配置比 GPUwerk 差 10%」——差距主要来自 prompt 类型与温度，不是配置。
- 「我方 MTP 效率更低」——两侧接受长度不在同一并发段，不能直接比。
- 「GPUwerk 更快」——其测试时机型下线、关闭桌面；我方测试时 GNOME 桌面在跑。
