# GPUwerk DGX Spark 性能测试数据整理

整理日期 2026-12-06。来源为 gpuwerk.com 公开页面，抓取时点 2026-12-06。
**只做整理与摘录，未重跑任何测试**；所有数值保留原文口径与单位，缺失项写 `-` 或「未公布」。

| 页面 | 链接 |
|---|---|
| 基准总览（本文主来源） | https://gpuwerk.com/docs/benchmarks/ |
| Qwen3.6-35B-A3B 模型页 | https://gpuwerk.com/docs/models/qwen3-6-35b-a3b/ |
| 12-03 负载测试长文 | https://gpuwerk.com/blog/dgx-spark-load-test-qwen-gpt-oss/ |
| Gigabyte AI TOP ATOM 机型页 | https://gpuwerk.com/docs/benchmarks/gigabyte-ai-top-atom/ |
| 压测脚本（12-03） | https://gpuwerk.com/assets/benchmarks/gb10-2026-12-03/vllm-sweep.sh.txt |
| 压测客户端（12-03） | https://gpuwerk.com/assets/benchmarks/gb10-2026-12-03/bench.py.txt |
| 原始日志（12-03 Qwen3.6 MTP3） | https://gpuwerk.com/assets/benchmarks/gb10-2026-12-03/vllm-qwen36-mtp3.txt |
| 原始日志（12-03 Qwen3.6 无 MTP） | https://gpuwerk.com/assets/benchmarks/gb10-2026-12-03/vllm-qwen36.txt |

## 0. 口径约定（先读这段）

GPUwerk 自己区分两类数字，全文沿用：

- **GPUwerk-measured**：自家/合作方机队实跑，带原始日志链接。
- **reported**：第三方数字，GPUwerk 未复现，只标注引擎、格式、并发与日期。

几个反复出现、容易读错的点：

- **吞吐口径有两种**：一种只算生成 token（generated / output tok/s），一种算 prompt + generated
  合计（total token throughput）。同一行数字可以差 3 倍，引用时必须说清是哪一种。
- **单路 vs 合计**：单请求 decode 与「N 并发合计吞吐」不是同一个指标，不可直接相减。
- **prompt 长度与输出长度**会明显影响 decode；各表长度不同，跨表比较只作参考。
- **GB10 各机型同速**：芯片与 128 GB LPDDR5X（273 GB/s）相同，官方称不同厂商机型差距
  不超过跑测波动，因此本文的 GB10 数字对所有 GB10 机型（含 Gigabyte AI TOP ATOM）通用。

## 1. 2026-12-03 实测：六组 vLLM 配置（1–64 并发）

条件：vLLM `0.34.1rc1` nightly（镜像 digest `3f80650e4049`），单台 DGX Spark（合作方机队，
测试时整机下线），12 条 prompt（code / prose / JSON / reasoning，各约 70–80 tokens），
512 输出 tokens，temperature 0，`--max-num-seqs 64`，**关闭前缀缓存**，Qwen 模型用 FP8 KV cache，
`--max-model-len 32768`，每档跑 2 轮，0 失败请求。

### 1.1 每请求 decode 速度（tok/s，两轮平均）

| 模型 | 1 | 2 | 4 | 8 | 16 | 32 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.6-35B-A3B NVFP4 + MTP 3 | **120.0** | 92.4 | 66.5 | 52.0 | 30.9 | 21.6 | 16.1 |
| Qwen3.6-35B-A3B NVFP4 | 82.0 | 62.8 | 48.8 | 38.5 | 22.8 | 15.4 | 11.9 |
| gpt-oss-20b | 47.7 | 33.8 | 20.5 | 16.8 | - | - | 16.8 |
| gpt-oss-120b | 34.9 | 20.8 | 9.0 | 5.3 | - | - | 5.3 |
| Qwen3.8-27B NVFP4 + MTP 3 | 25.6 | 23.1 | 15.9 | 8.3 | - | - | 8.3 |
| Qwen3.8-27B NVFP4 | 12.4 | 11.5 | 9.7 | 6.3 | - | - | 6.3 |

