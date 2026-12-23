# Qwen3.6-35B-A3B 在 GB10 Spark 上的 EvalScope 测试报告

报告整理日期：2026-12-14  
测试日期：2026-12-10 至 2026-12-11  
结果来源：`C:\Users\01260094\Desktop\eval1\evalscope-eval`  
模型服务名：`Qwen3.6-35B-A3B`

## 1. 结果摘要

| 数据集 | 测试内容 | 正确 / 总题数 | 本次得分 | 完成情况 |
| --- | --- | ---: | ---: | --- |
| C-Eval | 中文跨学科选择题，52 个学科 | 1,220 / 1,346 | **90.64%** | 1,346 题完成，0 项推理错误 |
| GPQA-Diamond | 研究生级科学选择题 | 164 / 198 | **82.83%** | 198 题完成，0 项最终推理错误 |
| HumanEval | Python 代码生成与执行验证 | 143 / 164 | **Pass@1 87.20%** | 164 题均生成并完成沙箱验证 |

三项均为**单轮评测**，配置中的 `repeats: 1`、`use_cache: null`。此处的“完成”表示本次配置选取的题目完成，不代表不同数据集的分数有相同难度或可以直接相加。与此前 `eval\evalscope-eval` 归档相比，本报告以 **`eval1` 新结果**为准；尤其不沿用旧 HumanEval 沙箱失败时的 0% 或旧 GPQA 缓存续跑分数。

## 2. 部署环境与评测口径

硬件为用户提供的 **GB10 Spark**。评测配置通过 `http://127.0.0.1:48170/v1` 的 OpenAI 兼容接口访问服务，归档中未记录设备序列号或评测时的独立 GPU 状态快照。模型部署参数采用用户提供的 [启动日志](<C:/Users/01260094/Desktop/eval/startup-2026-12-09-0956.log>)，它与评测配置中的服务模型名相符。

| 项目 | 记录值 |
| --- | --- |
| 模型与推理框架 | `Qwen3.6-35B-A3B`；vLLM 0.34.0 |
| 量化与计算 | NVFP4 量化模型；vLLM 日志记录 `modelopt_mixed`，选用 Marlin NVFP4 权重量化内核；主计算 dtype 为 BF16 |
| 并行 | TP=1，PP=1，DP=1 |
| 设备内存与实例预算 | 121.69 GiB；`gpu_memory_utilization=0.6`，实例预算 73.01 GiB |
| 启动时模型与 KV 预算 | 模型加载内存 21.89 GiB；最终 KV 池 42.90 GiB、1,946,911 tokens |
| 上下文与调度 | `max_model_len=262144`；`max_num_seqs=64`；`max_num_batched_tokens=8192` |
| 服务优化 | 分块 Prefill 开启；前缀缓存关闭；MTP 推测解码 3 tokens；CUDA Graph 捕获上限 256 |
| EvalScope | 1.15.1，Native 后端，`openai_api`；`eval_batch_size=8`；`seed=42` |
| 生成配置 | `temperature=0`、`max_tokens=64000`、请求超时 1,800 秒 |

`eval_batch_size=8` 是评测器批次设置，**不等同于服务端最大并发 64**。本次是质量评测，不是最大吞吐或最大并发压测。启动显存预算的可视化见 [配置图](<C:/Users/01260094/Documents/ChatGPT/learning/qwen36-startup-config-2026-12-09.png>)；KV 池容量不等于每一时刻实际占用。

| 数据集 | 数据来源与划分 | 提示配置 | 沙箱 |
| --- | --- | --- | --- |
| C-Eval | ModelScope `evalscope/ceval`，`val` | 5-shot；示例选择不随机 | 无需代码执行 |
| GPQA-Diamond | ModelScope `AI-ModelScope/gpqa_diamond`，`train` | 0-shot；选项不打乱 | 无需代码执行 |
| HumanEval | ModelScope `opencompass/humaneval`，`test` | 0-shot | Docker，`python:3.11-slim`，8 个沙箱 |

## 3. 逐项分析

### 3.1 C-Eval：90.64%

52 个学科共 1,346 题，正确 1,220 题。报告的按学科等权宏平均为 **90.85%**，与按题数加权的总正确率 90.64% 口径不同。

| 类别 | 正确 / 题数 | 正确率 |
| --- | ---: | ---: |
| 人文 Humanities | 238 / 257 | 92.61% |
| 社会科学 Social Science | 252 / 275 | 91.64% |
| 理工 STEM | 393 / 430 | 91.40% |
| 其他 Other | 337 / 384 | 87.76% |

