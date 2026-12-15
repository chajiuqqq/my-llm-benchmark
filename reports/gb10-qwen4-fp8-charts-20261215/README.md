# DGX Spark 实测：Qwen4-35B-A3B FP8 社区版 DFlash2

2026 年 12 月 14–15 日，单台 DGX Spark（spark189a，NVIDIA GB10），vLLM TP1 / PP1。
对照组为原版 FP8（关闭 MTP），社区版采用 [Preston FP8 + DFlash2 方案](../qwen4-35b-a3b-dgx-spark-community-20261214/preston-fp8-vllm.md)。

**社区版适合个人编程、Agent 和单用户长文档处理。** 短输入单并发吞吐达到原版的 2.18 倍，
128K 和 256K 单并发也接近翻倍。但在 256K 双并发下，社区版合计吞吐比原版低 86.9%。
若要多人同时处理长文档，建议先按实际输入长度和并发量补测。

## Preston 社区方案改了什么

Preston v1.1.0 沿用官方 FP8 权重，通过 DFlash2 推测解码、分块 FP8 量化和 GB10 专用内核提速，不引入 4-bit 量化。

| 优化项 | 原始方案 | 社区方案 | 优化目的 |
|---|---|---|---|
| 推测解码 | 关闭 | DFlash2，每轮提议 3 个 token | 提高解码速度 |
| 隐藏状态 | 未适配 DFlash2 | 运行时补丁提取 | 复用中间计算 |
| 输出层 | 无草稿模型 | 验证与草稿输出层 FP8，草稿词表 65K | 降低投影开销 |
| 草稿模型 | 未启用 | MLP / FC 分块 FP8 | 降低提议成本 |
| 主模型稠密层 | BF16 | 241 个投影在线量化为 FP8 | 减少内存带宽需求 |
| 计算内核 | 自动选择 | Humming + Marlin | 适配 GB10 |
| KV 缓存 | BF16 | 主 KV 和索引 KV 均为 FP8 | 提升缓存容量 |
| 前缀缓存 | 关闭 | 开启 | 减少重复预填充 |
| 统一内存 | 常规管理 | Engram 卸载，显存利用率参数为 0.60 | 降低内存压力 |

**对照说明**：表中原始方案为作者的 Stock F00。本机关闭 MTP 的原版 FP8 已启用两类 FP8 KV、前缀缓存和 Engram CPU 卸载。

原始依据：[作者配置说明](../qwen4-35b-a3b-dgx-spark-community-20261214/sources/preston-fp8/README.md#settings) ·
[版本变更](../qwen4-35b-a3b-dgx-spark-community-20261214/sources/preston-fp8/CHANGELOG.md) ·
[运行时补丁](../qwen4-35b-a3b-dgx-spark-community-20261214/sources/preston-fp8/apply_dflash2_taps.py) ·
[启动脚本](../qwen4-35b-a3b-dgx-spark-community-20261214/sources/preston-fp8/start.sh) ·
[本机原版部署记录](../../logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/deployment.json)

## 生成吞吐

下表为 30 秒稳态窗口内的合计生成吞吐，单位为 tok/s。C 表示目标并发数。

| 输入档位 | 并发 | 原版 FP8（关闭 MTP） | DFlash2 | 相对原版 |
|---|---:|---:|---:|---:|
| 短输入 | C1 | 31.07 | 67.74 | +118.0% |
| 短输入 | C32 | 268.34 | 394.51 | +47.0% |
| 32K | C2 | 55.89 | 52.19 | −6.6% |
| 128K | C1 | 30.54 | 59.89 | +96.1% |
| 256K | C1 | 30.11 | 59.09 | +96.2% |
| 256K | C2 | 54.83 | 7.18 | −86.9% |

短输入下，社区版从 C16 增至 C32 时，合计吞吐从 301.89 增至 394.51 tok/s，
单请求速度却从 20.98 降至 13.45 tok/s。如果目标是保持交互流畅，C16 是本次验证达标的最高档。

![原版 FP8 与 DFlash2 在不同并发和输入长度下的合计吞吐](compare.png)

## 单请求达到 20 tok/s 时的最高实测并发

只统计每轮均有效、且每轮单请求平均速度均达到 20 tok/s 的档位。括号内为该档单请求速度的跨轮中位数，单位为 tok/s。

| 输入档位 | 原版 FP8（关闭 MTP） | DFlash2 |
|---|---:|---:|
| 短输入 | C2（28.95） | C16（20.98） |
| 4K | C1（31.00） | C8（23.38） |
| 32K | C2（28.37） | C2（39.77） |
| 128K | C2（28.12） | C1（71.86） |
| 256K | C2（27.87） | C1（64.01） |

**这些档位仅代表已验证的结果。** 例如，原版短输入 C4 和社区版 128K C2 均无效，无法判断是否达标。
社区版 256K C2 则有完整有效数据，单请求仅 9.87 tok/s，确实低于门槛。
无效或缺测的原因包括有效并发不足、容量受限、预热超时和 KV 预算不足。

另测的 8K Peak 仅有社区版数据。只有 C2 三轮均有效，合计 76.47 tok/s，单请求 46.62 tok/s。
该套件另有吞吐增幅要求，与上表的单请求速度筛选分开统计。

![各上下文最高实测达标并发与各档单请求速度](capacity.png)

## Quick 专项测试

社区版 10 项任务均通过 3 轮测试。故事生成速度为 70.81–76.73 tok/s，代码生成为
86.36–99.08 tok/s，图像任务为 79.82–81.54 tok/s。4 个 Agent 场景均成功调用工具，
解码速度为 80.39–88.91 tok/s。

原版未运行 Quick。Quick 统计有限请求的解码速度，Agent 按两次模型请求的有效输出总量除以解码总时长计算。
这些结果不能直接与稳态合计吞吐或社区作者的多轮 Agent 客户端数据比较。

![社区版 Quick 的解码速度、首 token 时间及输出长度](quick.png)

## 测试口径与原始记录

- 原版取 2 个完整轮次，排除中断的第 3 轮。社区版取 3 轮。两组输出上限均为 512 tokens，按档位取中位数。
- 短输入对应 0 档，原版实际输入约 89 tokens，社区版约 121–122 tokens。256K 档目标输入均为 260,608 tokens。
- 两组均使用 FP8 KV。原版与社区版的最大序列数分别为 64 和 128，批处理 token 预算分别为 8,192 和 2,048，显存利用率参数分别为 0.8 和 0.6。社区版还使用了在线量化和 Engram 卸载。实测差异反映整套部署，无法单独归因于 DFlash2。
- 社区版推测解码有效接受长度约为 1.72–2.19 tokens/step。现有数据不足以确定 256K 双并发降速的具体原因。

原始记录：[原版两轮汇总](../../logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/results-2round/summary.md) ·
[原版中断说明](../../logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/EXECUTION-NOTE.md) ·
[社区版 Baseline 与 Quick](../../logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/full-20261214/results/summary.md) ·
[社区版 8K Peak](../../logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/peak-20261215/results-peak/summary.md) ·
[社区版部署参数补充](../../logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/full-20261214/deployment-startup-supplement.json)
