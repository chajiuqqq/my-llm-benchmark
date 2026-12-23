# DGX Spark 单机测试进展与结论

截至 2026-12-15 · 单机 1 × NVIDIA GB10

## 单机测试进度

| 模型 | 测试阶段 | 负责人 | 关键结果 |
| --- | --- | --- | --- |
| **Qwen3.6-35B-A3B NVFP4** | Smoke | Chris | 模型列表校验和冒烟生成均通过。 |
| **Qwen3.6-35B-A3B NVFP4** | 系统性能（baseline） | Chris | 4K 输入单用户 **100.70 tok/s**，平均首字延迟 484.31 ms。16 并发整机 400.06 tok/s，每路 24.28 tok/s。 |
| **Qwen3.6-35B-A3B NVFP4** | 并发压测（peak） | Chris | [短输入](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261207/results/summary.md)下整机最高有效吞吐为 833.09 tok/s（64 并发）。要求每路至少 20 tok/s 时，短输入和 32K 输入最高分别为 **32 并发和 4 并发**。 |
| **Qwen3.6-35B-A3B NVFP4** | 基准测试（eval） | Leaf | C-Eval **90.64%**，GPQA-Diamond **82.83%**，HumanEval Pass@1 **87.20%**。 |
| Qwen3.8-27B | 系统性能（baseline） | Leaf（Spark）、Jianning（AMD 对照） | 1K 输入、1K 输出上限，单用户吞吐为 Spark 11.30 tok/s、AMD 12.27 tok/s。 |
| Qwen3.8-27B | 并发压测（peak） | Leaf（Spark）、Jianning（AMD 对照） | 短请求并发上限为 32 时，聚合吞吐为 Spark **195.13 tok/s**、AMD 89.35 tok/s。 |
| Qwen3.8-27B | 稳定性测试 | Leaf | **部分验证**。9K 输入、1K 输出上限、8 并发，500 个排队请求全部成功，耗时约 140 分钟。固定到达率下的稳定性待验证。 |
| Qwen4-35B-A3B FP8 | Smoke | Chris | 基线冒烟生成通过。DFlash2 的 [3 项公共冒烟检查和 9 项功能检查](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/full-20261214/EXECUTION-NOTE.md)均通过。 |
| Qwen4-35B-A3B FP8 | 系统性能（baseline） | Chris | 短输入单用户吞吐为基线 31.32 tok/s、DFlash2 **70.08 tok/s**。DFlash2 代码生成单独测得 99.08 tok/s。 |
| Qwen4-35B-A3B FP8 | 并发压测（peak） | Chris | [DFlash2 的 8K 压测](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/peak-20261215/results-peak/summary.md)仅 2 并发三轮均有效，整机 76.47 tok/s。**峰值待复测**。 |


**本阶段里程碑为 Qwen3.6-35B-A3B NVFP4。** 建议从 4K 输入、16 并发开始业务验证。输入增至 32K 时，建议先测 4 并发。Qwen3.8 的跨平台对照和 Qwen4 的社区版对照均存在测试条件差异，结果仅用于筛选复测方案。

![单机实测总览，含性能、质量与两组对照的负责人](card.png)

## 1. 阶段里程碑 · Qwen3.6-35B-A3B NVFP4

### 短提示单用户峰值 · Chris

`ctx=0` 场景实际输入 77 tokens。单并发下，第 4 轮平均输出速度最高，达到 **112.23 tok/s**，五轮中位数为 106.94 tok/s。图中峰值取[五轮记录](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/results/samples.csv)中最高的单轮平均速度。

### 社区对照 · 单用户输出速度

[GB10 社区散点数据](sources/reports/qwen3.6-35b-a3b-hardware-comparison-20261206/spark-scatter/scatter-data.json)中，顶部两项单用户吞吐对照选取同为 NVFP4、MTP-3 且明确记录输入长度及单路速度的两组数据。绿色数字取社区并发 1 的 `per` 字段，本机短输入展示五轮峰值，4K 展示五轮中位数。

- 短输入下，本机 77 tokens 为 106.94 tok/s，GPUwerk（`gpuwerk`）约 70–80 tokens 为 120.00 tok/s，输出 512 tokens。GPUwerk 未标明该值为峰值。
- 4K 输入下，本机为 100.70 tok/s，THe-Plague（`plague_mtp3_4k`）为 95.20 tok/s，输出 256 tokens。

各组输出长度和统计方式有差异，仅作参考。文件中没有同口径的短输入峰值、4K TTFT 或 4K 下 16 并发整机吞吐。