分数较低的学科包括电气工程 **25/37（67.57%）**、离散数学 **11/16（68.75%）**、体育科学 **15/19（78.95%）**、城乡规划 **37/46（80.43%）**。这些学科题数有限，解释时应保留分母。逐题评分中有 **1 题未提取出有效选项**：高中数学第 9 题生成达到 64,000 tokens，`stop_reason=max_tokens`，在停止前没有给出规定格式的最终选项。其余 125 道错题有提取到选项。C-Eval 的 1,346 题是本次 `val` 配置实际加载的题目，不能说成覆盖整个公开数据集。

### 3.2 GPQA-Diamond：82.83%

本次是 `use_cache: null` 的新运行，**164/198** 正确。198 条预测与 198 条评分均存在，最终执行摘要为 198 成功、0 错误。日志出现 **2 次请求超时后的重试警告**，但没有留下最终失败样本。

34 道错题中，33 题提取到了选项，**1 题未提取出最终选项**。该题第 88 号请求输出达到配置的 **64,000 tokens 上限**，`stop_reason=max_tokens`；末尾仍在推理，没有规定格式的 `ANSWER: [LETTER]`。本次分数因此也包含生成长度及答案格式的影响。请求耗时长尾明显：中位数 **184.30 秒**，P99 **4,267.82 秒**，最大值 **8,041.55 秒**；这与“单次请求超时 1,800 秒”并不矛盾，报告耗时可能包含重试过程。不能把平均耗时解释为固定单题运行时间。

### 3.3 HumanEval：Pass@1 87.20%

164 道题均获得模型预测。本次控制台日志明确记录 **8 个 Docker 沙箱创建成功**并完成初始化，逐题评分为 **143 通过、21 未通过**，因此 Pass@1 **87.20%** 是有效的本次评测结果。

21 道未通过题的代码执行错误分布：**12** 道断言失败、**5** 道缩进错误、**3** 道语法错误、**1** 道索引错误。这里的 `execution_result.status=error` 是该题代码运行或测试失败，并非旧归档中“沙箱池未创建”的环境故障。错误类型说明代码正确性与代码提取/格式都会影响成绩。另有 1 条输出达到 64,000 tokens 上限，`stop_reason=max_tokens`，但其提取代码仍通过了测试。

## 4. 运行时间与性能记录

| 数据集 | 评测日志时间 | 总用时 | 平均请求耗时 | 耗时中位数 | EvalScope `Avg Thpt` | 平均输入 / 输出 tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| C-Eval | 12-10 09:25:09–11:37:24 | 2 小时 12 分 15 秒 | 46.60 秒 | 39.00 秒 | 42.98 tok/s | 1,038 / 2,003 |
| GPQA-Diamond | 12-11 07:20:47–10:07:26 | 2 小时 46 分 39 秒 | 360.55 秒 | 184.30 秒 | 23.33 tok/s | 277 / 8,411 |
| HumanEval | 12-11 06:41:55–07:08:25 | 26 分 30 秒 | 62.65 秒 | 52.62 秒 | 47.10 tok/s | 178 / 2,951 |

`Avg Thpt` 是 EvalScope 报告的**请求级输出速率统计**，不是服务在并发 8 或并发 64 下的聚合输出吞吐。三个任务的提示、输出长度、重试和沙箱步骤不同，因此这些速度数字不构成同负载性能对比。OpenAI API 归档未提供 TTFT 与 TPOT，报告中不补造这些指标。

## 5. 测试过程中遇到的问题及原因

本节区分**旧轮次的环境故障**与 **`eval1` 本轮的实际问题**。旧轮次仅用于说明排障过程，不纳入第 1 节成绩。

