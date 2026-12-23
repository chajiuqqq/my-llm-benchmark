# DeepSeek V4.1 Flash 社区实测对比｜单台 DGX Station GB300

三份社区归档覆盖单机单卡、单机异构双卡和双机互联。本文只汇总外部实测，未在本仓库复跑。日期按归档目录标注，各轮测试日期见下文。

**单台 GB300 能用 Grace 内存运行约 510.3 GB 的官方权重。** 1017 在接近 4K 输入的 12 次单并发请求中，纯解码为 **299.6 tok/s**，计入首包等待后为 **275.4 tok/s**。1214 在约 32 tokens 的短输入下测得 C1 解码 150.3 tok/s，C32 合计 810.6 tok/s。两组输入长度和任务不同，无法据此判断模型升级带来的速度变化。

## 社区方案总览

C 表示并发请求数。速度单位均为 tok/s，C1 为单请求速度，多并发列为所有请求的总吞吐。每行保留同一配置的结果。

| 社区报告 | 硬件 | 官方权重 | 引擎与方案 | C1 解码 | 多并发解码 | 测试条件 |
|---|---|---|---|---:|---:|---|
| [catid 09-10](../reference/catid-deepseek-v4.1-flash-dgx-station-2026-09-10/README.md) | 2 台 GB300，双路 400GbE RoCE | 原版 dba1be0a | vLLM PP2 + DSpark | 252.9 | C64 3,257.9 | 双机流水线并行 |
| catid | 同上 | 同上 | vLLM TP2 + DSpark | 201.0 | C64 3,401.6 | 双机张量并行 |
| catid | 同上 | 同上 | SGLang TP2+EP2，AR | 106.8 | C64 2,236.7 | Data Direct，无推测解码 |
| [J-M 10-29](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/README.md) | 单台 GB300 + Grace | 1017 | vLLM v28-prob | 217.2 | C8 494.3 | BR4 普通文本，T=1 |
| J-M 10-29 | 同上 | 1017 | vLLM v28-prob | **299.6** | — | TR2 约 4K 输入子集，T=1 |
| [J-M 12-20](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/README.md) | 单台 GB300 + Grace | 1214 | vLLM 69a W0 | 150.3 | C32 810.6 | 短输入，T=0 |
| J-M 12-20 | 单台 GB300 + RTX PRO 6000 Max-Q | 1214 | 69a u291 Marlin | 139.6 | C32 1,618.8 | 辅助卡计算冷专家 |
| J-M 12-20 | 同上 | 1214 | 69a u291 CUTLASS | 119.7 | C32 1,536.7 | 辅助卡计算冷专家 |

在 69a 同轮测试中，增加 PRO 6000 并使用 Marlin 后，C32 总吞吐约翻倍，C1 下降约 7%。以下仅讨论不使用辅助 GPU 的结果。

## 单卡部署对照

两轮均使用 1 张 GB300（250.7 GiB HBM3e）和 Grace（494.5 GiB LPDDR5X），通过 NVLink-C2C 访问主机内存。官方权重保留 MXFP4 路由专家和 FP8 Attention / Engram。UVA 使 GPU 能访问放在 Grace 内存中的冷专家权重，专家卸载预算不代表主机内存总占用。

| 项目 | 1017 · v28-prob | 1214 · Recipe 69a W0 |
|---|---|---|
| 权重修订 | 1bae0e10 | 8108c1f4 |
| 测试轮次 | 10-26 BR4 P，10-29 TR2 A/A2 | 12-18 Phase W，alpha=0 |
| vLLM 镜像标签 | deepseekv41-flash-0909 | r69-nightly-124544149d |
| 每层热 / 冷专家 | 295 / 89，自适应驻留 | 291 / 93，固定映射 |
| CPU 专家卸载预算 | 60 GiB | 66 GiB，日志实测 65.14 GiB |
| 最大序列数 | 24 | 32 |
| 批处理 token 上限 / 长预填充分块阈值 | 8,192 / 6,144 | 8,192 / 6,144 |
| DSpark 草稿长度 | 1–8 路 K=5，9–24 路 K=1，概率采样 | 1–16 路 K=5，17–32 路 K=3 |
| GPU KV 容量（原文单位） | 2,481,694 tokens | 20.51 GiB |
| KV 分层 | 未启用 NVMe 分层 | 16 GiB CPU 层 + NVMe 文件层 |
| 部署状态 | 单卡参考版本，验证后停用保留 | 实验版本 |

参数依据 [1017 启动脚本](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/results/2026-10-26-br4-probabilistic-drafting/scripts/launch_br3.sh)、[BR4 配置卡](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/card-br4.yaml)、[1214 W0 测试脚本](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/scripts/run_phaseW_glp_gate.sh) 和 [W0 日志](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/results/2026-12-18-69a-initial/raw/phaseW-glp/w0_alpha0_stock_path.gates.txt)。1214 的[通用启动脚本](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/scripts/launch-69a.sh)默认启用双卡，且 DSpark 调度与 W0 有差异。复核上表时应使用 W0 脚本。

