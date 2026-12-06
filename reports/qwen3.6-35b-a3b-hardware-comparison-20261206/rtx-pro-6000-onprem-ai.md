# onprem.ai：Qwen3.6 35B-A3B on 1× RTX PRO 6000 Blackwell

整理日期 2026-12-06。来源为 onprem.ai 模型页与其公开在 GitHub 的原始 benchmark YAML，
抓取时点 2026-12-06。**只做整理与摘录，未重跑任何测试**；缺失项写 `-` 或「未公布」。

| 资料 | 链接 |
|---|---|
| 模型页（本文主来源） | https://www.onprem.ai/en/ai-llm-models/qwen36-35b-a3b/ |
| 1M profile YAML（2026-11-14 13:22 UTC） | https://raw.githubusercontent.com/onprem-ai/deployment-catalog/f0bd346ea066f5feb2eb158cd386e4b787c022e4/nvidia-rtx-pro-6000-blackwell/qwen36-35b-a3b-sglang-1m/benchmarks/2026-11-14-1322Z-llmperfbench.yaml |
| 256K profile YAML（2026-11-14 12:58 UTC） | https://raw.githubusercontent.com/onprem-ai/deployment-catalog/f0bd346ea066f5feb2eb158cd386e4b787c022e4/nvidia-rtx-pro-6000-blackwell/qwen36-35b-a3b-sglang/benchmarks/2026-11-14-1258Z-llmperfbench.yaml |
| 1M compose.yaml | https://github.com/onprem-ai/deployment-catalog/blob/main/nvidia-rtx-pro-6000-blackwell/qwen36-35b-a3b-sglang-1m/compose.yaml |
| 256K compose.yaml | https://github.com/onprem-ai/deployment-catalog/blob/main/nvidia-rtx-pro-6000-blackwell/qwen36-35b-a3b-sglang/compose.yaml |
| 部署目录（catalog） | https://github.com/onprem-ai/deployment-catalog |
| 模型卡 | https://huggingface.co/Qwen/Qwen3.6-35B-A3B |

## 0. 这份报告与本目录其他来源最大的不同

**它把三种负载分开测，每种的输入/输出长度完全不同。** 这是本目录里第一份把
「短输入长输出」「长输入短输出」「随机混合」区分开的报告，也是口径最透明的一份
（YAML 公开了每档的 `prompt_tokens_mean` / `completion_tokens_mean` 及其标准差）。

| workload | 输入长度 | 输出长度 | 用途 |
|---|---|---|---|
| `max-prefill/1.0.0` | 约 8,000 tokens（stddev ~50–80） | **64** tokens（stddev 0） | 测 prefill 上限：长输入、极短输出 |
| `max-decode/1.1.0` | 约 270–290 tokens（stddev ~8–13） | **1,024** tokens（stddev 0） | 测 decode 上限：短输入、长输出 |
| `mixed-load/1.1.0` | 均值 1,300–2,400，**stddev 1,500–2,400** | 均值 212–400，**stddev 190–280** | 模拟真实混合流量：长度随机 |

**因此「单路 330 tok/s」这个数字必须问是哪个 workload**——三种 workload 的 C1 单路值分别是
330.0（max-prefill）、307.7（max-decode）、325.7（mixed-load）tok/s，差异约 7%。

## 1. 两个部署 profile

同一硬件、同一引擎镜像，两个 profile 的差别只在上下文上限与并发槽位：

| 项目 | `qwen36-35b-a3b-sglang-1m` | `qwen36-35b-a3b-sglang` |
|---|---|---|
| 页面标注 | 1M context | 256K context |
| 最大上下文 | **1,048,576** tokens/请求 | **262,144** tokens/请求 |
| `--context-length` | 1048576 | 262144 |
| `--max-running-requests` | **4** | **64** |
| `--mem-fraction-static` | 0.45 | 0.55 |
| `--kv-cache-dtype` | **fp8_e5m2**（显式指定） | 未指定（走默认） |
| RoPE 外推 | `yarn factor=4.0`，`original_max_position_embeddings=262144` | 无 |
| `SGLANG_ALLOW_OVERWRITE_LONGER_CONTEXT_LEN` | `1` | 未设 |
| 单路 decode 上限 | 330 tok/s | **348 tok/s** |
| 合计 decode 上限 | 905 tok/s @4 并发 | **3,847 tok/s @48 并发** |
| 单路 prefill 上限 | 16k tok/s | 16k tok/s |
| 合计 prefill 上限 | 29k tok/s @16 并发 | **37k tok/s @32 并发** |
| 实测并发档 | 1–32（9 档） | 1–64（12 档） |
| 硬件预订显存 | 47 GiB | 未在页面给出明细 |
| 容量：agentic 96K / office 32K | 12 / 35 sessions | **N/A（KV cache 尚未测量）** |
| 月度 decode 上限 | 2.3B tokens | **10B tokens** |
| 月度 prefill 上限 | 76B tokens | 95B tokens |
| 测量时间 | 2026-11-14 13:22 UTC | 2026-11-14 12:58 UTC |
| profile 更新时间 | 2026-11-14 | 2026-11-14 |