| 阶段与问题 | 日志证据 | 可确认的原因 | 对成绩的影响 / 本轮状态 |
| --- | --- | --- | --- |
| **旧轮次 HumanEval：Docker 沙箱无法创建** | Docker 拉取 `python:3.11-slim` 时访问 `registry-1.docker.io` 超时，8 个沙箱未能初始化，后续提示沙箱池为空。见[旧控制台日志](<C:/Users/01260094/Desktop/eval/evalscope-eval/humaneval/console-20261211-011016.log>)。 | **镜像拉取所需的 Docker Hub 连接超时**；不是模型接口返回了错误代码。日志不足以进一步定位为代理配置、DNS 或上游网络中的哪一项。 | 旧轮次报告的 Pass@1=0% 无法评价模型代码能力；`eval1` 重新测试时 8 个沙箱正常创建，143/164 的结果有效。 |
| **旧轮次 GPQA：需要缓存续跑** | [旧评测日志](<C:/Users/01260094/Desktop/eval/evalscope-eval/gpqa_diamond/20261210_052901/logs/eval_log.log>)记载“186 cached, 12 to run”；[旧配置](<C:/Users/01260094/Desktop/eval/evalscope-eval/gpqa_diamond/20261210_052901/configs/task_config.yaml>)启用 `use_cache`。 | 可以确认旧轮次在续跑前尚有 12 题待补齐；保留的续跑日志**不能确定最初中断的唯一原因**。 | 旧归档性能只覆盖补跑的新请求，不能代表整轮 198 题速度；`eval1` 本轮 `use_cache: null`，198 条预测全部重新生成。 |
| **本轮 GPQA：两次请求超时并重试** | [本轮 GPQA 日志](<C:/Users/01260094/Desktop/eval1/evalscope-eval/qpga/20261211_072047/logs/eval_log.log>)在 09:23:26 和 09:48:00 两次记录 `Request timed out`、`Retrying`。 | 请求未在配置的 1,800 秒超时窗口内返回。日志未记录足够的服务端状态，不能仅凭客户端超时断定是 GPU 显存不足、网络还是生成本身过慢。 | 重试后 198/198 题最终完成；但 GPQA 耗时出现长尾，P99 为 4,267.82 秒。 |
| **本轮 C-Eval 与 GPQA：超长输出后未给最终选项** | C-Eval 高中数学第 9 题、GPQA 第 88 题各生成 **64,000 tokens**，两条的 `stop_reason` 均为 `max_tokens`，逐题评分的 `extracted_prediction` 均为空。 | 模型在生成上限之前没有按题目要求收束为最终答案；这是**生成长度上限与输出格式共同造成的评分失败**，不是数据集下载或沙箱故障。 | 两题分别计入各自错题；提高 `max_tokens` 可能增加耗时，不能保证自动修复，应优先检查提示、思考输出控制和最终答案格式。 |
| **本轮 HumanEval：21 题代码测试失败** | [逐题评分](<C:/Users/01260094/Desktop/eval1/evalscope-eval/humaneval/20261211_064155/reviews/Qwen3.6-35B-A3B/humaneval_openai_humaneval.jsonl>)记录 12 次断言失败、5 次缩进错误、3 次语法错误、1 次索引错误。 | 生成代码未满足断言，或提取后的 Python 代码本身不可正常运行；本轮沙箱池已成功初始化。 | 21 题按评测规则计为未通过，得到有效的 Pass@1 87.20%。需区分代码质量与代码格式问题。 |

三个数据集各有 **1 条输出到达 64,000 tokens 上限**：HumanEval 第 99 题虽达到上限，提取出的代码仍通过，因此不能把“到达上限”直接等同于“答错”。这些问题都可以在现有逐题记录中复核，不应通过修改本轮分数来消除。

## 6. 与公开成绩对比

公开成绩查阅于 2026-12-14。下表的“差值”只是两个公布百分比相减，单位为**百分点（pp）**；由于模型精度、提示模板、数据划分与生成设置未完全对齐，不能将差值解释为 GB10 Spark 或 NVFP4 量化造成的精度变化。

