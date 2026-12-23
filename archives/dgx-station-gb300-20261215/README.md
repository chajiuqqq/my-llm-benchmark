# DGX Station 单机推理实测

截至 2026-12-15，单张 GB300，TP1 / PP1，vLLM 0.34.0。三款模型使用 NVFP4 版本。设备报告 256,703 MiB，约 250.7 GiB。权重文件大小用来说明部署条件，实际显存还要容纳运行时和 KV 缓存。

## 测试矩阵

**SLA 最高并发**取 GB300 各输入长度下每路平均输出 ≥ 20 tok/s 且所有轮次均通过校验的最高实测档位，括号内为该档每路平均 tok/s。各场景的测试上限不同，达标档位不代表硬件极限。

| 模型名称 | 选型依据 | 对比硬件 | 关键结论 |
| --- | --- | --- | --- |
| Qwen3.6-35B-A3B NVFP4 | **单卡性能基线**。模型加载占 21.89 GiB，三种硬件都能单卡部署，适合在相同配置下比较吞吐。 | 1 × RTX PRO 6000、1 × Spark GB10 | **SLA 最高并发（MTP=3）**　短输入 128 并发（105.56），4K 32 并发（226.50），32K 128 并发（48.93）。4K 仅测至 32 并发。GB300 在 4K 下单用户达到 **630.23 tok/s**。32 并发整机达到 **7,335.15 tok/s**，分别为 PRO 6000 和 Spark 的 2.17 倍和 16.57 倍。 |
| DeepSeek-V4-Flash-0731 NVFP4 | **大模型权重全驻 HBM**。163.49 GiB 权重全部放入 GB300 显存，无需主机卸载。服务就绪时整卡已用 232.07 GiB。 | 2 × RTX PRO 6000 | **SLA 最高并发（MTP=3）**　短输入 256 并发（44.31），4K 24 并发（92.84），32K 2 并发（219.50）。短输入时，GB300 在 256 并发下整机达到 **10,604.99 tok/s**（单轮）。单并发扫描中，最高有效整机吞吐为 MTP=4 的 305.91 tok/s。 |
| DeepSeek-V4.1-Flash NVFP4 | **权重超出单卡 HBM 容量**。399.52 GiB 权重需部分卸载到主机内存，启用 UVA 和 Engram 卸载。 | 6 × RTX PRO 6000、8 × RTX PRO 5000。另有 4 × RTX PRO 6000 记录待核验。 | **SLA 最高并发（MTP=2）**　短输入 8 并发（25.11），4K 和 32K 未测。短输入、输出上限 8,192 tokens 时，**MTP=2** 在同条件的 1、8、24 并发下整机吞吐均最高。单用户 **93.55 tok/s**，24 并发整机 **307.38 tok/s**。 |

两款 DeepSeek 分别用于观察权重全驻 HBM 和部分卸载到主机内存时的推理表现。模型结构和测试负载也有差异，不能用两者的吞吐差值估算卸载开销。

![DGX Station 三款模型的显存放置与吞吐对照](card.png)

[高清图](card.png) · [网页版](card.html) · [逐档测量和部署索引](measurements.md) · [结构化汇总](card.json)

表中 C 表示目标并发。除特别标明“单路”外均为稳态窗口内的整机输出 tok/s。多轮取中位数，任一轮非 ok 则整格不参与有效结果比较。† 表示未通过检查的原始读数。短输入的实际长度随模型而异。报告只复核已归档的测试。

## 单用户吞吐对照

顶部统一取 C1 的 `per_user_tps`，顺序为 ctx=0 / ctx=4K，单位为 tok/s。V4.1 的主配置 MTP 2 仅测短输入。

| GB300 实测 | ctx=0 | ctx=4K | 配置 |
|---|---:|---:|---|
| Qwen3.6 | 626.75 | 630.23 | MTP=3，五轮中位数 |
| DeepSeek-V4-Flash-0731 | 322.79 † | 326.71 † | MTP=3，256 槽，单轮 |
| DeepSeek-V4.1-Flash | 93.55 | — | MTP 2，五轮中位数 |
| DeepSeek-V4.1-Flash 对照 | 96.17 | — | MTP 3，峰值扫描三轮中位数 |
| DeepSeek-V4.1-Flash 对照 | 83.06 | 82.69 | 关闭 MTP，五轮中位数 |

