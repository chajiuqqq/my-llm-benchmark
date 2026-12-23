# GB10 Spark：Qwen3.8 部署与性能测试、Qwen3.6 部署与质量评测

整理日期：2026-12-14。测试主机：`spark-b4fd`，NVIDIA GB10。本文将两种测试口径分别报告：**Qwen3.8-27B 是 vLLM 在线服务性能压测**；**Qwen3.6-35B-A3B NVFP4 是 EvalScope 答题与代码质量评测**。两组负载、模型和指标不同，本文不把它们的 tok/s 或百分比分数直接相减。

## 1. 结果摘要

| 模型与测试 | 结果 | 运行情况 | 说明 |
| --- | --- | --- | --- |
| Qwen3.8-27B：短请求并发扩展 | C1 至 C32，总输出吞吐 **11.28 → 195.13 tok/s** | 6 组 × 50 请求，**300/300** 成功 | 平均请求延迟 **22.70 → 33.60 s**；并发增加提高总吞吐，也增加单请求等待。 |
| Qwen3.8-27B：输入长度矩阵 | 最高 **67.58 tok/s**（1K/C8）；15K/C8 为 **46.02 tok/s** | 20 组 × 20 请求，**400/400** 成功 | 15K 各组受 16K 上下文上限约束，实际平均输出 **971.55** 而非 1024 tokens。 |
| Qwen3.8-27B：长文本排队测试 | **60.99 tok/s**；500/500 成功 | **139.91 分钟**，9K 输入 / 1K 输出 / C8 | `request-rate=inf`，500 请求排队处理；不等于恒定到达速率的 140 分钟稳态负载。 |
| Qwen3.6-35B-A3B NVFP4：EvalScope | C-Eval **90.64%**；GPQA-Diamond **82.83%**；HumanEval **Pass@1 87.20%** | 1,346 / 198 / 164 题均完成 | 单轮质量评测；HumanEval 本轮 8 个沙箱正常运行。 |

## 2. 部署、checkpoint 与软件环境

以下按**测试归档**、**2026-12-14 事后快照**和**待补字段**区分。`Qwen3`、`Qwen3.6-35B-A3B` 是 API 服务名，不是 checkpoint 修订号。`latest` 是浮动镜像标签；Docker 的镜像 `Id` 与镜像仓库 `RepoDigest` 也不是同一字段。

| 项目 | Qwen3.8-27B 性能测试 | Qwen3.6-35B-A3B NVFP4 质量评测 |
| --- | --- | --- |
| checkpoint | 宿主机挂载目录 `/opt/models/Qwen3.8-27B`，容器内 `/models/Qwen3`；**仓库地址、commit/revision 待补** | 先前部署命令中的宿主机目录 `/opt/models/Qwen3.6-35B-A3B-NVFP4`，容器内 `/model/Qwen3.6`；**仓库 revision 待补** |
| 模型身份依据 | 挂载目录名、用户记录；启动日志解析架构为 `Qwen3_5ForConditionalGeneration`，API 服务名 `Qwen3`。归档没有 checkpoint `config.json` 或权重哈希。 | 用户部署记录及启动配置归档；API 服务名 `Qwen3.6-35B-A3B`，启动日志记录 NVFP4 的 `modelopt_mixed` / Marlin。 |
| 容器与镜像 | 后期测试容器 `leaf-qwen3.8`（ID `fac6f412c9de`），`vllm/vllm-openai:latest`；该容器的 `docker inspect .Image` 为 `sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`。更早的同名容器 ID `533de47be9e5` 已被删除，镜像 ID 未核实。 | 测试容器 `leaf-qwen3.6`（ID `0f8b3ac77a11`），`vllm/vllm-openai:latest`；`docker inspect .Image` 为同一 `sha256:32e2f3115d88f8ffb6500dfa5f0cf3d1e6b8ee1d8495edd3f7137c32b680042e`。 |
| 推理引擎 | vLLM **0.34.0**，V1 引擎 | vLLM **0.34.0**，V1 引擎 |
| 量化 / 计算 | 启动日志为 `compressed-tensors`，分别选用 FP8 与 NVFP4 算子；主计算 `bfloat16`，KV 为 `float8_e4m3fn`。**不可仅凭日志给整个 checkpoint 贴单一量化类型标签**。 | NVFP4 权重量化，日志记录 `modelopt_mixed` 与 Marlin；主计算 `bfloat16`。 |
| CUDA / 驱动 | 12-14 主机快照：驱动 **580.178.04**、`nvidia-smi` **CUDA Version 13.0**；当前 `latest` 镜像环境变量 `CUDA_VERSION=13.0.2`、`NV_CUDA_CUDART_VERSION=13.0.96-1`。**12-07 至 12-08 当天版本未单独留证**。 | 同一 `spark-b4fd` 主机的 12-14 快照见左列；**12-10 至 12-11 当天版本未单独留证**，`eval1` 归档未保存容器内 `torch.version.cuda`。 |
| 服务端口 | 容器 `8000`，宿主机 `8000:8000` | 容器 `8000`，宿主机 `127.0.0.1:48170` |