> 总览页对 gpt-oss 与 Qwen3.8 只给 1 / 4 / 16 / 64 四档（4 档为 33.8 / 20.5 / 16.8 等），
> 2 / 8 / 32 档数值取自对应原始日志；两者在 4 / 16 档不完全一致（见 §1.3 注）。

### 1.2 合计输出吞吐（tok/s，全部请求之和）

| 模型 | 1 | 2 | 4 | 8 | 16 | 32 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.6-35B-A3B NVFP4 + MTP 3 | 117 | 177 | 257 | 315 | 460 | 642 | 777 |
| Qwen3.6-35B-A3B NVFP4 | 81 | 125 | 192 | 235 | 361 | 489 | 585 |
| gpt-oss-20b | 47 | 85 | 133 | 170 | 324 | 562 | **797** |
| gpt-oss-120b | 34 | 59 | 81 | 97 | 142 | 198 | 258 |
| Qwen3.8-27B NVFP4 + MTP 3 | 25 | 47 | 83 | 124 | 216 | 321 | 388 |
| Qwen3.8-27B NVFP4 | 12 | 24 | 46 | 67 | 153 | 245 | 306 |

### 1.3 Qwen3.6-35B-A3B 原始日志细读

从 `vllm-qwen36-mtp3.txt` / `vllm-qwen36.txt` 逐档读出的值（每档 2 轮，取均值）：

| 并发 | MTP3 合计 | MTP3 单请求 | 无 MTP 合计 | 无 MTP 单请求 | MTP 增益（合计） | MTP3 TTFT 中位 | 无 MTP TTFT 中位 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 117.4 | 120.0 | 81.4 | 82.0 | 1.44× | 75 ms | 56 ms |
| 2 | 177.0 | 91.9 | 124.7 | 62.9 | 1.42× | 115 ms | 85 ms |
| 4 | 257.1 | 66.5 | 192.4 | 48.8 | 1.34× | 151 ms | 136 ms |
| 8 | 315.4 | 52.0 | 235.5 | 38.5 | 1.34× | 190 ms | 155 ms |
| 16 | 460.4 | 31.0 | 361.1 | 22.8 | 1.27× | 369 ms | 248 ms |
| 32 | 641.8 | 21.6 | 488.6 | 15.4 | 1.31× | 470 ms | 390 ms |
| 64 | 776.9 | 16.2 | 585.0 | 12.0 | 1.33× | 804 ms | 420 ms |

- **MTP 增益随负载衰减**：单用户 1.46×（页面正文口径），64 并发降到 1.35×，任何档位都没变成负收益。
- **MTP 会推高 TTFT**：64 并发下 TTFT 中位从 420 ms 涨到 804 ms，因为 drafting 占用 GPU 空闲时间。
- **「每请求 ≥20 tok/s」的上限**：Qwen3.6 + MTP 撑到 32 并发（21.6 tok/s），无 MTP 与 gpt-oss-20b
  只到 16 并发，gpt-oss-120b 到 4，Qwen3.8 + MTP 到 8，Qwen3.8 无 MTP 单用户都达不到。
- **64 不是吞吐上限**：所有模型在 64 并发时合计仍在上升；gpt-oss-20b 以 797 tok/s 略高于
  Qwen3.6 + MTP 的 777。

> 注：总览页表格把 gpt-oss-20b 的「4 / 16」档写成 33.8 / 20.5（单请求）与 16 / 797 等，
> 与长文及原始日志的档位切分不完全对应，引用时以原始日志为准。

## 2. 2026-12-03 实测：四组 llama.cpp 配置

llama.cpp b12931（Qwen3.6 / gpt-oss-120b），PrismML fork `prism-b12232-f702476`（Bonsai，
stock llama.cpp 无法加载）。同 12 条 prompt 与 512 输出，每档 3 轮。