DeepSeek-V4 的两项单路读数与下表的 310.14 † 均来自 256 槽扫描。两档 C1 有效并发均为 0.9，低于 0.95，仅供参考。310.14 按短输入的整机稳态窗口计算，MTP 长度扫描的 309.92 † 则来自另一次测试。DeepSeek-V4.1 的 MTP=2 仅有短输入结果，4K 单用户数据只列在关闭 MTP 的对照行。

## 最高达标并发数

图卡按每路平均吞吐 ≥ 20、50、100 tok/s 分档，均列出 ctx=0（短输入）的最高达标目标并发。第二组数据中，Qwen3.6 和 V4 使用 4K，V4.1 使用 32K。0 表示已测档位均未达标，— 表示没有可用记录。† 表示未通过完整校验。测试止于某档时，不能据此推算设备上限。KV 容量按百万 tokens 显示，保留一位小数。

- Qwen3.6 的三款硬件均取 MTP 3，短输入用三轮 peak，4K 用五轮 full。GB300、Polaris PRO 6000 和 Spark 的 4K 最高测试档均为 32。
- V4 取 GB300 MTP 3 的 256 槽扫描和 Polaris 双卡 K5。catid 固定输入为 8K，不参与此表。
- V4.1 的 32K 档同时覆盖 GB300 关闭 MTP、J-M-Recipes v21 和 Polaris 多卡。GB300 的 MTP 2 和 MTP 3 只测短输入。MTP 2 仅测 1、8、24 并发，MTP 3 的短输入扫描输出上限为 512。J-M-Recipes v21 取同一矩阵的 output_tps_per_user_avg。Polaris 六卡短输入用三轮 peak，八卡用 oneshot-off。具体读数见 [逐档记录](measurements.md)。

## 显存分布与可用 KV

分布条按 [NVIDIA DGX Station 规格上限](external/nvidia-dgx-station-overview.html) 的 252 GB HBM 与 496 GB LPDDR5X 划分，虚线为两者边界。本机未记录主机内存总容量。HBM 内各段按实测可见容量归一化，主机侧仅按规格上限标出已知 Engram 占用（GiB 换算为 GB），斜纹表示用量未知。

取各轮 gpu-memory.log 首次服务就绪的整卡快照，容量 256,703 MiB。模型加载量与 KV 预算来自 server.log。其他占用按已用显存减去两者估算，包含驱动、运行时等。KV 容量经 deployment.json 核对，表示启动时引擎可容纳的 token 数，运行时空余量随请求变化。

| 部署 | 已用 GiB | 模型加载 | KV 预算 | 其他 | 空闲 | KV tokens |
|---|---:|---:|---:|---:|---:|---:|
| [Qwen3.6 · MTP 3](sources/logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261208/deployment.md) | 241.96 | 21.89 | 200.52 | 19.55 | 8.72 | 17,068,925 |
| [V4 · MTP 3 · 短输入](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/deployment-peak-ctx0.md) | 232.07 | 164.06 | 56.40 | 11.61 | 18.62 | 5,191,706 |
| [V4.1 · MTP 2](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/deployment.md) | 244.29 | 未单列 | 68.46 | 175.83（含模型） | 6.40 | 31,146,007 |
| [V4.1 · MTP 3](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark3-20261214/deployment-peak.md) | 240.16 | 159.80 | 62.27 | 18.09 | 10.52 | 30,042,453 |
| [V4.1 · 关闭 MTP](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/full-20261205/deployment.md) | 244.35 | 152.37 | 75.15 | 16.83 | 6.33 | 34,064,260 |

各显存分项单位为 GiB。主机内存仅统计权重卸载相关信息。V4.1 MTP 2 的服务日志未保留加载明细，取该配置就绪快照及 deployment.json 中的 KV 预算，模型及其他占用合并列示。Engram 已配置卸载，未记录实际占用。MTP 3 和关闭 MTP 时的两张 Engram 表共占 97.28 GiB 锁页内存，UVA 140 GB 为配置值，未测整机 RAM 总用量。

## SLA 最高实测并发

V4.1 顶部展示 MTP 2 的短输入达标档，4K 和 32K 仅有关闭 MTP 的对照数据。图上方按每路平均输出至少 20 tok/s 筛选最高实测目标并发。带 † 的档位存在排队，仅供观察，不能当作已验证容量。下表单列所有轮次均通过检查的最高达标并发。括号内为该档单路速度，单位 tok/s。此处不设首字延迟门槛。