Qwen3.8 的**后期部署命令**可在终端归档中核实，关键参数为：`TP=1`、`gpu_memory_utilization=0.8`、`max_model_len=16384`、`max_num_seqs=64`、关闭前缀缓存。日志记录 `enable_chunked_prefill=True`、`speculative_config=None`。启动预算为设备总内存 **121.69 GiB**、实例预算 **97.35 GiB**、模型加载 **21.22 GiB**、KV 池 **69.53 GiB**；这属于启动时的规划容量，不是压测期间实时使用量。用户补充说明：后期容器是在前一个 Qwen3.8 测试容器的基础上**更改了两个启动参数**后重建；旧命令及两项参数的前后值尚待补充。终端归档确认同名容器曾重启、重建，因此 27 组结果并非全部来自同一配置和进程生命周期。

补充环境快照：[12-14 `nvidia-smi` 截图](evidence/nvidia-smi-2026-12-14.png)、[12-14 `docker image inspect` 原文](evidence/docker-image-inspect-2026-12-14.txt)、[测试容器 `Image` 字段记录](evidence/test-container-image-ids-2026-12-14.txt)。后者确认**现存的两个测试容器**均引用上述镜像 Id；`RepoDigests` 仍为**空数组**，不能把镜像 Id 填作仓库 digest。镜像构建元数据标记 `vllm/vllm-openai:v0.34.0`，构建提交为 `62d4bc3c7e33b1b6c906e233e6af2d3506c482ca`。更早且已删除的 3.8 旧容器无法再做 `docker inspect`；12-14 主机/驱动快照也不能单独证明测试期间未变更驱动。

Qwen3.6 的启动配置归档记录：`TP=1`、`PP=1`、`gpu_memory_utilization=0.6`、`max_model_len=262144`、`max_num_seqs=64`、`max_num_batched_tokens=8192`、关闭前缀缓存、MTP 推测解码 3 tokens、CUDA Graph 捕获上限 256。设备 121.69 GiB，实例预算 **73.01 GiB**，模型加载 **21.89 GiB**，最终 KV 池 **42.90 GiB**。原始启动日志先前曾被分析，但**未随本次 `eval1` 文件夹保留**；这些启动值应以随附配置图和既有报告为归档证据，不当作新采集数据。[Qwen3.8 图](assets/Qwen3.8-GB10-performance.png) · [Qwen3.6 图](assets/Qwen3.6-GB10-evalscope.png)

## 3. 测试开始、结束时间与方法

Spark 终端归档明确显示主机时间为 **UTC**。以下保留原始时间；北京时间需加 8 小时。Qwen3.8 JSON 的 `date` 与终端中的压测结束时间相符，首组开始时间按该标记减去 `duration` 回推，属于**约值**。

