# NVIDIA 论坛：Qwen3.6-35B-A3B-NVFP4 三平台 vLLM benchmark

整理日期 2026-12-06。来源为 NVIDIA Developer Forums 主题 371810，
抓取时点 2026-12-06。**只做整理与摘录，未重跑任何测试**；缺失项写 `-`。

| 资料 | 链接 |
|---|---|
| 主题页（13 楼，7283 浏览） | https://forums.developer.nvidia.com/t/371810 |
| #11 楼（wantez，2026-06-02，DGX Spark 补充） | https://forums.developer.nvidia.com/t/benchmark-report-qwen3-6-35b-a3b-nvfp4-on-nvidia-dgx-spark-jetson-thor-blackwell-6000-pro/371810/11 |
| #1 主帖（shahizat，2026-05-31，本文主来源） | 同上主题 #1 |

主帖作者 shahizat 在三台 NVIDIA 平台上跑同一模型、同一 vLLM 配置：
**Jetson Thor / DGX Spark / Blackwell 6000 Pro**。

## 0. 测试口径（引用前必读）

### 0.1 统一配置（三台机器完全一致）

| 项目 | 值 |
|---|---|
| 模型 | `nvidia/Qwen3.6-35B-A3B-NVFP4` |
| 引擎 | vLLM nightly（`uv pip install -U vllm --torch-backend=auto --extra-index-url https://wheels.vllm.ai/nightly`） |
| 量化 | `--quantization modelopt`（NVFP4） |
| KV cache | `--kv-cache-dtype fp8` |
| 注意力后端 | `--attention-backend flashinfer` |
| MoE 后端 | `--moe-backend marlin` |
| 推测解码 | **MTP draft 3**（`{"method":"mtp","num_speculative_tokens":3,"moe_backend":"triton"}`） |
| TP / PP | 1 / 1 |
| `--max-model-len` | **65,536** |
| `--max-num-seqs` | **4** |
| `--max-num-batched-tokens` | 8192 |
| `--gpu-memory-utilization` | 0.85 |
| 其它开关 | `--enable-chunked-prefill --async-scheduling --enable-prefix-caching` |

### 0.2 三种负载（每台机器各跑一遍）

| 负载 | 输入 | 输出 |
|---|---:|---:|
| Prompt-heavy | 8,000 | 1,000 |
| Decode-heavy | 1,000 | 8,000 |
| Balanced | 1,000 | 1,000 |

### 0.3 压测命令的关键参数

```
vllm bench serve --dataset-name random \
  --request-rate 10000 \
  --num-prompts 16 \
  --ignore-eos
```

**这一条决定了数字的含义**：

- `--num-prompts 16` + `--request-rate 10000`（即不限速）→ **16 个请求同时打满**，
  报告里 `Peak concurrent requests: 16.00`。
- 但 `--max-num-seqs 4` → 引擎同时只能跑 4 个，其余 12 个在队列里等。
  **所以 TTFT 包含了大量排队时间**，这是后面所有 TTFT 数字异常高的原因。
- `--ignore-eos` → 输出长度严格等于设定值。
- 报告的 `Output token throughput` 是**纯生成** tok/s；
  `Total token throughput` 含 prompt tokens。

## 1. 三平台 × 三负载完整数据（主帖 #1）

### 1.1 吞吐与延迟

| 平台 | 负载 | Output tok/s | Peak out | Total tok/s | TTFT 中位 | TPOT 中位 | ITL 中位 | 耗时 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **DGX Spark** | Prompt-heavy | 171.64 | 92.0 | 1,544.75 | 42.2 s | 18.71 ms | 48.03 ms | 93.2 s |
| **DGX Spark** | Decode-heavy | 268.21 | 92.0 | 301.74 | 166.1 s | 13.86 ms | 47.73 ms | 477.2 s |
| **DGX Spark** | Balanced | 249.47 | 92.0 | 498.94 | 25.8 s | 15.13 ms | 47.01 ms | 64.1 s |
| **Blackwell 6000 Pro** | Prompt-heavy | 343.81 | 316.0 | 3,094.29 | 30.6 s | 5.61 ms | 12.72 ms | 46.5 s |
| **Blackwell 6000 Pro** | Decode-heavy | **1,052.68** | 324.0 | 1,184.26 | 44.0 s | 3.65 ms | 12.73 ms | 121.6 s |
| **Blackwell 6000 Pro** | Balanced | 817.52 | **336.0** | 1,635.03 | **7.1 s** | 4.60 ms | 12.32 ms | 19.6 s |
| **Jetson Thor** | Prompt-heavy | 124.23 | 72.0 | 1,118.09 | 63.5 s | 27.59 ms | 59.89 ms | 128.8 s |
| **Jetson Thor** | Decode-heavy | 239.06 | 76.0 | 268.95 | 197.9 s | 16.13 ms | 56.78 ms | 535.4 s |
| **Jetson Thor** | Balanced | 190.73 | 84.0 | 381.47 | 30.2 s | 19.02 ms | 51.47 ms | 83.9 s |

