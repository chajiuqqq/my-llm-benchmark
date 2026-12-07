# Qwen3.6-35B-A3B 跨硬件性能对比

整理日期 2026-12-06。**本目录只做整理与对照，未重跑任何测试**；所有数值保留来源原文口径，
缺失项写 `-` 或「未公布」，不为缺失指标补 0。

## 目录定位

同一模型 `Qwen3.6-35B-A3B`（35B 总参 / 约 3B 激活 MoE）在不同硬件与不同来源下的性能数据汇总，
用于横向对比与报告引用。命名按**模型**而非硬件，后续新增其他硬件或来源的数据直接在本目录加文件。

## 文件一览

| 文件 | 内容 | 来源性质 |
|---|---|---|
| [`INDEX.md`](INDEX.md) | **总索引**：2 条实测 + 5 个公开来源 + 分析文件 + 可视化，含跨来源口径速查表 | 汇总 |
| [`rtx-pro-6000-millstoneai.md`](rtx-pro-6000-millstoneai.md) | Millstone AI 报告：1× RTX PRO 6000 Blackwell 96GB，FP8，含非 MTP 与 MTP 两份 | 第三方公开报告 |
| [`rtx-pro-6000-onprem-ai.md`](rtx-pro-6000-onprem-ai.md) | onprem.ai：1× RTX PRO 6000 Blackwell，NVFP4 + SGLang + EAGLE，两个 profile（1M / 256K） | 第三方公开报告 + 原始 YAML |
| [`rtx-pro-6000-nvidia-forum.md`](rtx-pro-6000-nvidia-forum.md) | NVIDIA 论坛主题 371810：DGX Spark / Jetson Thor / 6000 Pro 三平台同配置对比，含 #11 楼 Spark 补充 | 第三方论坛帖 |
| [`spark-gb10-gpuwerk.md`](spark-gb10-gpuwerk.md) | GPUwerk 站点 DGX Spark（GB10）全部 benchmark 数据整理 | 第三方公开站点 |
| [`spark-gb10-fp8-vs-nvfp4-note.md`](spark-gb10-fp8-vs-nvfp4-note.md) | note.com（Pju，2026-05-04）：GB10 上 FP8 vs NVFP4 对比，含 kernel 归因分析 | 第三方个人博客 |
| [`spark-gb10-mine-vs-gpuwerk.md`](spark-gb10-mine-vs-gpuwerk.md) | 我的 GB10 实测 vs GPUwerk Spark 数据的逐项对照与口径分析 | 本地实测 + 第三方 |
| [`spark-gb10-nvfp4-full-and-peak.md`](spark-gb10-nvfp4-full-and-peak.md) | GB10 新实测（nv-community NVFP4 + MTP3 + vLLM 0.34.0）：基础矩阵 + **峰值吞吐与承载并发** | 本地实测 |
| [`cross-hardware-table.md`](cross-hardware-table.md) | 三方单路 decode / TTFT / 并发扩展 / 功耗 / MTP 行为并置对照表 | 汇总 |
| [`comparison-checklist.md`](comparison-checklist.md) | 跨硬件对比口径检查表：记录卡、必须一致的硬门槛、必须披露项、可移植的相对量、常见误读 | 方法 |
| `card-data.json` / `comparison-card.html` / `comparison-card.png` | 上一条对照的可视化长图（`html-data-card` 产出） | 派生 |
| `nvfp4-fourway-card-data.json` / `nvfp4-fourway-card.html` / `nvfp4-fourway-card.png` | NVFP4 四组对比长图：Spark 实测/公开 × Pro 6000 实测/公开，MTP 与非 MTP 分开展示 | 派生 |

## 数据来源索引

| 硬件 | 来源 | 链接 |
|---|---|---|
| 1× RTX PRO 6000 Blackwell 96GB | Millstone AI（2026-05-25） | https://www.millstoneai.com/inference-benchmark/qwen3-6-35b-a3b-fp8-1x-rtx-pro-6000-blackwell |
| 同上（MTP 版） | Millstone AI（2026-05-25） | https://millstoneai.com/inference-benchmark/qwen3-6-35b-a3b-mtp-fp8-1x-rtx-pro-6000-blackwell |
| 1× RTX PRO 6000 Blackwell（NVFP4 / SGLang / EAGLE） | onprem.ai（2026-11-14） | https://www.onprem.ai/en/ai-llm-models/qwen36-35b-a3b/ |
| DGX Spark / Jetson Thor / 6000 Pro（NVFP4 / MTP3） | NVIDIA 论坛 shahizat（2026-05-31）、wantez（2026-06-02） | https://forums.developer.nvidia.com/t/371810 |
| NVIDIA GB10（DGX Spark 类） | GPUwerk（2026-12-03 / 12-04） | https://gpuwerk.com/docs/benchmarks/ |
| DGX Spark 兼容机（GB10，FP8 vs NVFP4） | note.com Pju（2026-05-04） | https://note.com/pju/n/ndb7e47ac938a?hl=en |
| GIGABYTE AI TOP ATOM（GB10） | 本地实测（2026-11-18） | [`logging/gb10-qwen3.6-35b-a3b-vllm-tp1-pp1/REPORT.md`](../../logging/gb10-qwen3.6-35b-a3b-vllm-tp1-pp1/REPORT.md) |
| 1× RTX PRO 6000 Blackwell（NVFP4 + MTP2） | 本地实测（2026-12-06） | [`logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md`](../../logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md) |
| 1× NVIDIA GB10（spark-189a，NVFP4 + MTP3，含峰值测试） | 本地实测（2026-12-06 / 12-07） | [`logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md`](../../logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md) |

## 跨来源对比的三条硬约束

1. **硬件不同量级**：RTX PRO 6000 是 96 GB GDDR7 独显工作站卡；GB10 是 128 GB LPDDR5X 统一内存
   桌面 SoC。两者单路 tok/s 差距不能只读成「机器好坏」。
2. **口径差异优先于性能差异**：精度（FP8 / NVFP4）、MTP draft 数（无 / 2 / 3）、KV dtype
   （全精度 / FP8）、前缀缓存（开 / 关）、输出长度、统计方式（稳态窗口 / 全程 wall / 收敛终止）
   都会移动数字。引用时必须连口径一起写。
3. **并发语义不统一**：Millstone 的「concurrent requests」指同时活跃请求，并注明每槽可服务
   4–5 个用户；GPUwerk 的 concurrency 与本仓库 `llm_decode_bench.py` 的并发档位也不完全同义。

各文件末尾都写了「可比性」小节，说明哪些数字能直接相减、哪些不能。

## 新增硬件数据时

1. 在本目录新建 `<硬件>-<来源>.md`，开头写明抓取日期、来源链接、是否重跑。
2. 保留原文口径与单位；第三方数字标注为「reported / 未复现」。
3. 末尾补「与本目录其他记录的可比性」小节，列出硬件、精度、引擎、draft、缓存、并发、轮数差异。
4. 若要出图，改 `card-data.json` 后用 `html-data-card` 重新构建导出，不要手改生成的 HTML。