| 测试 | 开始（UTC） | 结束（UTC） | 有效执行时长 |
| --- | --- | --- | --- |
| Qwen3.8 归档中的全部 27 组 | 2026-12-07 **约 03:11:14** | 2026-12-08 **09:05:27** | 跨越约 29 小时 54 分，**包含间隔、重启，不是持续压测时长**。 |
| Qwen3.8 长文本 500 请求单组 | 2026-12-08 **约 04:28:32** | 2026-12-08 **06:48:27** | **8,394.53 秒 / 139.91 分钟**。 |
| Qwen3.6 C-Eval | 2026-12-10 **09:25:09** | 2026-12-10 **11:37:24** | **2 小时 12 分 15 秒**。 |
| Qwen3.6 HumanEval | 2026-12-11 **06:41:55** | 2026-12-11 **07:08:25** | **26 分 30 秒**。 |
| Qwen3.6 GPQA-Diamond | 2026-12-11 **07:20:47** | 2026-12-11 **10:07:26** | **2 小时 46 分 39 秒**。 |

Qwen3.8 使用容器内 `vllm bench serve`、`openai-chat`、`/v1/chat/completions`、随机合成输入、`seed=0`、`request-rate=inf`、`enable_thinking=true`、`save-detailed`。客户端**没有显式设置 `--temperature`**；终端显示该版 bench 已不默认设为 0，而由服务端决定。输出上限由矩阵设置，`ignore_eos=False`。下表“输出吞吐”均为 **整组实际输出 tokens ÷ 整组 duration**，不是单用户稳定生成速度。

Qwen3.6 使用宿主机虚拟环境内的 **EvalScope 1.15.1**，通过 OpenAI API 测试；三组均为 `seed=42`、`eval_batch_size=8`、`temperature=0`、`max_tokens=64000`、超时 1,800 秒、`repeats=1`、`use_cache=null`。C-Eval 为 5-shot，GPQA-Diamond 与 HumanEval 为 0-shot。这里的 8 是评测器请求批次设置，不是 vLLM 的 `max_num_seqs`。

## 4. Qwen3.8：在线性能测试矩阵

矩阵内的 `C` 是 `--max-concurrency` 上限；`I/O` 是**实际平均输入/输出 tokens**，而文件名中的 77、1K、15K 是目标值。TTFT 为首 token 延迟，ITL 为相邻 token 间隔，E2E 为单请求全程延迟。详细 P95 与请求吞吐见[逐组 CSV](data/qwen38-bench-matrix.csv)。

### 4.1 短请求：输入目标 77 / 输出目标 256

每组 50 请求，全部成功；实际平均输入 **129.4** tokens、输出 **256** tokens。输入与文件名的 77 不同，主要来自 Chat 模板等服务端计量开销，比较时以实际 token 数为准。

| 并发上限 | 成功/总数 | 时长 s | 总输出 tok/s | 总输出÷并发 tok/s | 平均 TTFT ms | P95 TTFT ms | 平均 ITL ms | 平均 E2E s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 50/50 | 1,135.1 | 11.28 | 11.28 | 302 | 308 | 87.8 | 22.70 |
| 2 | 50/50 | 579.6 | 22.08 | 11.04 | 313 | 320 | 89.7 | 23.18 |
| 4 | 50/50 | 311.8 | 41.05 | 10.26 | 369 | 383 | 92.7 | 24.01 |
| 8 | 50/50 | 173.9 | 73.62 | 9.20 | 422 | 474 | 96.8 | 25.10 |
| 16 | 50/50 | 108.8 | 117.60 | 7.35 | 823 | 1,047 | 108.4 | 28.47 |
| 32 | 50/50 | 65.6 | 195.13 | 6.10 | 1,152 | 1,556 | 127.2 | 33.60 |

“总输出÷并发”只是**预算化的平均份额**，不等同于实测单请求 decode 速度；最后一批可能不满并发。C1→C32 总输出吞吐提高 **17.30 倍**，但平均 TTFT 提高约 **3.82 倍**，每并发平均份额下降约 **45.9%**。这说明吞吐提升伴随交互延迟代价。