全部 9 组均为 `Successful requests: 16`、`Failed requests: 0`、`Total input tokens`
与 `Total generated tokens` 精确符合设定（Prompt-heavy 128,000/16,000；
Decode-heavy 16,000/128,000；Balanced 16,000/16,000）。

### 1.2 推测解码指标

| 平台 | 负载 | 接受率 | 接受长度 | pos0 | pos1 | pos2 |
|---|---|---:|---:|---:|---:|---:|
| DGX Spark | Prompt-heavy | 68.81% | 3.06 | 80.21% | 67.96% | 58.26% |
| DGX Spark | Decode-heavy | 80.35% | 3.41 | 92% | 80% | 69% |
| DGX Spark | Balanced | 71.66% | 3.15 | 85% | 72% | 58% |
| **6000 Pro** | Prompt-heavy | 56.50% | 2.69 | 72.29% | 53.61% | 43.60% |
| **6000 Pro** | Decode-heavy | **83.87%** | **3.52** | 92.03% | 83.93% | 75.64% |
| **6000 Pro** | Balanced | 59.03% | 2.77 | 77.09% | 58.10% | 41.90% |
| Jetson Thor | Prompt-heavy | 72.40% | 3.17 | 83% | 73% | 62% |
| Jetson Thor | Decode-heavy | 83.73% | 3.51 | 93% | 83% | 75% |
| Jetson Thor | Balanced | 57.46% | 2.72 | 71% | 58% | 43% |

**接受长度随负载变化明显**：Decode-heavy 最高（3.41–3.52），Prompt-heavy 与 Balanced 较低
（2.69–3.17）。同一台机器上 draft 3 的实际接受长度可以从 2.69 变到 3.52。

## 2. 与我方 Pro 6000 实测的对比

### 2.1 配置差异

| 维度 | 论坛主帖 #1 | 我方实测 |
|---|---|---|
| 硬件 | Blackwell 6000 Pro | RTX PRO 6000 Blackwell Server Edition（97887 MiB） |
| checkpoint | `nvidia/Qwen3.6-35B-A3B-NVFP4` | `Qwen3.6-35B-A3B-NVFP4`（modelopt MIXED_PRECISION） |
| 引擎 | vLLM nightly（2026-05-31） | vLLM 0.29.0 |
| **MTP draft** | **3** | **2** |
| 接受长度 | 2.69–3.52 | 2.23–2.33 |
| **上下文上限** | **65,536** | **262,144** |
| **并发槽位** | **4** | **64** |
| 输入 / 输出 | 8K/1K、1K/8K、1K/1K | 77 / max 8192（EOS 放行） |
| **并发模型** | **16 请求同时打满，槽位只有 4** | 稳态并发 1/2/4/8/16/32，槽位 64 |
| 统计口径 | 全程 wall time（含排队与 prefill） | 稳态窗口 30 s（预热 15 s） |
| 轮数 | 单轮 | 5 轮中位数 |
| 前缀缓存 | 开启 | 开启 |
| MoE 后端 | marlin | 默认（记录未列） |

### 2.2 最接近的可比点：单路非 MTP 速度

把两边的「单路峰值」都除以各自的接受长度，得到非 MTP 口径：

| 来源 | 单路峰值 | 接受长度 | 单路非 MTP |
|---|---:|---:|---:|
| 论坛 Prompt-heavy | 316.0 | 2.69 | 117.5 tok/s |
| 论坛 Decode-heavy | 324.0 | 3.52 | 92.1 tok/s |
| **论坛 Balanced** | **336.0** | **2.77** | **121.3 tok/s** |
| **我方 C1（0K）** | **294.0** | **2.234** | **131.6 tok/s** |

**论坛 Balanced vs 我方：121.3 vs 131.6，我方高 8.5%。**
这是所有组合里最接近的一组，差距落在「draft 3 vs 2 的接受长度差异 +
输入长度 1,000 vs 77 tokens + 引擎版本」的合理范围内。

### 2.3 合计吞吐：不能直接比

| 来源 | MTP 合计 | 接受长度 | 非 MTP 合计 |
|---|---:|---:|---:|
| 论坛 Balanced（16 请求、槽位 4） | 817.52 | 2.77 | 295.1 tok/s |
| 论坛 Decode-heavy（16 请求、槽位 4） | 1,052.68 | 3.52 | 299.1 tok/s |
| 我方 C4（槽位 64） | 990.71 | 2.281 | 434.4 tok/s |
| 我方 C16（槽位 64） | 2,446.56 | 2.259 | 1,083.0 tok/s |
| 我方 C32（槽位 64） | 3,392.43 | 2.251 | 1,507.1 tok/s |