| GB300 配置 | 4K | 32K |
|---|---:|---:|
| Qwen3.6，MTP=3 | 32并发（226.50） | 128并发（48.93） |
| DeepSeek-V4，MTP=3 | 24并发（92.84） | 2并发（219.50） |
| DeepSeek-V4.1，关闭 MTP | 8并发（23.86） | 8并发（23.54） |

Qwen3.6 的 4K 全量测试止于 32并发，32K 另有[三轮并发阶梯](sources/logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261208/results/summary.md)测到 128并发，两档都未触及速度门槛。DeepSeek-V4 仅看速度时，4K 的 256并发每路 21.06 tok/s，32K 的 32并发每路 24.46 tok/s。两者实际平均并发为 250.9、31.2，均有排队。DeepSeek-V4.1 的下一档 16并发 在 4K、32K 分别为 15.70、15.75 tok/s，均低于门槛。

## 1. Qwen3.6-35B-A3B NVFP4 · 权重常驻 HBM

同为单卡、MTP=3、前缀缓存关闭、输出上限 8,192，取 full 五轮中位数。4K 输入下，GB300 的单路速度是 PRO 6000 的 1.91 倍、Spark 的 6.26 倍。C32 整机分别为 2.17 倍、16.57 倍。

| 硬件 | C1 单路 | C1 整机 | C8 整机 | C16 整机 | C32 整机 |
|---|---:|---:|---:|---:|---:|
| GB300 | 630.23 | 622.52 | 3,080.30 | 4,619.08 | 7,335.15 |
| RTX PRO 6000 | 330.03 | 328.03 | 1,585.02 | 2,354.85 | 3,387.02 |
| Spark GB10 | 100.70 | 99.47 | 319.07 | 400.06 | 442.73 |

单路按首末 token 间的生成时间计算，与整机稳态窗口的统计区间不同。GB300 的 C1 整机在短输入、32K 和最长档（247K）分别为 624.94、586.71、401.55。128K 的 C1 有无效轮次，未插值。详见[三方原始提取](sources/reports/qwen3.6-35b-a3b-hardware-comparison-20261206/three-way-extract.md)。

## 2. DeepSeek-V4-Flash-0731 NVFP4 · 163.49 GiB 常驻 HBM

无需 UVA 卸载。短输入 144 tokens，输出上限 512，关闭前缀缓存。12 月 14 日每档三轮，15 日扩展扫描每档一轮。

| C1 草稿长度 | 关闭 | 1 | 2 | 3 | 4 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| 12 月 14 日 | 176.94 | 245.63 | 294.85 † | 308.77 † | — | — |
| 12 月 15 日 | — | — | 295.17 | 309.92 † | 305.91 | 291.88 |

两次扫描的原始最高读数均出现在 MTP=3，但对应单并发有效负载低至 0.9，未达 95% 门槛。**有效 C1 中最高为 MTP=4 的 305.91**，仅一轮。原测试选择 MTP=3 扫并发，建议以相同槽位复测 3 和 4。

### MTP=3 的并发与上下文扫描

64 槽试跑中，C24 有效值 2,460.71，C64 读数 4,235.80 †。扩大到 256 槽后得到下表。各档一轮，列出每个输入下最大的有效结果，以及未过滤时的最高读数。两列相差大时，不能把有效档位上限解释为机器容量。

| 输入 | 最高有效档 | 有效吞吐 | 扫描最高档 | 原始吞吐 |
|---|---:|---:|---:|---:|
| 短输入 | C256 | 10,604.99 | C256 | 10,604.99 |
| 1K | C192 | 8,425.52 | C256 | 10,056.37 † |
| 4K | C24 | 2,080.42 | C256 | 4,945.10 † |
| 8K | C4 | 694.68 | C192 | 2,904.71 † |
| 32K | C2 | 335.82 | C64 | 763.17 † |

短输入 C256 较 C192 仍提升 14.7%，单路实测 44.31 tok/s，尚未测到饱和。4K C24 单路 92.84 tok/s。8K、32K 的高并发出现容量受限或预热超时。完整记录覆盖短输入至 32K，未找到 128K、256K 的 full 套件。详见[原始轮次说明](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/README.md)。

