# DS4.1 Flash / 8 × RTX PRO 5000 72GB：快速性能测试

测试日期：2026-10-10，服务 `100.91.163.25:8000`。未更改部署配置或重启服务。

## 测试口径

采用镜像内 `/opt/lil/bench/llm_decode_bench.py` v0.7.9，参考仓库 `benchmarks/karmic-kraken-serving.md` 的 30 秒稳态窗口和 client ISL/TTFT 预填充口径。

- TP8/DCP1，RAM Engram，adaptive DSpark K7，131072 context，32 slots，4096 prefill budget，GPU-only prefix cache，`B12X_AUTOTUNE=0`。
- 当前镜像为 `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`。当前镜像的 draft_sample_method 为 probabilistic；参考文档的历史镜像为 greedy。
- 本机 loopback 客户端，temperature=1，沿用 top_p=0.95，respect EOS，max_tokens=8192。
- Decode：预热 15 秒；各并发等级等待全并发就绪后计量 30 秒。context=0 指零额外填充上下文，实际请求含约 91 tokens 的测试提示词。
- TPS 使用 OpenAI stream continuous usage 的 token 计数，Prometheus 计数用于交叉验证。按窗口终止长输出，因而不报告完整请求完成延迟。
- 每个并发窗口只有约 C 个初始流式请求；TTFT p50/p90 的样本量较少，尤其 C1 只有一个样本，不能当作稳定的延迟分布。
- Prefill：单并发，每个长度测 30 秒，唯一前缀避免 prefix-cache 命中，使用 /tokenize 精确校准。实际 usage 包含额外特殊 tokens。
- 每项一轮，C1/C4/C8 再复测一轮；没有执行文档的五轮取中位数流程。

## 稳态 Decode 首轮

| 并发 | 合计 TPS (tok/s) | 合计/C (tok/s) | TTFT p50 (s) | TTFT p90 (s) |
|---:|---:|---:|---:|---:|
| 1 | 45.1 | 45.1 | 0.315 | 0.315 |
| 2 | 77.6 | 38.8 | 0.480 | 0.593 |
| 4 | 100.2 | 25.1 | 0.327 | 0.529 |
| 8 | 403.7 | 50.5 | 0.663 | 0.664 |
| 16 | 779.8 | 48.7 | 0.643 | 0.644 |
| 32 | 1149.1 | 35.9 | 0.731 | 0.734 |

“合计/C”是同时运行的请求平均分摊吞吐，非每请求速度的分位数，也不含启动 TTFT。

## 复测

| 并发 | 合计 TPS (tok/s) | 合计/C (tok/s) | TTFT p50 (s) |
|---:|---:|---:|---:|
| 1 | 46.6 | 46.6 | 0.302 |
| 4 | 94.1 | 23.5 | 0.630 |
| 8 | 385.7 | 48.2 | 0.600 |

复测保留全部结果。C1/C4/C8 吞吐相对首轮差异约 3%–6%，C4 TTFT 波动明显。

## 冷预填充

| 名义长度 | 实际输入 tokens | TTFT (s) | 输入 tokens / TTFT (tok/s) | 样本数 |
|---:|---:|---:|---:|---:|
| 8K | 8194 | 0.802 | 10221 | 29 |
| 32K | 32770 | 3.031 | 10812 | 10 |

client ISL/TTFT 包括第一 token 前的服务开销及推测解码收尾，不是纯 GPU prefill 内核速度。上表为脚本汇总值，不是单个请求；单独的 Prometheus prefill validation 未生成样本。

## 结论和边界

当前 C1 约 45–47 tok/s、短提示 TTFT 约 0.3 秒；C8 合计约 386–404 tok/s；本轮最大合计吞吐出现在 C32，约 1149 tok/s。C16 的每请求平均速度高于 C32，但请求样本和草稿接受率会影响这个比较，未测试超过 32 并发的排队情况。

全部 9 个 decode 窗口均无请求错误、循环输出、预热超时或容量受限标记；各窗口实际并发达到目标，平均等待队列为 0。测试结束后服务健康，restart count=0。

文档历史条件为 4 × RTX PRO 6000 Max-Q、显存超频、不同镜像/草稿采样策略和五轮统计，报告 C1 249.1、C8 805.5、32K prefill 17982 tok/s。本次硬件是 8 × PRO 5000、TP8、关闭穷举调优；不能把差距直接归因于显卡型号、TP8 或自动调优中的某一项。

首轮 C1 effective accepted length 为 1.52 tokens/估算 engine step，C8 为 2.43；复测为 1.60 和 2.32。DSpark 实际草稿深度会自适应变化，K7 只是上限。这些数据说明吞吐含执行速度与接受率两部分，但本轮未做根因定位。benchmark 的 steps/s 是由输出和 speculative counters 推导的估计，不是 GPU profiler 的直接计数。

测试中的 GPU 快照显示各卡 300W power limit，PCIe Gen5 ×16，显存时钟 13365MHz；未进行时钟或驱动修改。

## 原始数据与复现

本目录：`decode.json`、`decode-repeat.json`、`prefill.json`。远端同名文件：`/home/devv/ds41-flash-tp8/bench-20261010/`。

运行 `bash bench.sh /cache/bench-new-run` 可重跑首轮并发梯度及 prefill。复测沿用相同参数，将 concurrency 改为 `1,4,8` 并将 output 改为独立文件。