### 4.2 输入长度：输出目标 1,024

每格 20 请求，20 格共 **400/400** 成功。表中 TTFT 是均值，输出长度为实际均值；`*` 表示输出受到上下文上限影响，见第 7 节。

| 目标输入 | 并发 | 成功/总数 | 实际输入 / 输出 tokens | 时长 s | 总输出 tok/s | 平均 TTFT s | 平均 ITL ms | 平均 E2E s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K | 1 | 20/20 | 1,076.5 / 1,024 | 1,812.4 | 11.30 | 0.50 | 88.1 | 90.62 |
| 1K | 2 | 20/20 | 1,076.5 / 1,024 | 905.6 | 22.61 | 0.55 | 88.0 | 90.56 |
| 1K | 4 | 20/20 | 1,076.5 / 1,024 | 472.7 | 43.33 | 0.92 | 91.5 | 94.51 |
| 1K | 8 | 20/20 | 1,076.5 / 1,024 | 303.0 | **67.58** | 1.66 | 98.3 | 102.20 |
| 2K | 1 | 20/20 | 2,100.4 / 1,024 | 1,807.2 | 11.33 | 0.86 | 87.5 | 90.36 |
| 2K | 2 | 20/20 | 2,100.4 / 1,024 | 916.4 | 22.35 | 1.38 | 88.2 | 91.64 |
| 2K | 4 | 20/20 | 2,100.4 / 1,024 | 482.5 | 42.45 | 2.09 | 92.3 | 96.47 |
| 2K | 8 | 20/20 | 2,100.4 / 1,024 | 314.3 | 65.15 | 2.84 | 101.3 | 106.44 |
| 4K | 1 | 20/20 | 4,148.4 / 1,024 | 1,799.0 | 11.38 | 1.44 | 86.5 | 89.95 |
| 4K | 2 | 20/20 | 4,148.4 / 1,024 | 936.3 | 21.87 | 2.44 | 89.1 | 93.62 |
| 4K | 4 | 20/20 | 4,148.4 / 1,024 | 501.2 | 40.87 | 3.10 | 94.9 | 100.18 |
| 4K | 8 | 20/20 | 4,148.4 / 1,024 | 332.6 | 61.57 | 4.55 | 106.5 | 113.53 |
| 7K | 1 | 20/20 | 7,220.4 / **971.55*** | 1,736.2 | 11.19 | 2.41 | 87.0 | 86.81 |
| 7K | 2 | 20/20 | 7,220.4 / **971.55*** | 916.3 | 21.21 | 3.15 | 91.2 | 91.62 |
| 7K | 4 | 20/20 | 7,220.4 / 1,024 | 534.7 | 38.30 | 4.13 | 100.4 | 106.84 |
| 7K | 8 | 20/20 | 7,220.4 / 1,024 | 358.6 | 57.11 | 6.97 | 114.2 | 123.75 |
| 15K | 1 | 20/20 | 15,412.5 / **971.55*** | 1,842.3 | 10.55 | 5.65 | 89.1 | 92.11 |
| 15K | 2 | 20/20 | 15,412.5 / **971.55*** | 1,008.6 | 19.26 | 6.37 | 97.3 | 100.83 |
| 15K | 4 | 20/20 | 15,412.5 / **971.55*** | 589.3 | 32.97 | 8.51 | 112.5 | 117.67 |
| 15K | 8 | 20/20 | 15,412.5 / **971.55*** | 422.2 | 46.02 | 14.92 | 138.6 | 149.40 |

在未被截短的 C8 组中，实际输入约 1K→7K 时总输出吞吐 **67.58→57.11 tok/s**，平均 TTFT **1.66→6.97 s**。15K/C8 的 TTFT 进一步到 **14.92 s**，但其输出长度已变化，吞吐差异包含输出截短影响，不宜当作纯输入长度效应。

### 4.3 长文本 500 请求排队测试