### 与 2 × RTX PRO 6000 对照

| 短输入 | C1 | C2 | C4 | C8 |
|---|---:|---:|---:|---:|
| GB300 NVFP4，MTP=4 | 305.91 | — | — | — |
| GB300 NVFP4，MTP=3，256 槽 | 310.14 † | 507.17 | 819.82 | 无效 |
| 2 × PRO 6000，TP2，DSpark K5 | 182.1 | 270.6 | 396.1 | 598.3 |

[PRO 6000 v10](sources/logging/pro6000-deepseek-v4-flash-vllm-tp2-pp1/v10/README.md) 用 KK 镜像、8 槽、前缀缓存开启，按原报告分别取 6、5、5、4 个有效样本。GB300 归档把对端称为 FP8，[v10 部署](sources/logging/pro6000-deepseek-v4-flash-vllm-tp2-pp1/v10/deployment.md)未独立确认权重精度。仅作部署方案对照。

## 3. DeepSeek-V4.1-Flash NVFP4 · 399.52 GiB 需要主机内存

[部署记录](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/full-20261205/deployment.md)使用 UVA，cpu-offload-gb 设为 140，另有两张 MXFP4 Engram 表各占 48.64 GiB 主机锁页内存。140 是配置值，不等于实测进程占用。

### MTP 2 主配置 · 短输入 91 tokens

[部署记录](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/deployment.md)及[五轮样本](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/results-mtp2/samples.csv)显示，1、8、24 并发每路分别为 93.55、25.11、13.84 tok/s。按每路至少 20、50、100 tok/s 筛选，最高实测达标档为 8、1、0。未测中间档和长输入，无法确定并发极限。

### MTP 3 对照 · 短输入 91 tokens

MTP 3 对照取[峰值扫描](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark3-20261214/results-peak/samples.csv)三轮中位数。1、8、24 并发整机吞吐为 91.78、184.28、291.17 tok/s。12 并发每路 20.28 tok/s，16 并发每路 17.18 tok/s。MTP 3 关闭前缀缓存，输出上限 512。MTP 2 只测了下表的三个并发档，两个配置都没有长上下文扫描，不能确定跨负载最优值。

### 短输入对照 · 91 tokens，输出上限 8,192，五轮中位数

| MTP | C1 | C8 | C24 |
|---|---:|---:|---:|
| 关闭 | 82.82 | 190.25 | 286.25 |
| 2 | 93.43 | 192.74 | 307.38 |
| 4 | 81.71 | 168.05 | 267.71 |
| 6 | 69.98 | 140.73 | 224.96 |

MTP=2 是三档共同最优，分别提高 12.8%、1.3%、7.4%。C1 从 2 增至 6 时，接受长度从 1.98 增到 2.33，但步速由 47.1 降到 30.0 步/秒。MTP=3 的 perf 子轮另测三轮，关闭前缀缓存、输出上限降到 512，C1 / C8 / C24 为 88.43 / 184.23 / 294.33，单列观察。该配置的峰值阶梯中 C12 单路 20.28，C16 降到 17.18。

### 关闭 MTP 的完整上下文测试

| 输入 | C1 | C2 | C4 | C8 | C16 | C24 |
|---|---:|---:|---:|---:|---:|---:|
| 短输入 | 82.82 | 110.93 | 145.20 | 190.25 | 243.31 | 286.25 |
| 4K | 82.70 | 112.40 | 145.52 | 187.25 | 243.15 | 291.68 |
| 32K | 82.38 | 111.52 | 144.05 | 185.59 | 243.37 | 289.25 |
| 128K | 82.11 | 110.68 | 144.91 | 189.02 | 247.25 | 291.55 |
| 256K | 81.84 | 109.87 | 145.28 | 185.10 | 245.04 | 290.16 |

从短输入到 256K，8 并发每路依次为 24.41、23.86、23.54、24.09、23.59 tok/s，均超过图中 20 tok/s 的虚线。16 并发各档均低于门槛，8 和 16 之间未测。前缀缓存开启，冷预填 8K、32K 的首字延迟分别为 1.001、3.763 秒。稳态速度接近不代表长请求的等待时间相同。

30 格共 150 个样本全部通过。**MTP=2 只有短输入三档**，完整矩阵尚待补测。以上结论限于稳态解码，不代表首字延迟同样稳定。

