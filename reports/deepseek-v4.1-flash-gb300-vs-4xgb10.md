# DeepSeek V4.1 Flash-1214｜单台 GB300 与四台 GB10 三方实测

三方共同覆盖的场景是短上下文下的 **C1、C8 和 C16**。建议重点看 C1 与 C16，C8 仅供参考。没有一档同时对齐输入长度、输出长度和测量方式。

## 短上下文整机输出吞吐（tok/s）

C 表示目标并发。飞致云为四台 GB10 的集群合计，另两组均为单台 GB300。

![short 三方整机输出吞吐柱状图](deepseek-v4.1-flash-gb300-short/short.svg)

| 目标并发 | 本仓库 · 单台 GB300 | J-M · 单台 GB300 | 飞致云 · 四台 GB10 |
|---|---:|---:|---:|
| C1 | 77.61 | 134.40 | 78.21 |
| C8 | 170.88† | 335.50 | 192.65 |
| C16 | 220.62 | 460.40 | 244.57 |

C16 下，J-M 测得 460.40 tok/s，飞致云为 244.57 tok/s，本仓库为 220.62 tok/s。三方提示词长度从约 32 到 1,024 tokens 不等。

| 方案 | 输入 / 输出（tokens） | 统计口径 |
|---|---|---|
| 本仓库 | 约 116 / 最多 512 | 关闭 DSpark，30 秒稳态窗口，三轮中位数 |
| J-M · 69a W0 | 约 32 / 最多 256 | 开启 DSpark，每档一批，取包含首字等待的 `wall_agg_tok_s` |
| 飞致云 | 1K / 256 | 短对话场景，取升级后整机 TPS |

† 本仓库 C8 第 1、3 轮未满载，未通过严格校验。测试工具、输入输出长度和调度配置有差异，不能将吞吐差距单独归因于硬件。

## 可比范围

- **C1**：J-M 的 134.40 tok/s 包含首字等待。该请求纯解码为 150.30 tok/s，两者计时起点不同。
- **C16**：三方都有数据的最高短输入并发。本地和飞致云有 C24，J-M 的 69a W0 从 C16 跳到 C32，未测 C24。
- **其他输入长度**：本地和飞致云都有 4K 和 8K 业务数据，J-M 单卡 1214 归档缺少对应吞吐。飞致云的 64K 和 84K Agent 测试有 90% 前缀命中，也没有三方同条件数据。

## 数据来源

- 本仓库 [客户报告 §2.2](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/reports/dgx-station-gb300-20261215/customer-report.md)、[短输入校验结果](https://github.com/chajiuqqq/my-llm-benchmark/blob/main/logging/gb300-deepseek-v4.1-flash-1214-vllm-tp1-pp1/baseline-peak-20261219-rerun/results-baseline/summary.md)。
- J-M Recipes 69a W0 原始记录 [C1](https://github.com/J-M-Recipes/recipes/blob/57ae39c10a144d46fdebb8ad63f3c905d119e13f/recipes/dgx-station-gb300/deepseek-v4.1-flash-recipe-69a/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c1.json)、[C8](https://github.com/J-M-Recipes/recipes/blob/57ae39c10a144d46fdebb8ad63f3c905d119e13f/recipes/dgx-station-gb300/deepseek-v4.1-flash-recipe-69a/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c8.json)、[C16](https://github.com/J-M-Recipes/recipes/blob/57ae39c10a144d46fdebb8ad63f3c905d119e13f/recipes/dgx-station-gb300/deepseek-v4.1-flash-recipe-69a/results/2026-12-18-69a-initial/raw/phaseW-glp/bench_w0_alpha0_stock_path_c16.json)。
- 飞致云 [1Panel AI 一体机（4×GB10 版）升级实测](https://my.oschina.net/u/4736111/blog/19846170)，取 2026 年 12 月 19 日文章中短对话表的升级后数据。