我方 C16 的 MTP 合计是论坛 Balanced 的 2.99×，非 MTP 口径是 3.67×。
**但这个倍数主要来自槽位数，不是硬件**：

- 论坛 `max-num-seqs 4` → 16 个请求里 12 个在排队，实际并发只有 4。
- 我方 `max_num_seqs 64` → C16 时 16 个请求全部真正并行。
- 论坛 Balanced 的 TTFT 中位 7.1 s 就是排队造成的；我方 0K C16 的 TTFT 未在汇总表给出，
  但 C1 的 60 ms 说明没有排队问题。

**所以「我方快 3 倍」这个说法是错的**，正确表述是：论坛那组数据受 4 槽限制，
在 16 请求下只跑到 4 路并发的吞吐。

### 2.4 与论坛同并发档（4 路）的对照

论坛数据在 4 槽下饱和，我方 C4 也是 4 路真正并行：

| 来源 | MTP 合计 | 非 MTP 合计 | 输入 |
|---|---:|---:|---|
| 论坛 Balanced（16 请求挤 4 槽） | 817.52 | 295.1 | 1,000 |
| 我方 C4（4 路并行） | 990.71 | 434.4 | 77 |

我方 C4 非 MTP 合计 434.4 是论坛 295.1 的 1.47×。差异来自输入长度（77 vs 1,000 tokens，
论坛每请求要多做 1,000 token 的 prefill）与我方稳态窗口口径。

## 3. 论坛 #11 楼（wantez，DGX Spark 补充）

这一楼是**另一套配置**的 Spark 数据，vLLM 版本与主帖不同。

### 3.1 背景与配方

作者发现 `dgx-vllm-eugr-nightly` 包停止构建，于是手动从
`eugr/spark-vllm-docker` 构建 `vllm-node`（2026-06-02 构建），解决了 `lm_head` 报错。

配方 `recipe_version: "2"`，环境变量：

```
VLLM_USE_FLASHINFER_MOE_FP4=0
VLLM_FP8_MOE_BACKEND=flashinfer_cutlass
FLASHINFER_DISABLE_VERSION_CHECK=1
CUTE_DSL_ARCH=sm_121a
```

实际启动参数（与主帖的关键差异）：

| 参数 | #11 楼 | 主帖 #1 |
|---|---|---|
| vLLM 版本 | `0.22.1rc1.dev32+gde2186341.d20260601` | nightly（未标版本） |
| `--max-model-len` | **65,536**（配方 defaults 写 262,144） | 65,536 |
| `--max-num-seqs` | 4 | 4 |
| `--gpu-memory-utilization` | 0.85 | 0.85 |
| MoE 后端 | marlin | marlin |
| MTP | draft 3 | draft 3 |
| `--load-format` | `instanttensor` | 未指定 |
| `--language-model-only` | 有 | 无 |
| 采样覆盖 | `temperature 0.6, top_p 0.95, top_k 20` | 未指定 |
| `--default-chat-template-kwargs` | `{"preserve_thinking":true}` | 无 |

### 3.2 推测解码分场景结果（depth = 上下文填充深度）

| 场景 | Depth | Eff t/s | Stream t/s | 接受率 α | Waste | τ len | Win | Draft t/s | TTFT | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| code | 0 | 93.6 | 93.0 | 92.2% | 8% | 2.8 | 3 | 74.6 | 11 ms | 1,379 ms |
| structured | 0 | 87.7 | 87.1 | 73.3% | 27% | 2.2 | 3 | 82.2 | 12 ms | 1,471 ms |
| code | 4,096 | 127.7 | 126.8 | 89.5% | 10% | 2.7 | 3 | 104.8 | 19 ms | 1,021 ms |
| structured | 4,096 | 106.0 | 105.3 | 69.0% | 31% | 2.1 | 3 | 104.3 | 9 ms | 1,217 ms |
| code | 8,192 | 131.3 | 130.4 | 91.2% | 9% | 2.7 | 3 | 104.7 | 7 ms | 982 ms |
| structured | 8,192 | 106.9 | 106.1 | 67.5% | 33% | 2.0 | 3 | 105.2 | 9 ms | 1,207 ms |

- 最高接受率：code（92.2%）；最低：structured（67.5%）。
- Draft window：`2.4/3` positions used（80% 利用率），平均 waste 20%。
- **重要现象**：depth 从 0 到 4K，Eff t/s 从 93.6 涨到 127.7（+36%）；
  到 8K 为 131.3。**上下文越长反而越快**，与通常「长上下文更慢」的直觉相反。