### 多卡部署对照

- [6 × PRO 6000 FP8 三轮短输入](sources/logging/pro6000-deepseek-v4.1-flash-vllm-tp6-pp1/peak-20261204/results/summary.md) 的 1、8 并发整机分别为 197.94、590.80 tok/s，未测 24 并发。[部署记录](sources/logging/pro6000-deepseek-v4.1-flash-vllm-tp6-pp1/peak-20261204/deployment.md)对应 TP6、PP1、DSpark K7。
- 本地预览另列 [TP6 五轮测试](sources/logging/pro6000-deepseek-v4.1-flash-vllm-tp6-pp1/full-20261204/README.md)和 TP4 旧稿，均以 ‡ 提醒核查。TP6 的服务日志确认 TP6、PP1 和 FP8，五轮 CSV 与汇总相符，但同目录部署文件仍标为未执行，故站点仅展示已核对的三轮短输入。预览中 TP6 与 TP4 最长输入均为 119K。

- [8 × PRO 5000 NVFP4](sources/logging/pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1/reports/performance-oneshot-off-20261013.md) 采用 TP8、自适应 DSpark K7、oneshot 关闭和主机 Engram。短输入 C1 / C8 为 203.04 / 644.93，同档 GB300 MTP=2 为 93.43 / 192.74。两套配置的卡数、草稿策略与通信方式不同。[部署证据](sources/logging/pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1/evidence/oneshot-off/deployment.md)
- [4 × PRO 6000 FP8 旧稿](sources/reports/gb300-vs-pro6000-tp4-20261207/card-data.json)的 TP4 full 目录缺 deployment.md、deployment.json 和 gpu-memory.log。按仓库规则暂不引用其数值或倍数，其他 TP4 可行性测试不能代替本轮证据。

## 社区单卡 GB300 对照

图中蓝底行只用于对照，不参与本机 SLA、MTP 选择或本机并发统计。数值均为整机输出 tok/s。

- **V4-Flash-0731**　[catid 测试报告](sources/reference/catid-deepseek-v4-flash-0731-gb300-2026-08-20/README.md) 的固定长度测试最短输入为 8,192 tokens。取报告主表的 low 档，FP4 专家与 FP8 稠密层，强制输出 1,024 tokens。1 / 2 / 4 并发下，AR 为 151.21 / 273.82 / 500.60，DSpark 为 345.82 / 529.72 / 823.75。本机 MTP 3 同输入长度为 299.17† / 472.63 / 694.68，输出上限 512，单并发未通过有效并发校验。
- **V4.1-Flash**　[J-M-Recipes v21 测试报告](sources/reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/results/2026-10-06-lib-t2t3-v21/README.md) 在同一轮覆盖 1 / 8 / 24 并发。取 ctx=0 的 30 秒稳态结果 214.30 / 581.45 / 995.35，使用 MXFP4 专家和 FP8 Engram。该组为合成提示，与本机 91 tokens 输入的负载不同，不能将差异单独归因于卸载策略。

## 复核与更新

在此目录运行 `python3 extract.py` 可重新提取本地 CSV 并核对部署文件对。分支测试使用同名后缀的 deployment-子轮.md 和 .json，详见测量索引。用 html-text2png 的 build.py 将 card.template.html 和 card.json 编译成 card.html，再按 2560 像素宽度和 1.5 倍分辨率导出 PNG。

本地草稿使用同一模板和 `preview.json` 生成 `preview.html` 和 `preview.png`，不进入站点。

## 归档说明

正文和[逐档测量](measurements.md)引用的文件均可在包内查看。测试记录、部署文件和社区资料保存在 `sources/`，原始测量文件按原样复制。归档副本已调整相对链接。[校验清单](SHA256SUMS)覆盖除清单自身外的所有文件。

- NVIDIA 规格页已保存[离线正文](external/nvidia-dgx-station-overview.html)，可联网核对[原始页面](https://docs.nvidia.com/dgx/dgx-station-development-guide/overview.html)。
- `sources/reference/` 仅保留 Markdown 文档。社区原始数据、图表和其他附件通过上游固定版本链接联网查看。
- PRO 5000 旧报告中的图卡索引改为图卡目录。其引用的 `benchmarks/karmic-kraken-serving.md` 未随原记录提供，未收录。