归档文件名 `qwen38-9k-1k-c8.json`；实际平均输入 **9,268.42**、输出 **1,024** tokens。**500/500** 成功，0 最终 API 失败；总输出 **512,000** tokens，时长 **8,394.53 s（139.91 分）**，总输出吞吐 **60.99 tok/s**，请求吞吐 **0.0596 req/s**。平均 TTFT **4.60 s**、P95 **4.78 s**；平均 ITL **126.01 ms**；平均 E2E **133.52 s**、P95 **133.78 s**。TTFT 最大 **25.43 s**，是启动阶段的局部峰值，不能用全程平均掩盖。按请求顺序每 125 条计算，平均 E2E 分别 **134.27 / 133.71 / 133.57 / 132.52 s**，后段未观察到持续抬高。

测试采用 `request-rate=inf` 和 C8，上游一次性投放 500 条请求。客户端排队时间平均约 **68.65 分**、最大约 **138.19 分**；单请求 E2E 指进入执行后的服务响应耗时，**不含全部客户端排队等待**。因此本组能说明该批次在约 140 分钟内完成且没有最终失败，不能证明持续以固定请求速率接入时的服务能力。

## 5. Qwen3.6：EvalScope 质量测试矩阵

| 数据集与划分 | 提示与评分 | 正确 / 总数 | 得分 | UTC 开始—结束 | 总用时 | 平均请求耗时 | EvalScope `Avg Thpt` |
| --- | --- | ---: | ---: | --- | --- | ---: | ---: |
| C-Eval `val`，52 学科 | 5-shot，选择题 | **1,220 / 1,346** | **90.64%** | 12-10 09:25:09—11:37:24 | 2:12:15 | 46.60 s | 42.98 tok/s |
| GPQA-Diamond `train` | 0-shot，选择题 | **164 / 198** | **82.83%** | 12-11 07:20:47—10:07:26 | 2:46:39 | 360.55 s | 23.33 tok/s |
| HumanEval `test` | 0-shot，Docker 执行，Pass@1 | **143 / 164** | **87.20%** | 12-11 06:41:55—07:08:25 | 0:26:30 | 62.65 s | 47.10 tok/s |

C-Eval 四类正确率为人文 **92.61%**、社会科学 **91.64%**、理工 **91.40%**、其他 **87.76%**；电气工程 25/37、离散数学 11/16 相对较低。GPQA-Diamond 的 198 条预测和评分齐全，34 道错题中有 1 题到达 64,000 输出上限仍未给出规定格式的最终选项；两次请求超时均重试成功。HumanEval 的 164 题均完成沙箱评分，未通过的 21 题包含断言失败 12、缩进错误 5、语法错误 3、索引错误 1。本轮 8 个 Docker 沙箱正常初始化。

`Avg Thpt` 是 EvalScope 的**请求级输出速率统计**，不是 vLLM bench 的**整组聚合输出吞吐**；两者不能直接比较。三项为不同任务、单轮测试，不能合成一个“模型总分”。

## 6. 综合观察与适用范围

1. Qwen3.8 的并发扩展有效：短请求 C1→C32 的整组总输出吞吐从 11.28 提至 195.13 tok/s；代价是平均 TTFT 和 E2E 延迟增加。报告应同时呈现吞吐与延迟，不能只用最高吞吐代表单用户体验。
2. Qwen3.8 长输入的首 token 等待明显增加。C8 下 1K→15K 的 TTFT 从 1.66 增至 14.92 s；其中 15K 输出受上下文上限截短，应与 1K～7K 分开解释。
3. Qwen3.8 的 27 份已保存 JSON 合计 **1,200/1,200** 成功；终端归档中另有**一次未纳入矩阵的 16K 输入 + 1K 输出试跑，0/20 成功**。不能把“所有尝试零失败”写进摘要。
4. Qwen3.6 在固定数据集上获得 C-Eval 90.64%、GPQA-Diamond 82.83%、HumanEval 87.20%。这记录的是本次 NVFP4 部署的质量结果，不能从 Qwen3.8 的性能矩阵推导两模型的质量或速度高低。
5. 两套数据均缺少多轮同负载复测；本报告提供已发生测试的观察结果，不给出跨模型优劣排名或硬件峰值吞吐结论。