| 模型 | 1 请求 | 4 并发合计 | 16 并发合计 |
|---|---:|---:|---:|
| Qwen3.6-35B-A3B UD-Q4_K_M + MTP | 98.3 | 190 | 282 |
| gpt-oss-120b MXFP4 | 55.3 | 84 | 130 |
| Ternary Bonsai 2.5 27B + MTP（PrismML fork） | 61.3 | 105 | 149 |
| Bonsai 27B 1-bit（PrismML fork） | 50.5 | 117 | 168 |

## 3. 2026-12-04 实测：Qwen4 35B-A3B（llama.cpp v1.1.1）

Qwen4 35B-A3B 于 12-03 发布，次日用 Unsloth 4-bit GGUF 在合作方 Spark 上跑。16 槽 × 16,384 tokens。
MTP 参数：`--spec-type draft-mtp --spec-draft-n-min 0 --spec-draft-n-max 3 --spec-draft-p-min 0.1`。

| 模型 | 1 请求 | 4 并发合计 | 16 并发合计 |
|---|---:|---:|---:|
| Qwen4 35B-A3B UD-Q4_K_XL + MTP | 65.8 | 130 | 201 |
| Qwen4 35B-A3B UD-Q4_K_XL | 54.5 | 128 | 207 |

## 4. GPUwerk 机队实测（2026-09-02，vLLM 0.27.1，AWQ 4-bit）

机器为 Lenovo ThinkStation PGX（GB10），GPU 上无其他负载。

| 并发 | Qwen3-Coder 30B-A3B 合计 | 单请求 | Llama 3.3 70B 合计 | 单请求 |
|---:|---:|---:|---:|---:|
| 1 | 80.9 | 80.9 | 6.0 | 6.0 |
| 8 | 845 | 35.2 | 125 | 5.2 |
| 32 | 1,679 | 18.4 | 298 | 3.9 |
| 64 | 2,421 | 13.1 | 466 | 2.8 |
| 128 | 3,010 | 8.2 | 485（峰值） | 1.4 |
| 256 | 3,235（峰值） | 4.5 | 300 | 0.4 |

口径提醒：并发 1 是单独一轮（8 请求、128 in / 512 out），数字是**生成** tok/s；
其余各行是 512 in / 256 out、每并发槽 3 个请求，数字是 vLLM **total token throughput**
（prompt + generated）。按日志，纯生成约为其三分之一：30B 在 256 并发为 1,078 tok/s，
70B 在 128 并发为 162 tok/s。

- **MoE 饱和、dense 崩塌**：30B 从 128 到 256 并发只多 7.5% 吞吐，但每 token 中位耗时
  从 122 ms 涨到 221 ms；70B 吞吐从 485 掉到 300，TTFT 中位从 8 s 涨到 40 s。
- **Prefill（8,192-token prompt）**：30B 5,705 tok/s，70B 391 tok/s。
- **一次公开撤回**：同日早先版本因同卡另有负载被撤回并重跑。教训是「GPU 空闲」的证据是
  持有者的请求日志，而不是单点 `nvidia-smi` 利用率采样。

## 5. 第三方上报数字（reported，GPUwerk 未复现）

单流 decode，除非并发列另有说明。

