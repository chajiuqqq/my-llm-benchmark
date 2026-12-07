# note.com（Pju）：Qwen3.6-35B-A3B FP8 vs NVFP4 on DGX Spark 兼容机

整理日期 2026-12-06。来源为 note.com 个人博客，抓取时点 2026-12-06。
**只做整理与摘录，未重跑任何测试**；原文未给出的项写 `-`。

| 资料 | 链接 |
|---|---|
| 文章（英文 AI 翻译版） | https://note.com/pju/n/ndb7e47ac938a?hl=en |
| 作者 | Pju（note.com 个人博主） |
| 发布 / 修改时间 | 2026-05-04 22:35 JST / 2026-05-05 01:16 JST |
| 引用来源 1 | vLLM GitHub Issue #25179（fused kernel 跟踪） |
| 引用来源 2 | Hugging Face Blog：TFLOPS Gap: Why FP4 MoE Kernel Engineering Matters on Blackwell（2026-01） |
| 引用来源 3 | vLLM 文档：Fusion torch.compile passes |

原文为日文，此处为 AI 翻译版的内容。标签：`ローカルLLM` / `vibeCoding` / `DGXSpark` / `vLLM` / `NVFP4`。

## 0. 测试口径

| 项目 | 值 |
|---|---|
| 硬件 | DGX Spark 兼容机（NVIDIA Blackwell GB10） |
| 引擎 | **vLLM v0.20.1**（vanilla 官方 Docker 镜像） |
| 对比模型 | FP8：`Qwen3.6-35B-A3B-FP8`；NVFP4：`RedHatAI/…-NVFP4` |
| 共同参数 | `--max-num-seqs 16`、`--gpu-memory-utilization 0.85` 等 |
| 测试项 | `tg32`（生成 32 tokens），`depth=0`（无上下文填充） |
| 推测解码 | **未提及**（从 `fuse_norm_quant` 与后端分析看应为无 MTP） |
| 统计量 | 吞吐 t/s，括号内 `req:` 为每请求速度 |

> `tg32` 与 `depth=0` 是 llama.cpp / llama-benchy 风格的口径：
> `tg32` = token generation 32 tokens，`depth` = 上下文填充深度。
> 与本仓库的 `llm_decode_bench.py`（稳态窗口 30 s、`max_tokens=8192`）**不是同一套**。

## 1. 实测结果（FP8 vs NVFP4，depth=0）

| 指标 | FP8 | NVFP4 | NVFP4 相对 FP8 |
|---|---:|---:|---:|
| 模型显存（VRAM） | 34.23 GiB | **21.88 GiB** | **-36.1%** |
| tg32 (c1) 单请求延迟 | **51 t/s** | 41 t/s | **-19.6%** |
| tg32 (c2) | 92 t/s（req: 46） | 81 t/s（req: 41） | -12.0% |
| tg32 (c4) | 135 t/s（req: 35） | 133 t/s（req: 35） | -1.5% |
| tg32 (c8) 峰值吞吐 | 187 t/s（req: 26） | **225 t/s** | **+20.3%** |

- Prefill 速度：两者都极高，在 **2,400–7,000 t/s** 区间。
- 原文把 c8 标为 **Peak throughput**，即作者认为 c8 已达峰值。

**核心结论（原文表述）**：

- NVFP4 显存比 FP8 少约 36%（34.2 → 21.8 GB）。
- 高并发（c8）时 NVFP4 峰值吞吐反超 FP8（225 vs 187）。
- **但单请求（c1）出现反转**：NVFP4（41 t/s）比 FP8（51 t/s）慢约 20%。
- 作者结论：当前软件栈下需要「明确区分使用场景」。

## 2. 为什么 NVFP4 单请求更慢（原文归因）

Blackwell 架构硬件层面原生支持 NVFP4，理论上带宽消耗减半，c1 也应更快。
但分析 vLLM 启动日志后，作者把原因归为 **vLLM FP4 kernel 成熟度（软件瓶颈）**。