## 7. 问题、原因与经验

| 阶段 | 现象 | 能确认的原因与处理 |
| --- | --- | --- |
| Qwen3.8 16K + 1K 试跑 | 终端记录 20 条 `Bad Request`，0/20 成功，未进入有效矩阵。 | 目标输入已达 `max_model_len=16384`，加上 Chat 模板和 1K 输出预算超出上下文。改用 15K 输入后成功，但实际输出仍被限制为约 971.55 tokens。 |
| Qwen3.8 7K/C1、7K/C2 | 实际平均输入 **7,220.45**、输出 **971.55**，两者恰为 **8,192**；7K/C4、C8 后来输出 1,024。 | 强烈提示前两组运行时存在 **8,192 token 上下文约束**；对应旧实例的启动日志未保留，故这是数据推断而非已核实部署值。前两组与后两组不宜视作完全相同配置。 |
| Qwen3.8 15K 全部并发组 | 实际平均输入 **15,412.45**、输出 **971.55**，和为 **16,384**。 | 与已记录的 `max_model_len=16384` 完全一致，输出受上下文限制；15K 行不能按“输出完整 1K”解释。 |
| Qwen3.8 测试期间更改配置、重建容器 | 终端记录容器停止、启动、删除后重建；旧容器 ID `533de47be9e5`，后期容器 ID `fac6f412c9de`；用户说明更改了两个启动参数。 | 两份留存启动日志（12-07 10:09、12-08 07:37）均显示 16K 上下文；更早 7K/C1、C2 的输入输出和恰为 8K，提示早期配置不同。两项改动的完整前后值待旧命令核实；不能把全部 27 组视为严格同配置。 |
| Qwen3.8 生成参数 | bench 日志提示未自动设置 `temperature=0`。 | 本次按服务端默认采样运行。后续如需严格复测，应在客户端显式指定采样参数并保存完整命令。 |
| Qwen3.8 SSH 连接 | MobaXterm 记录 `Connection reset by peer`，之后重新登录。 | 这是终端连接异常；现有已保存 JSON 不显示相应最终 API 失败，不能据此认定服务中断。后续长压测宜用 `nohup` / `tmux` 并保留退出码。 |
| Qwen3.6 旧轮次 HumanEval | Docker Hub 拉取 `python:3.11-slim` 超时，沙箱池未建成。 | 旧 0% 为环境故障，**不纳入本报告成绩**；`eval1` 新轮次 8 个沙箱正常初始化，143/164 有效。 |
| Qwen3.6 旧轮次 GPQA | 曾用缓存续跑，旧日志显示 186 条缓存、12 条待跑。 | 旧性能只覆盖补跑请求，**不纳入本报告**；`eval1` 为 `use_cache=null` 的 198 题新运行。 |
| Qwen3.6 本轮 GPQA | 两次客户端超时后重试；1 题达到 64K 输出上限未生成最终选项。 | 全部 198 题最终完成，但有长尾耗时与答案格式风险；仅凭客户端日志无法确定超时的唯一服务端原因。 |
| Qwen3.6 本轮 C-Eval / HumanEval | C-Eval 1 题到达 64K 上限仍无最终选项；HumanEval 21 题代码测试未通过。 | 前者计错，后者按沙箱结果计错；HumanEval 的失败不是本轮沙箱启动故障。 |

## 8. 附录：命令、证据与待补信息

### 8.1 Qwen3.8 已记录的部署命令

此命令来自 `MobaXterm_spark-b4fd.localleaf_20261208_154040.txt`，对应 12-08 重新创建的容器；更早测试实例的完整启动命令及用户提到的两个参数改动前后值尚待补充。