| 模型 | 格式 | 引擎 | Decode tok/s | Prefill tok/s | 并发 | 来源 | 日期 |
|---|---|---|---:|---:|---|---|---|
| gpt-oss-120b | MXFP4 | llama.cpp build 7941 | 58.7 | 2,444 | 1 | llama.cpp DGX Spark results | 2026-02-05 |
| gpt-oss-120b | 4-bit | vLLM 0.26.1 nightly（forum harness） | 60.7 | TTFT 131 ms | 1（8 并发合计 116–153） | NVIDIA forum | 2026-08-10 |
| gpt-oss-120b | MXFP4 | vLLM 26.03 容器 | 33.5 | 未公布 | 1（256 并发合计 862.8） | Dendro Logic | 2026-04-22 |
| Qwen3-Coder-Next | 4-bit | vLLM 0.26.1 nightly | 74.8 | TTFT 104 ms | 1（8 并发合计 289.0） | NVIDIA forum | 2026-08-10 |
| Qwen3-30B-A3B | 4-bit | vLLM 0.26.1 nightly | 77.1 | 未公布 | 1（8 并发合计 313.4） | NVIDIA forum | 2026-08-10 |
| Qwen3.6-35B-A3B | NVFP4, MTP draft 3, FP8 KV | vLLM eugr build 1ea84d74b | 86.3 @4k 填充（78.8 @50k，31.5 @100k） | 未公布 | 未说明 | SparkBench | 2026-08-04 |
| Qwen3.6-35B-A3B | NVFP4, 256k 上下文 | 未说明 | 81 | 未公布 | 1 | noze（引 MiaAI-Lab） | 2026-08-06 |
| Qwen3.6-35B-A3B | NVFP4, Unsloth 配方 + 推测解码, 256k | 未说明 | ~106 | 未公布 | 1 | openclawdc | 2026-08-05 |
| Qwen3.6-35B-A3B | 未说明量化 | vLLM 0.28.0 GB10 profile, MTP 3 | 97.7 | 6,265 | 1（8K in / 256 out, SPEED-Bench） | vLLM recipes | 2026-08-31 |
| Gemma-4-26B-A4B + MTP | NVFP4 | vLLM 0.26.1 nightly | 54.9 | TTFT 94 ms | 1（8 并发合计 303.6） | NVIDIA forum | 2026-08-10 |
| Gemma 4 26B-A4B | NVFP4 | vLLM 0.19 | 52 | TTFT 53 ms | 1 | ai-muninn | 2026-04-05 / 06-21 |
| Qwen3.8-27B（dense） | FP8 / NVFP4 | vLLM 0.27.1 | ~104 / ~134（合计） | 未公布 | 16，1k in / 1k out | NVIDIA forum | 2026-08-15 |
| Nemotron-3-Super-120B-A12B | NVFP4 | vLLM cu130-nightly | 22.7–23.7 | ~1,900 | 1（`--max-num-seqs 4`） | vLLM 项目文章 | 2026-06-01 |
| Nemotron-3-Super-120B-A12B | NVFP4 | vLLM + CUTLASS K=64 修复 | ~24（此前约 12） | 未公布 | 1 | NVIDIA forum PSA | 2026-03-29 |
| Nemotron Super 49B v1.5（dense） | NVFP4 | vLLM 26.03 容器 | 5.79 | 未公布 | 1（256 并发合计 695.1） | Dendro Logic | 2026-04-22 |
| Mistral Small 4 119B | NVFP4 | vLLM 0.21 | 28.76–30 | 未公布 | 1（4 并发合计 74.44） | NVIDIA forum | 2026-03 ~ 05 |
| GLM-5.3-Flash (320B-A18B) | UD-Q2_K_XL, 108.72 GB | llama.cpp | 15.4 散文 / 23.6 代码 | 未公布 | 1 | ai-muninn | 2026-08-30 |
| DeepSeek-V4-Flash-0731（单 Spark） | 2-bit 专家 + FP4 | vLLM-Moet-GB10 fork（ASUS Ascent GX10） | ~13 散文 / ~21 代码 | ~753 | 1 | Hugging Face thread | 2026-08-06 ~ 09 |
| gpt-oss-20b | MXFP4 | llama.cpp build 7941 | 83.4 | 4,506 | 1 | llama.cpp DGX Spark results | 2026-02-05 |
| Qwen3-Coder-30B-A3B | Q8_0 | llama.cpp build 7941 | 61.1 | 2,987 | 1 | llama.cpp DGX Spark results | 2026-02-05 |
| Qwen3-235B-A22B | UD-Q4_K_XL, 134 GB | llama.cpp，单 Spark | ~1.8 | 未公布 | 1 | NVIDIA forum | 2025-12-17 |

两条规律：**MoE + 少量激活参数**（Qwen3-30B-A3B、Gemma 4 26B-A4B、gpt-oss-20b/120b）
短 prompt 单流约 50–85 tok/s；**dense 模型**做不到（Nemotron 49B 5.79、dense Gemma 4 31B 约 7）。
Qwen3-235B-A22B 则是「装不下」的例子：134 GB 文件超过单 Spark 128 GB，只有约 1.8 tok/s。