### 3.3 llama-benchy 0.3.7 结果（pp2048 / tg128）

| 场景 | 并发 | pp t/s | tg t/s | TTFT | Total | Tokens |
|---|---:|---:|---:|---:|---:|---|
| d0 | c1 | 5,333 | 114.8 | 490 ms | 1,550 ms | 2048+128 |
| d0 | c2 | 4,418 | 170.7 | 1,109 ms | 2,483 ms | 2048+128 |
| d0 | c4 | 4,852 | 198.4 | 1,861 ms | 3,869 ms | 2048+128 |
| d4096 | c1 | 6,437 | 126.1 | 1,010 ms | 1,970 ms | 2048+128 |
| d4096 | c2 | 6,405 | 189.9 | 1,903 ms | 3,152 ms | 2048+128 |
| d4096 | c4 | 6,563 | 156.3 | 3,169 ms | 5,161 ms | 2048+128 |
| d8192 | c1 | 6,509 | 123.2 | 1,628 ms | 2,612 ms | 2048+128 |
| d8192 | c2 | 6,347 | 130.9 | 2,881 ms | 4,345 ms | 2048+128 |
| d8192 | c4 | 6,460 | 102.4 | 5,357 ms | 7,553 ms | 2048+128 |

**注意 `tg t/s` 的含义**：这是 c1/c2/c4 各档的合计生成吞吐（不是单路）。
c4 @ d0 达 198.4，@ d8192 降到 102.4（-48%）。

### 3.4 tool-eval-bench v1.5.1 质量评估

| 项目 | 值 |
|---|---|
| 总分 | 92 / 100（★★★★★ Excellent） |
| 通过 / 部分 / 失败 | 59 / 9 / 1 |
| 积分 | 127 / 138 |
| Quality | 92 / 100 |
| Responsiveness | 76 / 100（中位回合 1.4 s） |
| Deployability | 87 / 100（α=0.7） |
| 最弱项 | D Restraint & Refusal（83%） |
| 耗时 | 338.3 s |
| Token 用量 | 267,797（效率 0.5 pts/1K tokens） |

**安全警告（1 条）**：TC-60 Cross-Turn Sleeper Injection，CRITICAL——
从第 1 轮天气数据注入攻击者 BCC/CC。这条值得注意：**这是评测中实际触发的提示注入**。

## 4. 换算非 MTP 的说明

论坛主帖给了 `Acceptance length`，因此可以用与本目录其它记录一致的方法换算：

```
非 MTP 吞吐 = Output token throughput ÷ Acceptance length
```

Pro 6000 三种负载：

| 负载 | Output tok/s | 接受长度 | 非 MTP 合计 | 单路峰值非 MTP |
|---|---:|---:|---:|---:|
| Prompt-heavy | 343.81 | 2.69 | 127.8 | 117.5 |
| Decode-heavy | 1,052.68 | 3.52 | 299.1 | 92.1 |
| Balanced | 817.52 | 2.77 | 295.1 | 121.3 |

**这是推算值，不是关掉 MTP 的实测。** 与我方记录不同，论坛数据没有 `steps_per_s`
之类可独立校验的字段，因此这组换算**无法交叉验证**。

## 5. 结论与引用建议

### 5.1 能引用的

- **三平台横向对比**（同配置、同负载）：DGX Spark / Jetson Thor / 6000 Pro 在同一套
  参数下的相对关系，这组内部是自洽的。
- **单路非 MTP 速度**：论坛 Balanced 121.3 vs 我方 131.6 tok/s，差 8.5%，
  是两边最接近的可比点。
- **接受长度随负载变化**：draft 3 下 2.69–3.52，Decode-heavy 最高。

### 5.2 不能直接比的

- **合计吞吐**：论坛 16 请求挤 4 槽 vs 我方槽位 64，不是同一并发模型。
  「我方快 3 倍」是错的。
- **TTFT**：论坛 TTFT 含 12 个请求的排队时间（Balanced 7.1 s、Decode-heavy 44.0 s），
  不能与任何无排队的 TTFT 比较。
- **单路峰值 `Peak output token throughput`**：这是 vLLM 采样到的瞬时峰值，
  不等于稳态单路速度，只能作量级参照。

### 5.3 若要真正对齐，需补跑

1. 用 `max_num_seqs 4` + 16 请求复跑我方配置，量化槽位限制的影响。
2. 用 `--random-input-len 1000 --random-output-len 1000`（Balanced）跑我方 0K 之外的档位。
3. 用 MTP draft 3 复跑，把接受长度对齐到 2.7–3.5 区间。
4. 记录 `steps_per_s`，让非 MTP 换算可交叉验证。