```bash
docker run -d --name leaf-qwen3.8 --restart unless-stopped \
  --gpus all \
  -v /opt/models/Qwen3.8-27B:/models/Qwen3:ro \
  -v /home/leaf/.cache/huggingface:/root/.cache/huggingface \
  -p 8000:8000 --ipc=host \
  vllm/vllm-openai:latest \
  --model /models/Qwen3 \
  --tokenizer /models/Qwen3 \
  --served-model-name Qwen3 \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization 0.8 \
  --max-model-len 16384 \
  --max-num-seqs 64 \
  --disable-prefix-caching
```

Qwen3.8 的一组短请求命令与命名规则如下。输入长度、输出长度、并发、请求数按矩阵逐格更换，结果文件名形如 `qwen38-77-256-c1.json`。

```bash
docker exec leaf-qwen3.8 vllm bench serve \
  --backend openai-chat \
  --base-url http://localhost:8000 \
  --endpoint /v1/chat/completions \
  --model Qwen3 --tokenizer /models/Qwen3 \
  --dataset-name random --seed 0 --num-prompts 50 \
  --random-input-len 77 --random-output-len 256 \
  --request-rate inf --max-concurrency 1 \
  --extra-body '{"chat_template_kwargs":{"enable_thinking":true}}' \
  --percentile-metrics ttft,itl,e2el --metric-percentiles 50,95 \
  --save-result --save-detailed \
  --result-dir /tmp/bench-results/short-request-think \
  --result-filename qwen38-77-256-c1.json
```

### 8.2 Qwen3.6 复测命令口径

以下是依据保存的 EvalScope 配置整理的调用模板。原始执行命令的终端历史未随 `eval1` 归档；详细三套后台命令见[过程笔记](appendix/qwen36-evalscope-过程笔记.md)。

```bash
/home/leaf/evalscope-venv/bin/evalscope eval \
  --model Qwen3.6-35B-A3B --eval-type openai_api \
  --api-url http://127.0.0.1:48170/v1 --api-key EMPTY \
  --dataset-hub modelscope --datasets ceval \
  --seed 42 --eval-batch-size 8 \
  --generation-config '{"temperature":0,"max_tokens":64000,"timeout":1800}' \
  --work-dir /home/leaf/evalscope-eval/ceval
```

把 `ceval` 和工作目录分别替换成 `gpqa_diamond` / `/home/leaf/evalscope-eval/qpga` 或 `humaneval` / `/home/leaf/evalscope-eval/humaneval`；HumanEval 还需要保存配置里的 Docker sandbox 参数。建议按保存的完整任务配置复测，不只复制上面模板。

### 8.3 原始文件与附带材料

| 材料 | 原始本地位置或本包文件 |
| --- | --- |
| Qwen3.8 27 组 JSON | `C:\Users\01260094\Desktop\vllm-bench\vllm-bench\bench-results\{short-request-think,diff-input,stability}` |
| Qwen3.8 启动与故障终端记录 | `C:\Users\01260094\Desktop\vllm-bench\startup-2026-12-08-0741.log`；`MobaXterm_spark-b4fd.localleaf_20261208_154040.txt` |
| 两个测试容器的实际镜像 Id | [容器 `docker inspect` 记录](evidence/test-container-image-ids-2026-12-14.txt) |
| Qwen3.8 矩阵 CSV 与生成脚本 | [CSV](data/qwen38-bench-matrix.csv)；[Python 脚本](scripts/analyze_qwen38_submission.py) |
| Qwen3.6 三项结构化报告 | `C:\Users\01260094\Desktop\eval1\evalscope-eval\ceval\20261210_092509`；`qpga\20261211_072047`；`humaneval\20261211_064155` |
| Qwen3.6 既有详细报告与过程笔记 | [详细报告](appendix/qwen36-evalscope-详细报告.md)；[过程笔记](appendix/qwen36-evalscope-过程笔记.md) |
| 图示 | [Qwen3.8 性能图](assets/Qwen3.8-GB10-performance.png)；[Qwen3.6 配置和成绩图](assets/Qwen3.6-GB10-evalscope.png) |