**1M profile 的 1M 上下文不是模型原生长度**：模型原生 262,144，靠 YaRN RoPE 外推
（factor 4.0）到 1,048,576，并且显式打开了 `SGLANG_ALLOW_OVERWRITE_LONGER_CONTEXT_LEN=1`。
引用「1M 上下文」时必须注明这是外推值。

## 2. 共同配置（两个 profile 一致）

| 项目 | 值 |
|---|---|
| 硬件 | 1 × NVIDIA RTX PRO 6000 Blackwell |
| 精度 | NVFP4（`--quantization compressed-tensors`） |
| 引擎 | **SGLang**（`onpremai/sglang-blackwell:v0.5.17`，digest `ec5a0856…`） |
| 推测解码 | **EAGLE**：`--speculative-num-steps 3 --speculative-eagle-topk 1 --speculative-num-draft-tokens 4` |
| `--page-size` | 64 |
| `--mamba-scheduler-strategy` | `extra_buffer` |
| `SGLANG_ENABLE_SPEC_V2` | `1` |
| `SGLANG_MAMBA_SSM_DTYPE` | `bfloat16` |
| `--reasoning-parser` / `--tool-call-parser` | `qwen3` / `qwen3_coder` |
| 压测器 | `platform/control-plane/load-generator:v5.4.0-rc.1`（digest `b7c5fb1b…`） |
| 失败请求 | 全档 **0** |

> 注意：这里用的是 **EAGLE** 推测解码，不是 MTP。页面标签写「MTP」，但 compose 里
> `--speculative-algorithm EAGLE`。两者都是推测解码但机制不同，跨来源对比时不能当作同一项。

## 3. 1M profile 实测数据

### 3.1 合计 decode（tok/s，YAML `decode_tokens_per_second`）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 259 | 128 | 297 |
| 2 | 439 | 187 | 526 |
| 4 | **806** | 223 | **905** |
| 8 | 801 | 225 | 889 |
| 12 | 774 | 227 | 899 |
| 16 | 794 | 227 | 889 |
| 20 | 743 | 226 | 899 |
| 24 | 804 | 227 | 876 |
| 32 | 758 | 231 | 890 |

- `stop_reason: plateau`，`plateau_concurrency` = **4**（max-prefill / max-decode）、**20**（mixed-load）。
  即 4 并发后合计吞吐基本不再增长——这是 `max-running-requests 4` 的直接后果。
- 图表的 Band 是「一个标准差」，YAML 里对应 `decode_tokens_per_second_cv`（变异系数）：
  C1 时 0.18（max-prefill）到 0.037（max-decode），高并发降到 0.002–0.02。

### 3.2 单用户 decode（tok/s，页面口径 = 1 ÷ ITL_p50）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 326 | **330** | 308 |
| 2 | 269 | 158 | 268 |
| 4 | 205 | 75 | 231 |
| 8 | 216 | 73 | 231 |
| 12 | 204 | 73 | 228 |
| 16 | 202 | 73 | 228 |
| 20 | 197 | 73 | 229 |
| 24 | 216 | 73 | 225 |
| 32 | 210 | 75 | 227 |

**这一列必须小心**：它是 `1 / inter_token_latency_seconds_p50`，即「单个用户看到的速度」，
**不等于**「合计 ÷ 并发」。同一档两者差别很大：

| 并发 | max-decode 合计 | 合计÷并发 | 1/ITL_p50 |
|---:|---:|---:|---:|
| 1 | 297.2 | 297.2 | 307.7 |
| 4 | 904.8 | 226.2 | 230.9 |
| 8 | 889.2 | 111.2 | **231.5** |
| 32 | 889.8 | 27.8 | **227** |

