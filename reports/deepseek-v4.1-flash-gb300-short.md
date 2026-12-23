# 单台 GB300 与四台 GB10 推理吞吐对比｜DeepSeek V4.1 Flash

**1214 文档问答（4K 输入、512 输出）**：C24 下，飞致云四台 GB10 合计 **302.49 tok/s**，本仓库单台 GB300 为 **260.56 tok/s**，前者高 **16.1%**。两套部署使用不同测试工具，结果反映整套方案的表现。

本仓库与 J-M Recipes 均使用单台 DGX Station、1 张 GB300 和 Grace 内存。以[客户报告 §2.2](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/reports/dgx-station-gb300-20261215/customer-report.md)的六个目标并发为准，下文保留单卡短输入对比与 J-M v21 的完整上下文矩阵。

**本仓库与 J-M 同为 1214 权重的单卡测试有 C1、C8、C16 三个重合档位。** 本仓库 C16 为 **220.62 tok/s**，J-M 69a W0 为 **514.6 tok/s**。C24 本仓库为 **262.12 tok/s**，J-M 单卡方案中仅早期原版 v21 有对应读数。各列只对齐并发，输入长度、解码配置和计时方式均有差异。

## 三方整机吞吐对比

两图按相同目标并发分组，纵轴均从零开始，刻度范围不同。图中 J-M 使用含首字等待的整机输出吞吐，后文单卡表保留原报告的纯解码吞吐。例如 1214 C16 的两项读数分别为 460.40 和 514.60 tok/s。

### 8K 输入，比较 C1 与 C4

![8K 输入三方整机吞吐](deepseek-v4.1-flash-gb300-short/8k.svg)