## 6. 为什么同样硬件上的 Spark 数字互相矛盾

GPUwerk 归纳的七个因素（核查日期 2026-10-11），每个都给出实例：

| 因素 | 实例 | 影响 |
|---|---|---|
| 引擎 | gpt-oss-120b 单流：vLLM 33.5 / Ollama v0.12.6 41.1 / SGLang ~50 / llama.cpp 7941 58.7 / vLLM 0.26.1 nightly 60.7 | 同一模型同一芯片 1.8× 差距；vLLM 出现在两端，说明单靠引擎解释不了 |
| 负载形态 | Dendro Logic 约 1,500 prompt tokens + 结构化 JSON；forum harness 与 llama-bench 用短 prompt | 长 prompt 与受限 JSON 降低 decode；Dendro 的 33.5 比 forum 的 60.7 低 27 tok/s |
| 单流 vs 合计 | Dendro gpt-oss-120b：并发 1 为 33.5，256 并发合计 862.8（每请求 3.62） | 26× 差距；不含并发与 token 口径的标题数字不可比 |
| 量化格式 | Qwen3.8-27B 16 并发：NVFP4 134.41 vs FP8 104.44 输出 tok/s | 格式决定每 token 读取字节数，约随带宽变化；质量也不同 |
| 引擎构建与 sm_121 内核支持 | Nemotron-3-Super NVFP4 因 CUTLASS K=64 tile 支持从约 12 涨到约 24 tok/s | 同模型纯软件变化 2×；GB10 是 sm_121，预编译 wheel/kernel 不一定通用 |
| 补丁与 fork | DeepSeek-V4-Flash 约 13–21 tok/s 跑在 vLLM-Moet-GB10 fork 上 | fork/补丁数字未必能在 stock 安装上复现 |
| 固件 | Petronella 更新 8 台 GB10 后合成 fp16 burn 从 88.6–91.4 降到 77.6–81.3 TFLOPS，同时 Qwen3.8-27B 服务从 23.1 涨到 25.0 tok/s | 单一厂商 8 台轶事，非受控实验；算力测试与 LLM decode 可以反向变化 |

## 7. 双 Spark：Qwen3-32B-AWQ 单节点 vs TP=2（2026-11-12 实测）

vLLM 0.33.0，1,024 in / 256 out，`--max-model-len 8192`，`--gpu-memory-utilization 0.85`，
两台 GB10 用一根 ConnectX-7（200 Gb/s 端口）直连，NCCL over RoCE。

| 并发（prompt 数） | 单 Spark 生成 tok/s | 双 Spark 生成 tok/s | 加速比 | TTFT 中位 | 平均 TPOT |
|---|---:|---:|---:|---|---|
| 1（8） | 11.47 | 20.10 | 1.75× | 1,187 → 687 ms | 82.8 → 47.3 ms |
| 4（16） | 42.12 | 70.65 | 1.68× | 813 → 531 ms | 88.3 → 52.7 ms |
| 16（64） | 101.32 | 164.84 | 1.63× | 7,059 → 3,952 ms | 133.2 → 83.1 ms |

- 加速比低于 2× 且随负载上升而缩小：每层都要等一次跨节点交换，batch 大小不改变这段等待。
- KV cache 从 338,112 tokens 涨到 731,392 tokens（权重分摊后每节点剩余内存更多），
  16 并发 TTFT 从 7.1 s 降到 4.0 s 主要来自这里。
- 链路实测：NCCL all_reduce 22.1 GB/s @1 GiB、20.4 GB/s @64 MiB、13.6 GB/s @8 MiB，
  8 KiB 延迟 16.9 µs；GPUDirect RDMA 关闭（GB10 统一内存的预期行为）；
  同一根线单流 TCP 仅 14.1 Gbit/s。
- 局限：一个模型、一对机器、一天、每行一轮；合作方托管，家用/办公线路；随机 token prompt。