8 并发时「合计÷并发」只有 111.2，而 1/ITL_p50 是 231.5，差 2.1 倍。
原因是 ITL_p50 是**中位数**，而合计÷并发是**均值**——高并发下部分请求被拖慢，
均值被拉低而中位数不受影响。**引用单路速度时必须写明用的是哪个。**

### 3.3 合计 prefill（tok/s）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 2,066 | **16,239** | 84 |
| 2 | 3,128 | 24,216 | 143 |
| 4 | 2,972 | **29,446** | 246 |
| 8 | 4,282 | 28,821 | 244 |
| 12 | 4,107 | 29,300 | 249 |
| 16 | 4,191 | 29,463 | 244 |
| 20 | 5,662 | 28,875 | 250 |
| 24 | 3,687 | 28,508 | 243 |
| 32 | 5,121 | 29,001 | 245 |

max-prefill 在 4 并发即达 29k 平台；max-decode 档因输入只有约 285 tokens，prefill 自然极低。

### 3.4 TTFT（秒，p50）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 0.044 | 0.262 | 0.038 |
| 2 | 0.076 | 0.267 | 0.049 |
| 4 | 0.074 | 0.295 | 0.048 |
| 8 | 1.7 | 1.3 | 4.6 |
| 12 | 3.6 | 2.5 | 9.2 |
| 16 | 5.9 | 3.6 | 14 |
| 20 | 5.9 | 4.7 | 18 |
| 24 | 8.1 | 5.8 | 23 |
| 32 | 12 | 8 | 32 |

**4 → 8 并发出现断崖**：三个 workload 的 TTFT 都在 4 并发后跳升 10–100 倍
（max-decode 0.048 → 4.6 s）。这与 `--max-running-requests 4` 完全对应——
超过 4 个请求就必须排队。YAML 的 `requests` 列显示 8 并发时仍只有 20–24 个请求，
但每个请求的 TTFT 已被排队时间主导。

YAML 另给了 p90 / p95，与 p50 的差距在低并发时很小（如 C1 max-decode：
p50 38 ms / p90 40 ms / p95 41 ms），高并发时拉大（32 并发：32.15 / 32.86 / 32.95 s）。

### 3.5 显存占用（1M profile，页面给出明细）

| 项目 | 占用 | 占比 |
|---|---:|---:|
| 模型权重 | 22 GiB | 46% |
| KV cache | 17 GiB | 36% |
| Drafters（EAGLE） | 3.8 GiB | 8% |
| CUDA graphs | 3.0 GiB | 6% |
| 运行时开销 | 1.5 GiB | 3% |
| 余量 | **72 MiB** | 0% |
| **硬件预订** | **47 GiB** | — |
| 引擎预订 | 43 GiB | — |
| 实测峰值 | 47 GiB | — |
| 高于引擎预订 | 3.9 GiB | — |
| KV cache tokens | 1,155,712 | — |

余量只有 72 MiB，说明这个 profile 是**贴着 47 GiB 预算调出来的**；
`mem-fraction-static 0.45` 换来 17 GiB KV / 1.16M tokens。

## 4. 256K profile 实测数据

### 4.1 合计 decode（tok/s）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 279 | 129 | 300 |
| 2 | 461 | 201 | 522 |
| 4 | 853 | 250 | 904 |
| 8 | 1,190 | 276 | 1,441 |
| 12 | 1,482 | 298 | 1,880 |
| 16 | 1,669 | 297 | 2,270 |
| 20 | 2,008 | 320 | 2,555 |
| 24 | 2,056 | 309 | 2,817 |
| 32 | 2,357 | 325 | 3,346 |
| 40 | 2,432 | – | 3,761 |
| 48 | **2,519** | – | **3,847** |
| 64 | 2,471 | – | 3,846 |

- `plateau_concurrency` = 20（max-prefill）、**40**（max-decode / mixed-load）。
- 48 并发达到 3,847 tok/s 后 64 并发回落到 3,846，说明 48 就是拐点。
- max-prefill 只测到 32 并发（40/48/64 为 `–`），因此该档吞吐平台是 325 tok/s。