### 2.1 缺少 kernel fusion

| 项 | FP8 | NVFP4 |
|---|---|---|
| `fuse_norm_quant` | **True** | **False** |
| 效果 | 归一化与 FP8 量化在单个 GPU kernel 内完成 | 归一化与量化作为独立进程执行 |

vLLM 当前用 `compressed-tensors` 后端加载 NVFP4，归一化与量化被拆成两个进程，
产生额外的显存读写往返，在**内存受限**的单 token 解码（GEMV）中造成关键延迟。

### 2.2 后端 kernel 特性（TRITON vs CUTLASS）

| 项 | FP8 | NVFP4 |
|---|---|---|
| 后端 | `TRITON` | `FLASHINFER_CUTLASS` |
| 特点 | 专门针对 c1（batch size 1）做了极致调优 | 对大批量（GEMM，如 c8）极强 |
| 单请求影响 | 优 | **FP4 权重反量化开销显著，成为瓶颈而非纯计算时间** |

## 3. kernel 优化路线图（原文整理，2026-05-04 状态）

### 3.1 Triton / Helion 自定义 kernel

vLLM GitHub Issue #25179 等正在讨论并实现把 FP8/FP4 量化与归一化融合进单个 kernel。
方向是**摆脱通用 CUTLASS fallback**，换用针对 Blackwell 优化的 Triton（或 Helion）kernel，
以消除显存访问浪费。

### 3.2 缩小 TFLOPS 差距

Hugging Face 技术博客（2026-01）指出：SGLang 等其他推理引擎通过融合 Shuffle 与 Reduce
的专用 CUTLASS schedule，把 FP4 独立推理速度大幅提升（**相比 vLLM 最高 1.7×**）。
作者预期 vLLM 在 v0.22 及之后版本采用类似做法（如减少 MoE 处理的 launch 次数）后差距会缩小。

### 3.3 作者的当前推荐

- 若未来几个月 vLLM 的 FP4 kernel（尤其 GEMV 与 Fusion）优化到位，
  **NVFP4 将在显存效率与速度两方面都成为最强选项**。
- 但若「现在就要搭最好的本地 Vibe Coding 环境」且用官方 Docker 镜像，
  作者认为 **vanilla vLLM 0.20.1 + FP8 MoE 模型** 是 DGX Spark 的最优解。
- 原文提到 llama.cpp 用 MXFP4 可达 **65 tok/s**，并期待 vLLM 在 sm12.1 / GB10 上
  完整支持 NVFP4 / MXFP4。
- 附注：作者已试过 AEON7 版本，效果不佳，因此改用 vanilla。

## 4. 与我方 GB10 实测的可比性

两者都是 **GB10 + NVFP4**，但 checkpoint、引擎、推测解码、统计口径都不同。

| 维度 | note.com（Pju） | 我方 GB10 实测 |
|---|---|---|
| 硬件 | DGX Spark 兼容机（GB10） | GIGABYTE AI TOP ATOM（GB10） |
| checkpoint | `RedHatAI/…-NVFP4` | `unsloth/Qwen3.6-35B-A3B-NVFP4-Fast@04147e3a` |
| 引擎 | **vLLM 0.20.1** | **vLLM 0.24.0**（NIM 1.7.0） |
| 推测解码 | 未提及（应为无 MTP） | **MTP draft 2** |
| 上下文上限 | 未提及 | 262,144 |
| 并发槽位 | `--max-num-seqs 16` | `max_num_seqs 16`（由默认 1 放开） |
| 显存利用率 | 0.85 | 0.6 |
| 测试口径 | **tg32 / depth=0** | 稳态窗口 30 s，`max_tokens=8192` |
| 输入长度 | depth=0（无填充） | 77 tokens |
| 轮数 | 未提及 | 单轮 |
| 模型显存 | 21.88 GiB | 22.15 GiB（含 MTP 共享 embedding/lm_head） |

### 4.1 数值对照（我方数据 vs note.com NVFP4）