## 8. 双 Spark 第三方数据（DeepSeek-V4-Flash，单流 decode）

| 配置 | 引擎 | 量化 | 上下文 | Decode tok/s | 来源 | 日期 |
|---|---|---|---|---:|---|---|
| 1 Spark | vLLM-Moet-GB10 fork | 2-bit 专家 + FP4 | 未说明 | ~13 散文 / ~21 代码 | Hugging Face thread | 2026-08-09 |
| 1 Spark | DwarfStar 4（ds4） | 非对称 GGUF, ~110 GiB | 1M 配置 | 26.7 | noze（引 MiaAI-Lab） | 2026-08-06 |
| 1 Spark | ds4 GB10 fork + 推测解码 | 2-bit | 实际 12k | ~28 | NVIDIA forum | 2026-08-01 |
| 1 Spark | 未具名 | NVFP4, 精简 | 裁剪 | ~55 典型 / 78 峰值 | openclawdc | 2026-08-05 |
| 2 Sparks TP=2 | vLLM（jasl fork）, MTP 2 | 官方 FP8 | 200K | ~44 | NVIDIA forum | 2026-05-16 |
| 2 Sparks TP=2 | vLLM 0.21.1, MTP 2 | 官方 checkpoint, FP8 KV | 1M | 45.7 空载 / 30.4 @980K | NVIDIA forum | 2026-06-04 |
| 2 Sparks TP=2 | vLLM over RoCE | 0731，量化未说明 | 1M | 82.4 | noze（引 MiaAI-Lab） | 2026-08-06 |

结论：第二台 Spark 买到的是官方权重与长上下文，而不只是速度——最好的单 Spark 精简版
反而比典型的双 Spark FP8 运行更快。另一组双节点数据是 Qwen3-235B-A22B 用 llama.cpp RPC，
从约 1.8 涨到 12.5 tok/s（因为单 Spark 装不下 134 GB）。

## 9. 并发到底带来什么（Dendro Logic，2026-04-21）

负载：约 1,500 prompt tokens in / 最多 400 out，结构化 JSON，只计生成 token。

| 模型 | 并发 | 合计吞吐 | 每请求速度 |
|---|---:|---:|---:|
| Nemotron Super 49B NVFP4 | 1 | 5.79 tok/s | 5.79 tok/s |
| Nemotron Super 49B NVFP4 | 256 | 695.1 tok/s | 2.85 tok/s |
| gpt-oss-120B MXFP4 | 1 | 33.5 tok/s | 33.6 tok/s |
| gpt-oss-120B MXFP4 | 256 | 862.8 tok/s | 3.62 tok/s |

49B 从 1 到 256 并发合计涨 120 倍（batching 共享权重读取），但每请求降到 2.85 tok/s。
这是吞吐结论不是延迟结论：适用于夜间批处理、批量分类、agent 队列，不适合聊天窗口。

## 10. Ollama vs vLLM（同 harness，2026-08-10）

单台 DGX Spark（driver 580.173.02，CUDA 13.0），400 max output tokens。

| 模型 | 引擎 | 单流 | 8 并发合计 | Prefill TTFT |
|---|---|---:|---:|---:|
| Qwen3-Coder-Next | Ollama | 59.2 | 60.4 | 215 ms |
| Qwen3-Coder-Next | vLLM | 74.8 | 289.0 | 104 ms |
| Gemma-4-26B-A4B + MTP | Ollama | 49.6 | 51.9 | 511 ms |
| Gemma-4-26B-A4B + MTP | vLLM | 54.9 | 303.6 | 94 ms |
| gpt-oss-120B | Ollama | 42.1 | 42.5 | 449 ms |
| gpt-oss-120B | vLLM | 60.7 | 116–153 | 131 ms |
| Qwen3-30B-A3B | Ollama | 85.2 | 87.5 | 161 ms |
| Qwen3-30B-A3B | vLLM | 77.1 | 313.4 | 未公布 |