### 4.2 单用户 decode（tok/s，= 1 ÷ ITL_p50）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 330 | **348** | 303 |
| 2 | 252 | 304 | 265 |
| 4 | 223 | 100 | 230 |
| 8 | 160 | 50 | 185 |
| 12 | 122 | 30 | 161 |
| 16 | 113 | 22 | 145 |
| 20 | 104 | 17 | 128 |
| 24 | 81 | 15 | 118 |
| 32 | 73 | 11 | 106 |
| 40 | 61 | – | 95 |
| 48 | 58 | – | 90 |
| 64 | 61 | – | 91 |

这一档的单用户速度随并发**持续下降**（max-decode 从 303 降到 90 tok/s），
与 1M profile 因槽位只有 4 而「卡在平台」的行为完全不同——因为这里 `--max-running-requests 64`。

### 4.3 合计 prefill（tok/s）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 2,190 | 16,007 | 80 |
| 2 | 3,342 | 24,890 | 136 |
| 4 | 2,634 | 30,940 | 237 |
| 8 | 6,595 | 32,686 | 376 |
| 12 | 7,186 | 34,859 | 506 |
| 16 | 10,372 | 34,480 | 585 |
| 20 | 8,978 | 35,907 | 650 |
| 24 | 10,964 | 35,970 | 736 |
| 32 | 12,097 | **36,821** | 890 |
| 40 | 14,208 | – | 990 |
| 48 | **14,217** | – | 1,181 |
| 64 | 13,974 | – | 963 |

### 4.4 TTFT（秒，p50）

| 并发 | mixed-load | max-prefill | max-decode |
|---:|---:|---:|---:|
| 1 | 0.039 | 0.258 | 0.032 |
| 2 | 0.064 | 0.409 | 0.042 |
| 4 | 0.062 | 0.418 | 0.053 |
| 8 | 0.081 | 0.576 | 0.065 |
| 12 | 0.083 | 0.583 | 0.060 |
| 16 | 0.102 | 0.618 | 0.062 |
| 20 | 0.099 | 0.624 | 0.067 |
| 24 | 0.116 | 0.986 | 0.074 |
| 32 | 0.131 | 0.930 | 0.076 |
| 40 | 0.131 | – | 0.091 |
| 48 | 0.813 | – | 0.538 |
| 64 | 2.9 | – | 3.3 |

**与 1M profile 的鲜明对比**：256K profile 的 TTFT 到 40 并发仍只有 0.091–0.131 s，
到 64 并发才跳到 2.9–3.3 s；而 1M profile 在 8 并发就跳了。
差别就是 `--max-running-requests` 4 vs 64。

### 4.5 容量（256K profile）

| 项目 | 值 | 备注 |
|---|---|---|
| 月度 decode 上限 | 10B tokens | 3.8k tok/s @48 并发（max-decode） |
| 月度 prefill 上限 | 95B tokens | 37k tok/s @32 并发（max-prefill） |
| agentic sessions（96K） | **N/A** | KV cache 尚未测量 |
| office sessions（32K） | **N/A** | KV cache 尚未测量 |

> 1M profile 给了 12 / 35 sessions，256K profile 明确标 N/A「The KV cache is not measured yet」。
> **不要把 1M 的容量数字套到 256K profile 上**，也不要估算。

## 5. 模型信息（页面 About the model）

- Qwen3.6 世代首个开放权重模型，2026-04-16 上线 Hugging Face 与 ModelScope；
  阿里云公告 2026-04-17。
- 稀疏 MoE：35B 总参 / 3B 激活，带视觉编码器（支持图像输入）。
- 许可证 Apache 2.0。
- 阿里自测：agentic coding 大幅超越前代 Qwen3.5-35B-A3B，
  **SWE-bench Verified 73.4**，对比 Gemma 4 31B 的 52.0。
- 页面标题标注「1M context · MTP」，模态为 Vision + Tools，输入输出为 text, image / text。

## 6. 变更记录（页面 Changes）

| 日期 | 类型 | 说明 | commit |
|---|---|---|---|
| 2026-12-01 | Docs | 所有 catalog 模型的故事描述，来源于各 profile 的 README | `b5feb6c` |
| 2026-11-14 | Performance | 新增六个 RTX PRO 6000 profile 的 benchmark：gemma 4、qwen3.6、deepseek v4 flash abliterated | `25e9a13` |
| 2026-11-08 | Feature | 每个 deploy profile 独立的 logo 文件 | `fd59a5c` |
| 2026-11-08 | Maintenance | GPU profile 目录移到仓库根 | `4ae65a8` |