| 指标 | note NVFP4 | 我方 MTP2 实测 | 我方非 MTP 换算 |
|---|---:|---:|---:|
| C1 单路 | 41 t/s | 73.00 tok/s | 32.20 tok/s |
| C2 合计 | 81 t/s | 116.02 | 52.36 |
| C4 合计 | 133 t/s | 181.79 | 80.60 |
| C8 合计 | 225 t/s | 302.36 | 133.91 |

**必须分开看两个方向**：

- **我方 MTP2 实测 vs note**：note 低 25.6%（C8）至 43.8%（C1）。
  这主要是我方开了 MTP draft 2，接受长度 2.17–2.37。
- **我方非 MTP 换算 vs note**：note 高 27.3%（C1）至 68.0%（C8）。
  我方换算值是用 `TPS ÷ accept length` 得到并经 `steps_per_s` 校验（偏差 0.00%），
  **但这是推算值，不是关掉 MTP 的实测**。

> **note.com 没有公布 accept length 或 steps_per_s**，因此无法从 note 侧做同口径换算。
> 唯一能确定的是：note 的 41 t/s 与我方的 32.20 / 73.00 分属不同口径，
> **不能直接相减**。

### 4.2 显存这一项可比性较好

note 的 NVFP4 为 21.88 GiB，我方 NVFP4-Fast 为 22.15 GiB（含 MTP 共享权重）。
两者差 0.27 GiB（1.2%），**这是本组对比里最一致的一项**——
不同 checkpoint、不同引擎，但 NVFP4 权重体积高度接近。

## 5. 这篇文章提供的独特价值

1. **同硬件 FP8 vs NVFP4 的直接对照**（本目录其它来源都没有这一组）：
   c1 上 NVFP4 慢 19.6%，c8 上快 20.3%——**交叉点在 c4 附近**（c4 时 -1.5% 基本持平）。
2. **给出了原因分析**：`fuse_norm_quant` True/False 与 TRITON vs FLASHINFER_CUTLASS
   的差异，是从 vLLM 启动日志读出的具体配置，不是猜测。
3. **时间点关键**：2026-05-04，vLLM 0.20.1。这解释了为什么我方
   （vLLM 0.24.0，2026-11-18）的 NVFP4 表现更好——**kernel 优化确实在这半年里推进了**。
4. **指出了优化方向与外部基准**：SGLang 用专用 CUTLASS schedule 达 vLLM 的 1.7×。

## 6. 引用建议

### 6.1 可以引用

- **FP8 vs NVFP4 在 GB10 上的交叉行为**：c1 NVFP4 慢 19.6%、c8 快 20.3%、c4 持平。
- **NVFP4 显存优势**：21.88 vs 34.23 GiB（-36.1%），与我方 22.15 GiB 互相印证。
- **`fuse_norm_quant` 与后端差异**作为机理解释。
- **时间维度**：说明这是 2026-05 的软件栈状态，不宜用于评价当前版本。

### 6.2 不能直接引用为「NVFP4 慢」

- 该结论**限于 vLLM 0.20.1 + RedHatAI checkpoint + tg32 口径**。
- 我方在 vLLM 0.24.0 上换算出的非 MTP 单路是 32.20 tok/s，但那是 77 tokens 输入、
  262K 上下文、稳态窗口口径，与 tg32 不可比。
- 原文自己指出 kernel 优化在加速中，并预期 v0.22 之后差距缩小。

### 6.3 若要对齐，需补跑

1. 在我方 GB10 上用 `tg32` / `depth=0` 口径复测（`max_tokens=32`，无上下文填充）。
2. 用 `RedHatAI/…-NVFP4` checkpoint 复跑，隔离 checkpoint 差异。
3. 做 **MTP 开/关 A/B**，把 note 的无 MTP 口径与实测对齐。
4. 记录 vLLM 启动日志里的 `fuse_norm_quant` 与 MoE 后端，
   验证我方 0.24.0 是否已启用 fusion（这会直接解释差距）。