- Ollama 在四个模型上 8 并发合计与单流相差不超过 2.3 tok/s（作者解读为未做 batching）。
- vLLM 合计是自身单流的 1.9–5.5×。
- 单流赢家取决于模型：Qwen3-30B-A3B 上 Ollama 更快（85.2 vs 77.1）。
- 作者提示：相同配置的并发数字在多次运行间可波动达 30%。

## 11. Prefill：GB10 真正的强项

- gpt-oss-120b prefill 上报值：Ollama 1,169 tok/s（2025-10）→ llama.cpp build 7941 2,444 tok/s（2026-02）。
- vLLM 文章实测 Nemotron-3-Super 在 7,234-token prompt 上约 1,880 tok/s；
  2026-08 forum harness 报约 6,000 tok/s 并平推到 27,000 tokens（未点名模型）。
- 自家两组：8,192-token prompt 上 30B 为 5,705 tok/s、70B 为 391 tok/s，差 15 倍。
- **prefill 速率随长度下降**：同一 30B 拉满 262,144 上下文时降到 586 tok/s，单请求耗时 447 秒。
- TTFT：短 prompt 0.42 s，7,234-token 输入 3.85 s。

适合：长 prompt 短回答（合同摘要、字段抽取、带长系统提示的分类）。
不适合：短 prompt 长回答（纯 decode，会显得平庸）。

## 12. 一行公式预测 decode

```
tokens/sec ≈ 内存带宽 ÷ 每 token 读取的激活参数字节数
```

Spark 内存带宽 273 GB/s。示例：gpt-oss-120b MXFP4 约 5B 激活参数 ≈ 3 GB/token
→ 273 ÷ 3 ≈ 90 tok/s 理论上限；实测 58.7（llama.cpp）与 60.7（vLLM）约为其三分之二。
真实引擎一般落在上限的 50–80%。低于约 10 tok/s 就不适合聊天窗口。
注意是**激活参数**而非总参数——这正是 MoE 表现好的原因，也是 dense 49B 只有 5.79 的原因。
推测解码（MTP）是突破该上限的主要手段：forum harness 把 Gemma 4 26B-A4B 从 30.3 提到 54.9 tok/s。

对 Qwen3.6-35B-A3B（约 3B 激活）：Q8_0 每 token 约 3.2 GB → 上限约 85 tok/s；
4-bit 约 1.7 GB → 上限约 160 tok/s。

## 13. Qwen3.6-35B-A3B 模型页要点

规格（核查 2026-10-11）：35B 总参 / 约 3B 激活（MoE，256 专家，每 token 8 routed + 1 shared）；
40 层 = 10 组「3 层 Gated DeltaNet + 1 层 Gated Attention」，全部带 MoE FFN；
原生上下文 262,144，可扩展到 1,010,000；带 MTP 训练；Apache 2.0；2026 年 4 月发布。

权重体积与剩余内存（Spark 可寻址约 121.6 GiB，未计 KV 与 OS）：

| 构建 | 权重 | 剩余 |
|---|---:|---:|
| GGUF UD-Q4_K_XL（4-bit） | 22.9 GB | 约 100 GiB |
| NVFP4 | 约 24 GB | 约 99 GiB |
| GGUF Q8_0（控制台 preset） | 36.9 GB | 约 87 GiB |
| GGUF Q8_0 + MTP 权重 | 37.8 GB | 约 86 GiB |
| BF16 GGUF | 71.1 GB | 约 55 GiB |

- KV cache 很小：只有 10 层 Gated Attention 保留逐 token 缓存，每层 2 个 KV head × 256 维，
  BF16 下约 20 KiB/token，满 262,144 上下文约 5 GiB（Q8_0 KV 再减半）。限制这台机器的是速度不是上下文。
- GPUwerk 控制台 preset 是 **llama.cpp** 路线：Q8_0 GGUF，65,536 上下文分给 4 槽（每槽约 16,384），
  Q8_0 KV，**无 MTP、无 `--mmproj`**（纯文本）。GPUwerk 未公布该 preset 的实测 tok/s。