256K profile 另有 2026-12-01 的 `ba0ceb8`「Engine image and expert-pruning sources live in their cards」。

## 7. 与本目录其他记录的可比性

| 维度 | onprem.ai（本文） | Millstone AI | 我的 GB10 实测 | GPUwerk Spark |
|---|---|---|---|---|
| 硬件 | RTX PRO 6000 Blackwell | RTX PRO 6000 Blackwell | GB10 128GB 统一内存 | GB10 128GB 统一内存 |
| 权重精度 | NVFP4（compressed-tensors） | FP8 | NVFP4-Fast | NVFP4 |
| KV dtype | fp8_e5m2（1M）/ 默认（256K） | 全精度 | 报告未列 | FP8 |
| 引擎 | **SGLang v0.5.17** | vLLM（版本未公布） | vLLM 0.24.0（NIM） | vLLM 0.34.1rc1 nightly |
| 推测解码 | **EAGLE**（steps 3 / topk 1 / draft 4） | 无 / MTP | MTP 2 token | 无 / MTP 3 token |
| 上下文上限 | 1,048,576（YaRN 外推）/ 262,144 | 未公布 | 262,144 | 32,768 |
| 并发槽位 | `--max-running-requests` 4 / 64 | 未公布 | `max_num_seqs` 16 | `--max-num-seqs` 64 |
| 输入/输出 | **三种 workload 各不同**（见 §0） | 固定 1,024 输出 | `max_tokens` 8192 + EOS 放行 | 512 输出 |
| 前缀缓存 | 未说明 | 关闭 | 开启 | 关闭 |
| 终止条件 | `stop_reason: plateau`（跑到平台） | 跑到吞吐收敛 | 单轮固定窗口 | 每档 2 轮 |
| 单路速度定义 | **1 ÷ ITL_p50** | 报告直接给出 | `per_user_tps` | `decode_mean` |
| 失败请求 | 全档 0 | 100% 成功率 | 0 | 0 |

**几条必须注意的口径差异**：

1. **同一硬件、同一模型，onprem.ai 与 Millstone 数字相差极大**：
   onprem.ai 256K profile 单路 303–348 tok/s，Millstone 非 MTP 1K 单路 196.4 tok/s。
   两者硬件相同、精度不同（NVFP4 vs FP8）、引擎不同（SGLang vs vLLM）、
   推测解码不同（EAGLE vs 无）、单路定义不同（1/ITL_p50 vs 报告值）。
   **这正是 `comparison-checklist.md` §2 要防的情况：不能相减。**
2. **onprem.ai 的「单用户 decode」是中位数口径**（1/ITL_p50），与「合计÷并发」的均值口径
   在高并发下可差 2 倍以上，见 §3.2。本目录其他来源都没披露这一点。
3. **1M 是 YaRN 外推值**，模型原生 262,144；引用时必须写明。
4. **推测解码机制不同**：onprem.ai 用 EAGLE，Millstone 与 GPUwerk 用 MTP。
   页面标签写「MTP」但 compose 实为 EAGLE，以 compose 为准。
5. **并发上限差异是配置差异不是硬件差异**：1M profile 只有 4 槽，8 并发就出现 TTFT 断崖；
   256K profile 有 64 槽，64 并发才跳。**拿 1M 的「8 并发 TTFT 4.6 s」去比别家的 8 并发是错的。**
6. **256K profile 的容量是 N/A**，不要引用 1M 的 12/35 sessions。

## 8. 这份报告值得借用的做法

1. **按 workload 分档测试**：max-prefill / max-decode / mixed-load 各自固定输入输出长度，
   比单一固定长度更能暴露瓶颈。
2. **公开原始 YAML**：每档给出 prompt/completion tokens 的均值与标准差、p50/p90/p95、
   变异系数、窗口秒数、请求数、失败数，可复算可核对。
3. **显式给出 `stop_reason` 与 `plateau_concurrency`**：说明为何停在某个并发档。
4. **显存明细到类别**：权重 / KV / drafters / CUDA graphs / 运行时 / 余量。
5. **同硬件多 profile 并置**：把「上下文上限 + 槽位数」的影响量化出来（4 槽 vs 64 槽）。
