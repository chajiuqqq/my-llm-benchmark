# Kimi-K2.5 NVFP4 · SGLang 并发 8

知识库《Kimi-K2.5-NVFP4.md》保留了这轮 SGLang Serving Benchmark 的终端输出。笔记标注 TP8、4K 输入 / 4K 输出、最大请求并发 8。实际完成 20 个请求，耗时 216.60 秒，累计输入 41,347 token，生成 42,303 token。

| 实测指标 | 数值 |
|---|---:|
| 输入吞吐 | 190.89 tok/s |
| 输出吞吐 | 195.30 tok/s |
| 输入与输出合计吞吐 | 386.19 tok/s |
| 平均首字延迟 / P99 | 1,813.79 / 4,882.08 ms |
| 平均 TPOT / P99（跳过首 token） | 34.37 / 42.10 ms |
| 平均端到端延迟 | 73.37 s |

[五模型筛选表](model-screening.md) 的 Kimi 行使用输出吞吐。GPU 型号、PP、测试起止时间和四时点显存采样均未在此次归档中确认。

来源为 WeKnora「个人笔记 notes」文档 `4debdc0e-72df-4a03-b444-33a768db8452` 的 `Serving Benchmark Result` 段。