J-M 取 [v23 的 S0 实测](https://github.com/J-M-Recipes/recipes/tree/becc6974b5cf6521609d3d76397c39e65cc97b16/recipes/dgx-station-gb300/deepseek-v4.1-flash-vllm-uva-dspark/results/2026-10-18-v23-pinexact-host/receipts/S0/rt-S0) 的 `output_tok_s`。三方输入均约 8K，权重版本与输出长度不同。

### 1214 短上下文，比较 C1、C8 与 C16

![1214 短上下文三方整机吞吐](deepseek-v4.1-flash-gb300-short/short.svg)

J-M 取 69a W0 的 `wall_agg_tok_s`。三方模型版本相同，输入长度及测试工具不同，两图均不宜用来推算硬件本身的性能差距。

## 四台 GB10 与单台 GB300｜1214 同并发对照

[飞致云 2026-12-19 原文](https://my.oschina.net/u/4736111/blog/19846170)的配图 2、5、6 给出部署和业务测试数据。飞致云使用 1Panel AI 一体机，4 个 GB10 节点通过 400G 交换机互联。以下吞吐均为整套系统输出的 tok/s，未按设备数量折算。

### 4K 文档问答与 8K 总结

| 目标输入 | 并发 | 本仓库 GB300 | 飞致云 4×GB10 | 4×GB10 相对 GB300 |
|---|---:|---:|---:|---:|
| 4K | C1 | 73.39† | 84.29 | +14.9% |
| 4K | C4 | 120.06† | 159.76 | +33.1% |
| 4K | C8 | 151.23† | 199.14 | +31.7% |
| 4K | C12 | — | 239.79 | — |
| 4K | C16 | 219.98 | 263.15 | +19.6% |
| 4K | C24 | 260.56 | 302.49 | +16.1% |
| 8K | C1 | 69.37† | 108.15 | +55.9% |
| 8K | C4 | 116.76† | 161.15 | +38.0% |
| 8K | C8 | 130.47† | 274.44 | +110.3% |
| 8K | C12 | 179.50† | 307.45 | +71.3% |

- **4K**：本地输出上限 512，飞致云标注输出 512。两边共同测得且本地通过严格校验的 C16、C24，四台 GB10 的吞吐分别高 **19.6%** 和 **16.1%**。本地 4K 未测 C12。
- **8K**：本地为单轮测量，飞致云标注输出 1K。C12 的本地值补自[原始扫描](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/logging/gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1/baseline-peak-20261219-rerun/results-peak/peak-8k.json)。† 表示本地未通过严格校验，差值只作参考。
- **测试口径**：本地使用独立前缀，缓存未命中。飞致云未披露通用业务的缓存命中率、推测解码配置或 TTFT 分位数。因此只对照吞吐，不将飞致云 TTFT 与本地 P90 直接比较。

### 短输入参考

本地为约 116 tokens 输入、最多 512 输出，飞致云为 1K 输入、256 输出。下表仅对齐并发，不计算相对提升。

| 1214 部署 | C1 | C4 | C8 | C16 | C24 |
|---|---:|---:|---:|---:|---:|
| 本仓库单台 GB300 | 77.61 | 131.41† | 170.88† | 220.62 | 262.12 |
| 飞致云四台 GB10 | 78.21 | 135.23 | 192.65 | 244.57 | 282.45 |

### 飞致云四节点升级前后完整吞吐表

同一套硬件、1M 上下文。每格为 **1017 / 1214**，单位 tok/s。1017 使用 1Panel 企业版 2.5.0、定制 vLLM 1107、8 个槽位及 10.5 GiB KV 池。1214 使用 2.6.1、定制 vLLM 1209、32 个槽位及 16.5 GiB KV 池。旧方案超过 8 路时需要排队。

| 场景（输入/输出） | C1 | C2 | C4 | C6 | C8 | C10 | C12 | C16 | C24 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 短对话 1K/256 | 89.65 / 78.21 | — | 160.74 / 135.23 | — | 202.84 / 192.65 | — | 201.95 / 220.82 | 210.19 / 244.57 | 202.21 / 282.45 |
| 文档问答 4K/512 | 98.32 / 84.29 | — | 156.67 / 159.76 | — | 201.95 / 199.14 | — | 203.21 / 239.79 | 203.51 / 263.15 | 202.69 / 302.49 |
| 总结 / RAG 8K/1K | 134.37 / 108.15 | — | 200.57 / 161.15 | — | 226.36 / 274.44 | — | 234.38 / 307.45 | — | — |
| 复杂任务 16K/2K | 168.21 / 187.35 | 178.65 / 186.20 | 247.60 / 255.54 | 260.90 / 262.44 | 274.43 / 324.77 | 264.64 / 359.83 | — | — | — |
| Agent 64K/1K | 123.58 / 197.37 | 183.10 / 190.81 | 200.77 / 220.62 | 246.33 / 289.83 | 236.23 / 298.33 | 273.48 / 328.60 | — | — | — |
| Agent 84K/1K | 159.28 / 139.86 | 159.77 / 163.28 | 222.26 / 240.73 | 230.82 / 252.36 | 238.29 / 267.40 | 246.73 / 290.29 | — | — | — |

两组 Agent 请求均有 **90% 前缀命中**，单独保留作场景参考。以 84K C10 为例，同并发下整机吞吐从 246.73 增至 290.29 tok/s，TTFT 从 10.50 降至 3.29 秒。原文总结选用的旧方案 C6 与新方案 C10 并发不同。

原文配图 4 的 **354.6 tok/s** 来自 1214 单路 **16K 输出**专项测试，不能当作 16K 输入的业务吞吐。配图 1–7 已归档到仓库 `reference/FIT2CLOUD-deepseek-v4.1-flash-4xgb10-2026-12-19/assets/`。

## 单台 GB300 短输入按目标并发对齐

| 并发 | 本仓库 · 1214 | J-M · 1214 69a W0 | J-M · 1017 v23 | J-M · 原版 v21 |
|---|---:|---:|---:|---:|
| **C1** | **77.61** | 150.3 | 192.45 | 214.3 |
| **C2** | **101.35** | — | 289.96 | 289.3 |
| **C4** | **131.41**† | — | 423.72 | 359.3 |
| **C8** | **170.88**† | 368.4 | 598.52 | 581.5 |
| **C16** | **220.62** | 514.6 | 946.41 | 804.9 |
| **C24** | **262.12** | — | — | 995.4 |

“—” 表示该配置没有对应实测，未插值。仅纳入单卡官方权重方案，不含辅助 GPU、第三方权重或其他模型。

† 本地 C4 三轮、C8 第 1 和第 3 轮被客户端标记为 `underfilled`。[严格汇总](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/logging/gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1/baseline-peak-20261219-rerun/results-baseline/summary.md)将这两档标为 `INVALID`，整轮状态为 `incomplete`。本文沿用客户报告的展示规则，保留三轮中位数供参考，不用于认定持续满载能力。

## J-M v21 与本仓库 1214 的上下文矩阵

双方各有 29 个吞吐读数，按目标并发和输入档位可配对 **17 格**，其中短输入 6 格、32K 6 格、128K 5 格。短输入只按场景配对，本地约 116 tokens，v21 的 ctx=0 表示不额外填充上下文。

**每格依次为本仓库 1214 / J-M 原版 v21**，单位为整机 tok/s。横向看同一输入下的并发扩展，纵向看固定并发下的上下文影响。

| 输入 | C1 | C2 | C4 | C8 | C16 | C24 |
|---|---:|---:|---:|---:|---:|---:|
| 短输入 | 77.61 / 214.3 | 101.35 / 289.3 | 131.41† / 359.3 | 170.88† / 581.5 | 220.62 / 804.9 | 262.12 / 995.4 |
| 4K | 73.39† / — | 94.05† / — | 120.06† / — | 151.23† / — | 219.98 / — | 260.56 / — |
| 8K | 69.37† / — | 90.31† / — | 116.76† / — | 130.47† / — | 214.68 / — | 257.05 / — |
| 16K | — / 192.5 | — / 278.3 | — / 369.0 | — / 576.0 | — / 811.6 | — / 1021.7 |
| 32K | 52.72† / 196.0 | 55.92† / 298.2 | 73.26† / 410.4 | 111.11† / 587.4 | 217.87 / 817.6 | 252.67 / 1010.8 |
| 64K | — / 192.2 | — / 273.7 | — / 391.3 | — / 581.5 | — / 813.0 | — / 1003.1 |
| 128K | 33.09 / 183.8 | 23.97 / 298.7 | 47.98 / 374.0 | 95.18 / 594.0 | 130.07 / 791.6 | — / — |

- **†** 沿用[客户报告 §2.2](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/reports/dgx-station-gb300-20261215/customer-report.md)的读数，至少一轮未通过本地严格校验。8K 为单轮，其余本地档位取三轮中位数。详见[常规扫描](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/logging/gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1/baseline-peak-20261219-rerun/results-baseline/summary.md)和 [8K 扫描](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/logging/gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1/baseline-peak-20261219-rerun/results-peak/summary.md)。
- **—** 表示没有对应读数。双方均因 KV 容量不足跳过 128K C24。4K、8K 只有本地数据，16K、64K 只有 v21 数据。表中保留双方共同扫描的六个并发档位。
- **计时差异**：双方均测量 30 秒。[v21 原始记录](https://github.com/J-M-Recipes/recipes/blob/becc6974b5cf6521609d3d76397c39e65cc97b16/recipes/dgx-station-gb300/deepseek-v4.1-flash-vllm-uva-dspark/results/2026-10-06-lib-t2t3-v21/t3-perf-matrix.json)取持续解码的 `results[].aggregate_tps`，使用合成填充、开启 DSpark 并忽略 EOS。本地使用独立前缀、关闭 DSpark 并遵循 EOS。两组权重版本也不同，倍数仅描述观测差异。

### 相同并发下，输入变长的影响

**C16 的三个共同档位均通过本地严格校验。** 短输入到 32K，本地吞吐从 220.62 降至 217.87 tok/s，v21 从 804.9 升至 817.6 tok/s。到 128K，本地降至 130.07 tok/s，相对短输入下降 41.0%，v21 为 791.6 tok/s，下降 1.6%。

**C24** 下，短输入和 32K 的 v21 吞吐分别为本地的 3.80 倍和 4.00 倍。两组均缺少 128K C24 结果，无法判断该并发下的更长输入表现。

## 本仓库 1214 短输入明细

| 并发 | 整机 tok/s | 单路平均 tok/s | 首字延迟 P90（秒） | 严格校验 |
|---|---:|---:|---:|---|
| C1 | 77.61 | 80.70 | 0.24 | 通过 |
| C2 | 101.35 | 52.57 | 0.47 | 通过 |
| C4 | 131.41 | 34.61 | 0.63 | 未通过 |
| C8 | 170.88 | 22.61 | 0.94 | 未通过 |
| C16 | 220.62 | 14.43 | 0.99 | 通过 |
| C24 | 262.12 | 11.57 | 0.94 | 通过 |

整机吞吐按稳态窗口的输出量计算，单路速度按各请求首末 token 之间的生成速度取平均。两项分别取三轮中位数，不能用整机吞吐除以并发数替代单路实测。

## 测试条件与数据来源

| 方案 | 输入与输出 | 部署及计时方式 |
|---|---|---|
| [本仓库 1214](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/logging/gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1/baseline-peak-20261219-rerun/deployment-baseline.md) | 输入约 116 tokens，输出上限 512 | 2026-12-19 重跑，vLLM 0.34.0 补丁版，UVA 卸载 160 GB，关闭 DSpark。T=1，遵循 EOS，前缀缓存未命中，动态预热后每轮测 30 秒 |
| J-M 1214 · [C1](https://github.com/J-M-Recipes/recipes/blob/57ae39c10a144d46fdebb8ad63f3c905d119e13f/recipes/dgx-station-gb300/deepseek-v4.1-flash-recipe-69a/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c1.json) / [C8](https://github.com/J-M-Recipes/recipes/blob/57ae39c10a144d46fdebb8ad63f3c905d119e13f/recipes/dgx-station-gb300/deepseek-v4.1-flash-recipe-69a/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c8.json) / [C16](https://github.com/J-M-Recipes/recipes/blob/57ae39c10a144d46fdebb8ad63f3c905d119e13f/recipes/dgx-station-gb300/deepseek-v4.1-flash-recipe-69a/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c16.json) | 输入约 31–32 tokens，输出上限 256 | [W0 单卡脚本](https://github.com/J-M-Recipes/recipes/blob/57ae39c10a144d46fdebb8ad63f3c905d119e13f/recipes/dgx-station-gb300/deepseek-v4.1-flash-recipe-69a/scripts/run_phaseW_glp_gate.sh)，291 热 / 93 冷专家，开启 DSpark。T=0，每档一批，采用纯解码总吞吐 `decode_agg_tok_s` |
| [J-M 1017 v23](https://github.com/J-M-Recipes/recipes/blob/becc6974b5cf6521609d3d76397c39e65cc97b16/recipes/dgx-station-gb300/deepseek-v4.1-flash-vllm-uva-dspark/results/2026-10-18-v23-pinexact-host/throughput.csv) | 短文本，汇总未给出精确输入长度 | DSpark，取 `knee.sh` 确认轮 `S0c-B-knr2` 的总解码速度 |
| [J-M 原版 v21](https://github.com/J-M-Recipes/recipes/blob/becc6974b5cf6521609d3d76397c39e65cc97b16/recipes/dgx-station-gb300/deepseek-v4.1-flash-vllm-uva-dspark/results/2026-10-06-lib-t2t3-v21/README.md) | 合成文本，ctx=0 表示无额外上下文填充 | DSpark，llm-inference-bench 0.7.7，每档持续 30 秒 |

本地与社区 1214 的差异同时包含推测解码、专家卸载、请求长度和测量窗口的影响，不能据此单独估算开启 DSpark 的收益。