| 数据集 | 本次 GB10 Spark / NVFP4 | 公开参考 | 数值差值（本次－公开） | 可比性 |
| --- | ---: | ---: | ---: | --- |
| C-Eval | **90.64%**（1,220/1,346，`val`，5-shot） | **90.0%**，Qwen 官方原版 Qwen3.6-35B-A3B，[模型卡](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) | **+0.64 pp** | 同名基准；官方为原版模型，模型卡未给出足以复现本次 5-shot / `val` 口径的细节，仅作参考。 |
| GPQA-Diamond | **82.83%**（164/198，`train`，0-shot） | **84.8%**，NVIDIA 同名 NVFP4 模型，[模型卡](https://huggingface.co/nvidia/Qwen3.6-35B-A3B-NVFP4) | **−1.97 pp** | 模型量化类型与基准名称相近，但生成设置、可能的提示与评测实现不同；不能据此认定部署损失。 |
| HumanEval | **Pass@1 87.20%**（143/164，Docker 沙箱） | Qwen 与 NVIDIA 上述模型卡均未公布同模型的 HumanEval Pass@1 | — | 缺少一项能明确核对的公开同模型、同题集、同评分口径成绩。 |

Qwen 原版模型卡还给出 **GPQA 86.0%**，但表中只写“GPQA”，未在该处明确 Diamond 子集和本次 0-shot 设置，因此不把 **−3.17 pp** 当作同口径结论。NVIDIA 模型卡在其**自身评测设置**下给出 GPQA-Diamond **BF16 84.9% / NVFP4 84.8%**，两者相差 **0.1 pp**；这可以作为其量化校验结果，不能替代本机 BF16 对照实验。NVIDIA 还说明其非 SciCode 任务使用 `temperature=1.0`、`top_p=0.95`、`max_tokens=131072`，测试硬件为 **GB300**；本轮为 `temperature=0`、`max_tokens=64000`、GB10 Spark。两方没有可直接对齐的 EvalScope 请求级速度与端到端运行时间，故本报告不比较速度优劣。[Qwen 原版模型卡](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) · [NVIDIA NVFP4 模型卡](https://huggingface.co/nvidia/Qwen3.6-35B-A3B-NVFP4)

**判断：**本轮 C-Eval 与公开原版分数接近，GPQA-Diamond 比 NVIDIA NVFP4 公布值低约 2 pp；由于本轮仅测一次且评测口径不同，这只能定位后续复测重点，不能证明模型质量下降或硬件造成精度差异。若要判断 NVFP4 的实际精度损失，应在同一题集、提示、采样、答案提取和服务配置下，对本机 BF16 与 NVFP4 分别多轮评测。

整合图：[部署配置、EvalScope 结果与公开成绩对照](<C:/Users/01260094/Documents/ChatGPT/learning/qwen36-gb10-deployment-evalscope-overview-2026-12-14.png>)。

## 7. 结论与适用范围

1. 在本次固定数据集、固定种子和上述部署配置下，模型的中文跨学科答题、研究生级科学选择题、Python 代码测试分别得到 **90.64% / 82.83% / 87.20%**。
2. HumanEval 的沙箱问题在这批归档中已解决，Pass@1 可用于本次模型质量记录。GPQA 完成了全部 198 题，但超长输出、超时重试与长尾耗时值得在后续测试中单独观察。
3. 这三项为单轮质量评测。需要与其他模型或量化版本做严格比较时，应保持数据集版本、提示模板、生成上限、服务参数与评分环境一致，并进行多轮复测；不能将本报告的 `Avg Thpt` 当作 GB10 Spark 的吞吐上限。

## 8. 原始证据

| 数据集 | 结构化报告 | 配置 | 运行日志 |
| --- | --- | --- | --- |
| C-Eval | [ceval.json](<C:/Users/01260094/Desktop/eval1/evalscope-eval/ceval/20261210_092509/reports/Qwen3.6-35B-A3B/ceval.json>) | [task_config.yaml](<C:/Users/01260094/Desktop/eval1/evalscope-eval/ceval/20261210_092509/configs/task_config.yaml>) | [eval_log.log](<C:/Users/01260094/Desktop/eval1/evalscope-eval/ceval/20261210_092509/logs/eval_log.log>) |
| GPQA-Diamond（目录名 `qpga`） | [gpqa_diamond.json](<C:/Users/01260094/Desktop/eval1/evalscope-eval/qpga/20261211_072047/reports/Qwen3.6-35B-A3B/gpqa_diamond.json>) | [task_config.yaml](<C:/Users/01260094/Desktop/eval1/evalscope-eval/qpga/20261211_072047/configs/task_config.yaml>) | [eval_log.log](<C:/Users/01260094/Desktop/eval1/evalscope-eval/qpga/20261211_072047/logs/eval_log.log>) |
| HumanEval | [humaneval.json](<C:/Users/01260094/Desktop/eval1/evalscope-eval/humaneval/20261211_064155/reports/Qwen3.6-35B-A3B/humaneval.json>) | [task_config.yaml](<C:/Users/01260094/Desktop/eval1/evalscope-eval/humaneval/20261211_064155/configs/task_config.yaml>) | [控制台日志](<C:/Users/01260094/Desktop/eval1/evalscope-eval/humaneval/console-20261211-064145.log>) |

所有得分均以各自 `reports/Qwen3.6-35B-A3B/*.json` 的 `metrics` 为准；完成数与错误数交叉核对了 `execution_summary`、预测 JSONL、逐题评分 JSONL 和日志。