### 单用户吞吐与上下文长度

16:9 汇总图的横轴按实际输入 token 数取对数，1K = 1,024 tokens。橙色圆点取本机 `samples.csv` 中并发 1、状态为 `ok` 的五轮 `per_user_tps` 中位数。输入 77、4K、32K、128K、247K 时，分别为 **106.94、100.70、66.01、32.18、18.52 tok/s**。日志中的 256K 档实际输入为 252,928 tokens（247K）。

[社区数据提取文件](community-qwen36.json)保留了 [Google 文档](external/GB10.pdf)第二节的 11 行配置、单流数据和多并发记录，另列补充来源。散点图共 20 点，其中本机 5 点、社区 15 点。图例按案例简称区分，未特别说明的系列均为 MTP-3。

- GPUwerk 沿用仓库原始对照，70–80 tokens 按中点 75 定位。开启和关闭 MTP 分别为 120.0 和 82.0 tok/s。
- [wantez #11 的逐档记录](sources/reports/qwen3.6-35b-a3b-hardware-comparison-20261206/rtx-pro-6000-nvidia-forum.md#33-llama-benchy-037-结果pp2048--tg128)按 [llama-benchy 的深度定义](external/llama-benchy.md)将预填深度加上 2K 提示，得到名义上下文 2K、6K、10K。取单并发 tg128，分别为 114.8、126.1、123.2 tok/s。代码任务峰值单独保留。
- [THe-Plague 原始模型卡](external/THe-Plague.md#benchmark-results)使用改版权重，输出 256 tokens。Plague M3、M4 分别对应 MTP-3、MTP-4，均为 seqs=1，覆盖 1K、4K、16K、32K、64K。MTP-2 标为 seqs=4，无 MTP 仅有约数，均留在提取文件中。
- 未标明上下文的单流数据、仅给出多并发总吞吐的数据和双卡记录均不入图。各来源的权重、任务和输出长度不同，不据此计算加速比。

### 4K 输入下的并发选择 · Chris

使用 vLLM、TP1、PP1、MTP 3，输入 4,096 tokens，输出上限 8,192 tokens。单用户输出 **100.70 tok/s**，首个 token 平均等待 **484.31 ms**。后者取各轮单并发 `ttft_avg` 的五轮中位数。

| 并发 | 每路平均输出（tok/s） | 整机稳态输出（tok/s） |
| ---: | ---: | ---: |
| 1 | 100.70 | 99.47 |
| 2 | 82.05 | 162.58 |
| 4 | 58.06 | 229.71 |
| 8 | 40.01 | 319.07 |
| **16** | **24.28** | **400.06** |
| 32 | 12.60 | 442.73 |

并发从 16 加到 32，整机吞吐仅增加 10.7%，每路平均速度下降 48.1%。若更看重交互速度，每路要求提高至 50 或 100 tok/s 时，最高达标档位分别为 4 并发和 1 并发。

**为什么单并发有两个值？** 每路速度按请求计算，取首个到末个输出 token 之间的平均间隔的倒数，再对请求取平均。整机吞吐用稳态窗口内流式 usage 记录的输出 token 增量除以测量时长。两者的起止点和平均方式不同，最后各取五轮中位数，得到 100.70 和 99.47 tok/s，相差 1.23 tok/s。不能直接用每路速度乘以并发数推算整机吞吐。详见[测试脚本](sources/benchmark/llm_decode_bench.py)。

### 长输入下的容量变化 · Chris

沿用每路平均至少 20 tok/s 的门槛。下表只取实际测过且有效的最高达标档位，不在相邻档位间推算。

| 实际输入（tokens） | 单用户输出（tok/s） | 最高达标并发 | 该档每路（tok/s） | 该档整机（tok/s） |
| ---: | ---: | ---: | ---: | ---: |
| 4,096 | 100.70 | 16 | 24.28 | 400.06 |
| 32,768 | 66.01 | 4 | 30.42 | 138.67 |
| 131,072 | 32.18 | 2 | 20.77 | 53.80 |
| 252,928 | 18.52 | 未达标 | — | — |

最长输入下单用户也未达到门槛。长文档请求应单独验证并发和首字等待时间，不能套用 4K 的容量。上述门槛约束的是平均速度，无法保证每个请求都达标。

来源：[部署记录](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/deployment.md) · [五轮汇总](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/results/summary.md) · [逐轮结果](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/results)

### EvalScope 质量基准 · Leaf

| 任务 | 评测内容 | 正确或通过 / 总题数 | 结果 |
| --- | --- | ---: | ---: |
| C-Eval | 52 个学科的中文选择题 | 1,220 / 1,346 | 90.64% |
| GPQA-Diamond | 研究生级科学推理 | 164 / 198 | 82.83% |
| HumanEval | Python 代码生成与沙箱执行 | 143 / 164 | Pass@1 87.20% |

公开分差 = 本次实测百分比 − 模型卡百分比，单位为百分点（pp）。

- C-Eval 对照 [Qwen 原版模型卡](external/Qwen.md) 的 90.0%，差值 **+0.64 pp**。
- GPQA-Diamond 对照 [NVIDIA NVFP4 模型卡](external/nvidia.md) 的 84.8%，差值 **−1.97 pp**。
- 上述两张模型卡未提供同口径的 HumanEval Pass@1，故不计算分差。

模型版本、提示与生成设置未完全对齐，分差不能直接解释为量化或硬件造成的变化。三项均完成单轮评测。C-Eval 按总题数计算正确率，HumanEval 统计首次生成即通过的比例。三项结果分别作为后续回归基准，不合并为一个总分。质量与性能来自独立部署，未验证 Chris 的服务配置能逐题复现 Leaf 的得分。

来源：[Leaf 的 EvalScope 原始报告](sources/reference/Leaf-qwen3.6-eval-2026-12-14/evalscope-qwen36-35b-a3b-gb10-eval1-report-2026-12-14.md)

## 2. Qwen3.8-27B · Spark 与 AMD 平台对照

**Spark GB10 由 Leaf 负责，AMD AI Max+ 395 由 Jianning 负责。** 下表按 **聚合吞吐 / 单用户吞吐** 展示，单位为 tok/s。前者取表中并发上限，后者取相同目标输入和输出上限下独立运行的 C1。两者都采用整组输出 tokens 除以整组时长，包含首字等待。C1 与高并发下每路分摊的速度不同。

| 目标输入 / 输出上限（tokens） | 并发上限 | 每端请求数 | Spark · vLLM Bench | AMD · AIPerf |
| --- | ---: | ---: | ---: | ---: |
| 77 / 256 | 32 | 50 | 195.13 / 11.28 | 89.35 / 12.50 |
| 1,024 / 1,024 | 8 | 20 | 67.58 / 11.30 | 46.72 / 12.27 |

**精度与计算路径**

- Spark GB10 的启动日志显示 `compressed-tensors` 选择了 FP8 和 NVFP4 算子，主计算为 BF16，KV 缓存为 FP8 E4M3。归档缺少权重配置，整模权重精度待确认。
- AMD AI Max+ 395 使用 `amd/Qwen3.8-27B-Quark-AWQ-MXFP4`，权重和动态激活均配置为 MXFP4。该平台通过模拟量化与反量化执行，线性运算使用更高精度。

两个场景中 Spark 的整组输出吞吐均较高。1K 场景更适合进一步核对，两端每请求实际平均输出约为 1,024 和 1,023 tokens。短请求中 AMD 实际共输出 6,329 tokens，明显低于配置上限 12,800 tokens。两端的模型配置、工具和实际生成长度存在差异，无法从本轮数据分离出硬件本身的贡献。

Spark 还完成了 500 个请求的排队测试，目标输入 9K、输出上限 1K、并发上限 8，全部成功，整组输出 60.99 tok/s。请求集中提交，约 140 分钟的完成时间包含排队，不能据此推断固定到达率下的持续服务能力。

来源：[Leaf 的 Spark 报告](sources/reference/Leaf-qwen3.8-spark-gb10-2026-12-14/README.md) · [Jianning 的 AMD 报告](sources/reference/Jianning-qwen3.8-amd-aimax-395-2026-12-15/Qwen3.8-27B-Quark-AWQ-MXFP4_test_file/test_report/Qwen3.8-27B-Quark-AWQ-MXFP4测试报告.md)

## 3. Qwen4-35B-A3B FP8 · 基线与社区版对照

**负责人 Chris。** 基线与 DFlash2 社区版的目标模型均为 FP8 权重，使用单机 GB10，短请求输出上限为 512 tokens。单用户列为每路速度，并发列为整机稳态吞吐，单位均为 tok/s。

| 方案 | 实际输入（tokens） | 完整轮数 | 单用户 | 8 并发 | 16 并发 | 32 并发 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 无 MTP 基线 | 89 | 2 | 31.32 | 135.75 | 186.90 | 268.34 |
| 社区版 DFlash2 | 约 122 | 3 | 70.08 | 212.93 | 301.89 | 394.51 |

社区版的单用户速度为基线的 **2.24 倍**，32 并发整机吞吐为基线的 **1.47 倍**。单用户场景的相对提升更大，建议优先复测交互请求。两组实际输入与轮数不同，倍率描述本次配置间的差异，不能作为 DFlash2 的独立加速比。

**社区版在代码生成任务上确实超过 90 tok/s。** [单请求代码测试 `code_t0`](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/full-20261214/results/samples.csv) 输入 63 tokens、输出 512 tokens，三轮解码速度分别为 103.55、87.47、99.08 tok/s，中位数 **99.08 tok/s**。上表的 70.08 tok/s 来自短提示持续压测。两类负载分开报告，代码测试不与基线的短提示结果计算倍率。

基线第三轮由操作者中止，按执行说明使用前两轮完整产物。两组 4K 单并发没有同时有效的结果，因此不报告 4K 加速比。Chris 的 Qwen3.6 与 Qwen4 主流程均有非零退出记录，本文仅引用对应汇总中标记为 `ok` 的档位。

来源：[基线部署](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/deployment.md) · [执行说明](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/EXECUTION-NOTE.md) · [两轮汇总](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results-2round/summary.md) · [社区版部署](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/full-20261214/deployment.md) · [三轮汇总](sources/logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/full-20261214/results/summary.md)

## 归档说明

[网页版汇总图](card.html) · [文件校验清单](SHA256SUMS)

正文链接指向包内副本。以下原始链接供联网核对，外部文档中的其他网站链接仍需联网。

- [GB10.pdf](external/GB10.pdf) · [原始链接](https://docs.google.com/document/d/1VSb5NtEpdVgOmhIfU_an9BsbJSuiBUE9Viy13zaXG28/edit)
- [llama-benchy.md](external/llama-benchy.md) · [原始链接](https://github.com/eugr/llama-benchy/blob/main/README.md)
- [THe-Plague.md](external/THe-Plague.md) · [原始链接](https://huggingface.co/THe-Plague/Qwen3.6-35B-A3B-abliterated-NVFP4-MTP#benchmark-results)
- [Qwen.md](external/Qwen.md) · [原始链接](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [nvidia.md](external/nvidia.md) · [原始链接](https://huggingface.co/nvidia/Qwen3.6-35B-A3B-NVFP4)

### 外部报告中的附件缺口

Leaf 和 Jianning 的原始报告按原样保留。Leaf 过程笔记里的本机报告链接可改用[这份包内副本](sources/reference/Leaf-qwen3.6-eval-2026-12-14/evalscope-qwen36-35b-a3b-gb10-eval1-report-2026-12-14.md)。另有 18 个附件路径未在仓库中找到对应文件，仅影响原报告中的二级引用。

- `../../新建 文本文档.txt`
- `Desktop/eval/evalscope-eval/gpqa_diamond/20261210_052901/configs/task_config.yaml`
- `Desktop/eval/evalscope-eval/gpqa_diamond/20261210_052901/logs/eval_log.log`
- `Desktop/eval/evalscope-eval/humaneval/console-20261211-011016.log`
- `Desktop/eval/startup-2026-12-09-0956.log`
- `Desktop/eval1/evalscope-eval/ceval/20261210_092509/configs/task_config.yaml`
- `Desktop/eval1/evalscope-eval/ceval/20261210_092509/logs/eval_log.log`
- `Desktop/eval1/evalscope-eval/ceval/20261210_092509/reports/Qwen3.6-35B-A3B/ceval.json`
- `Desktop/eval1/evalscope-eval/humaneval/20261211_064155/configs/task_config.yaml`
- `Desktop/eval1/evalscope-eval/humaneval/20261211_064155/reports/Qwen3.6-35B-A3B/humaneval.json`
- `Desktop/eval1/evalscope-eval/humaneval/20261211_064155/reviews/Qwen3.6-35B-A3B/humaneval_openai_humaneval.jsonl`
- `Desktop/eval1/evalscope-eval/humaneval/console-20261211-064145.log`
- `Desktop/eval1/evalscope-eval/qpga/20261211_072047/configs/task_config.yaml`
- `Desktop/eval1/evalscope-eval/qpga/20261211_072047/logs/eval_log.log`
- `Desktop/eval1/evalscope-eval/qpga/20261211_072047/reports/Qwen3.6-35B-A3B/gpqa_diamond.json`
- `Documents/ChatGPT/learning/qwen36-gb10-deployment-evalscope-overview-2026-12-14.png`
- `Documents/ChatGPT/learning/qwen36-startup-config-2026-12-09.png`
- `Downloads/comparison-checklist.md`