## 1017 重点实测｜约 4K 输入、256 输出

从 [TR2](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/results/2026-10-29-tr2-share-topk/README.md) 的两个 v28-prob 对照组 [A](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/results/2026-10-29-tr2-share-topk/raw/arms/A/perclass-TR2-A-t1-r1-c1.json) 和 [A2](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/results/2026-10-29-tr2-share-topk/raw/arms/A2/perclass-TR2-A2-t1-r1-c1.json) 筛选输入 4,000–4,105 tokens 的 C1 请求，排除实验组 B。两轮共用 6 条提示词，温度为 1。以下为按原始时间戳重新汇总的数据。

| 任务 | 输入 tokens | 请求数 | 纯解码 tok/s | 端到端 tok/s |
|---|---:|---:|---:|---:|
| 结构化文本 | 4,067–4,102 | 4 | 251.1 | 223.0 |
| 代码 | 4,029–4,049 | 4 | 331.7 | 311.4 |
| Shell 操作 | 4,040–4,068 | 4 | 334.0 | 312.7 |
| 合计 | 4,029–4,102 | 12 | 299.6 | 275.4 |

纯解码按 `Σ(ct − ct_first) / Σ(t_last − t_first)` 计算，首包可能含多个 token。端到端按 `Σct / Σ(t_last − t_send)` 计算，包含首包等待时间。

**适用范围**：样本不含普通文本，逐请求前缀缓存命中情况未确认。不能将该结果视为固定 4,096 tokens、无缓存的标准测试。两份单卡归档中未找到 1214 同口径的 4K 数据。

<details>
<summary>展开 6 条提示词的逐轮解码速度</summary>

| 提示词 ID | 输入 tokens | A tok/s | A2 tok/s |
|---|---:|---:|---:|
| h2-structured-25 | 4067 | 308.35 | 231.88 |
| h2-structured-28 | 4102 | 220.55 | 260.43 |
| h2-code-7 | 4029 | 333.17 | 358.32 |
| h2-code-10 | 4049 | 363.41 | 283.54 |
| h2-shell_ops-23 | 4068 | 347.18 | 283.73 |
| h2-shell_ops-28 | 4040 | 348.32 | 370.41 |

</details>

## 1017 补充实测｜BR4 不同任务

[BR4 P 组原始 CSV](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/results/2026-10-26-br4-probabilistic-drafting/throughput.csv) 每类 40 条提示词，固定输出 256 tokens，两轮取均值。下表未按输入长度筛选。另一个[混合负载测试](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/card-br4.yaml)在 T=1、C1 下为 181.1 tok/s。

| 任务 | T=0 C1 | T=0 C8 总计 | T=1 C1 | T=1 C8 总计 |
|---|---:|---:|---:|---:|
| 普通文本 | 238.13 | 537.34 | 217.17 | 494.28 |
| 结构化文本 | 254.07 | 553.54 | 241.94 | 589.59 |
| 代码 | 328.66 | 702.95 | 269.87 | 626.8 |
| Shell 操作 | 347.09 | 806.62 | 319.75 | 723.3 |
| 工具 JSON | 307.25 | 851.17 | 293.99 | 791.76 |

## 1214 重点实测｜短输入并发与长输入预填充

W0 使用官方权重，未开启 GLP 干预。每档一批请求，最大输出 256 tokens。点击并发数可查看原始 JSON。最大首包延迟仅代表该批请求。

| 并发 | 平均输入 tokens | 解码总 tok/s | 单路中位 tok/s | 端到端总 tok/s | 最大首包延迟 | 成功数 |
|---|---:|---:|---:|---:|---:|---:|
| [C1](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c1.json) | 32 | 150.3 | 150.3 | 134.4 | 210 ms | 1/1 |
| [C8](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c8.json) | 32 | 368.4 | 45.7 | 335.5 | 140 ms | 8/8 |
| [C16](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c16.json) | 31 | 514.6 | 32.1 | 460.4 | 220 ms | 16/16 |
| [C32](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c32.json) | 31 | 810.6 | 25.3 | 733.9 | 270 ms | 32/32 |

[长输入冷预填充](../reference/J-M-Recipes-deepseek-v4.1-flash-gb300-recipe-69a-2026-12-20/results/2026-12-18-69a-initial/raw/phaseW-glp/prefill_w0_alpha0_stock_path_cold.json)使用 170,577 tokens，首 token 延迟 4.623 秒，预填充速度 **36,900.4 tok/s**，长文本检索通过。这是输入处理速度，不能与上表的输出速度直接比较。