- vLLM 路线：GB10 profile 的实测用 vLLM 0.28.0 + 3-token MTP draft + `gpu_memory_utilization` 0.5；
  文档要求 vLLM ≥ 0.28.0 才能为 NVFP4 选到更快的 FlashInfer decode kernel。
- GPUwerk API：`qwen3.6-35b-a3b`，NVFP4 + vLLM，131,072 上下文，$0.05/M input、$0.02/M cached、$0.70/M output。
- 租用一台 Spark 整月约 $577（$0.79 × 730 h），按 $0.70/M output 约等于 824M 输出 token 的 API 费用。

## 14. 机型间差异：Gigabyte AI TOP ATOM

StorageReview 用 vLLM 跑 gpt-oss-120b 一小时，五台 GB10 机型：

| 机型 | Prefill-heavy, batch 64 | Decode-heavy, batch 64 | 评测日期 |
|---|---:|---:|---|
| ASUS Ascent GX10 | 约 2,700 tok/s | 约 260 tok/s | 2026-03-03 |
| Dell Pro Max with GB10 | 2,707.15 tok/s | 273.54 tok/s | 2026-03-03 |
| Acer Veriton GN100 | 2,777.56 tok/s | 292.41 tok/s | 2026-03-03 |
| **Gigabyte AI TOP ATOM** | 2,771.38 tok/s | **299.41 tok/s** | 2026-03-03 |
| HP ZGX Nano G1n | 2,773.3 tok/s | 262.9 tok/s | 2026-04-24 |

- prefill-heavy 一列跨度 2.6%；nvfp4bench 四厂商 FP4 算力相差 3.5% 以内。
- AI TOP ATOM 是该组 decode-heavy 最高的一台，且顺序与温度无关（最热的机器跑出最高数字）。
- 该机实测峰值：1 小时 vLLM 后 CPU 90 °C / GPU 81 °C，GPU 峰值功耗 75.54 W。
- 单流 llama.cpp gpt-oss-120b：GX10 57.19 tok/s vs 维护者 DGX Spark 表 58.72 tok/s（不同构建）。

## 15. FAQ 里的可引用数字

- 单台 Spark 能跑多少 tok/s：取决于每 token 激活参数量。自家机队 Qwen3-Coder 30B-A3B 单请求
  80.9 tok/s、Llama 3.3 70B 6.0 tok/s；第三方单流从 dense Nemotron Super 49B 的 5.79 到
  Qwen3-30B-A3B 的 77–85，gpt-oss-120b 为 33.5–60.7。
- 70B 跑得动吗：单用户慢（6.0 tok/s），批量可用（128 并发峰值 485 tok/s），
  8,192 prompt 上 prefill 391 tok/s。dense 70B 每 token 读约 37 GB 权重，273 GB/s 把上限压到约 7.4 tok/s。
- 12-03 负载测试的 64 并发 TTFT 中位：Qwen3.6 420 ms、Qwen3.6 + MTP 804 ms、gpt-oss-20b 977 ms、
  Qwen3.8-27B 1.2 s、Qwen3.8 + MTP 2.0 s、gpt-oss-120b 2.2 s（prompt 很短，长 prompt 会更长）。

## 16. 口径风险清单（引用前必看）

1. 「total throughput」是否包含 prompt tokens——同一行数字可差约 3 倍。
2. 单请求 decode 与 N 并发合计不可混用。
3. prompt 长度、输出长度、是否 constrained JSON 都会移动 decode。
4. 量化格式（NVFP4 / FP8 / AWQ / GGUF）决定每 token 字节数。
5. sm_121 上内核支持与引擎构建差异可造成 2× 变化。
6. fork/补丁数字未必能在 stock 安装复现。
7. 固件升级可能让算力测试与 LLM decode 反向变化。
8. 同一配置多次运行间并发数字可波动达 30%（forum harness 作者提示）。
9. GPUwerk 曾因同卡另有负载公开撤回数据；判断 GPU 空闲应看持有者请求日志而非单点利用率采样。
