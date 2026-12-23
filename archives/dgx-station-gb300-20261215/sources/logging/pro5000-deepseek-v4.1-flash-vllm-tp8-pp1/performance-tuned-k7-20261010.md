# DS4.1 Flash / TP8 PRO 5000：B12X 调优 + 固定 K7 评估

测试日期：2026-10-10（America/New_York）；服务器 UTC 为 2026-10-11。服务 `100.91.163.25:8000`，8 × RTX PRO 5000 72GB。

结论：这两项调整的组合并非整体优化。C2/C4 大幅提升，C8 小幅提升，但 C1、C16、C32 和冷预填充退化；C1/C32 的大幅下降均已复测确认。不建议把固定 K7 作为当前机器的通用默认设置。

## 配置变化与验证

相对于 [基线报告](performance-20261010.md)，仅主动改变：

- `B12X_AUTOTUNE: "0" → "1"`，启用候选测速并持久化调优结果。
- DSpark `--draft-tokens 7 --adaptive-verification=false`，关闭自适应验证截短，固定完整 K7。V4.1 此处使用 DSpark，而非经典 MTP。

镜像仍为 `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`；保留 probabilistic 草稿采样、temperature=1、top_p=0.95、TP8/DCP1、RAM Engram、131072 context、32 slots、4096 prefill budget 和 GPU-only prefix cache。没有修改功率、驱动、GPU 数量或 NUMA 绑定。

启动日志确认 `num_speculative_tokens=7`、`enable_adaptive_verification=False`。12 个正式 decode 窗口的 `server_spec_draft_tokens / server_spec_drafts` 均为 7；基线是自适应 K7 上限，C1 实际约 K1。

首次调优首阶段 3471 项准备约 20 分钟，KV/attention 阶段 1819 项约 3 分钟。容器 03:01:06 UTC 启动，API 03:30:01 UTC 就绪，总计约 29 分钟；引擎初始化日志为 1537.26 秒。编译与选择缓存保存在 runtime volume，不计入稳态 TPS；缓存后的重启耗时未验证。

## 测试口径

沿用镜像内 `llm_decode_bench.py` v0.7.9：远端 loopback 客户端、15 秒预热、各并发达到稳态后计量 30 秒，context=0（实际约 91-token 测试提示词），respect EOS，max_tokens=8192，OpenAI continuous usage 计数，Prometheus 交叉验证。每个并发两轮，不是文档的五轮中位数流程。

新 KV 总预算为 5,722,954 logical tokens，测试按此值运行。最初按旧预算启动的预备测试已中止、进程结束、队列清空后，重新在独立 `-clean` 目录测试；预备数据不纳入本报告。旧、新预算均远高于本轮并发占用，不能把性能变化归因于 KV 容量增加。

## 稳态 Decode 吞吐

单位 tok/s；变化列只比较两次配置的首轮，复测原样保留，不挑选最好值。

| 并发 | 基线首轮 | 基线复测 | 新配置首轮 | 新配置复测 | 首轮变化 | 新配置首轮合计/C |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 45.1 | 46.6 | 9.6 | 9.8 | -78.7% | 9.6 |
| 2 | 77.6 | — | 256.2 | 262.1 | +230.0% | 128.1 |
| 4 | 100.2 | 94.1 | 319.9 | 312.4 | +219.2% | 80.0 |
| 8 | 403.7 | 385.7 | 427.1 | 421.4 | +5.8% | 53.4 |
| 16 | 779.8 | — | 670.7 | 673.0 | -14.0% | 41.9 |
| 32 | 1149.1 | — | 293.8 | 285.4 | -74.4% | 9.2 |

“合计/C”不是每请求速度分位数，也不含启动 TTFT。新配置的本轮最大吞吐在 C16，不在 C32；超过 32 并发未测。

## TTFT

单位秒。每个窗口只有约 C 个初始请求，尤其 C1 只有一个样本，不应将这些值当成稳定的延迟分布。C4/C8 等存在明显跨轮波动。

| 并发 | 基线首轮 p50 | 新配置首轮 p50 | 新配置首轮 p90 | 新配置复测 p50 | 新配置复测 p90 |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.315 | 0.296 | 0.296 | 0.317 | 0.317 |
| 2 | 0.480 | 0.503 | 0.664 | 0.655 | 0.927 |
| 4 | 0.327 | 0.742 | 0.742 | 0.455 | 0.590 |
| 8 | 0.663 | 1.157 | 1.158 | 0.612 | 0.613 |
| 16 | 0.643 | 0.644 | 0.647 | 0.612 | 0.614 |
| 32 | 0.731 | 0.731 | 0.735 | 0.980 | 0.984 |

## 冷预填充

单并发、唯一前缀避免缓存命中、精确校准输入，每个长度 30 秒，单轮。

| 名义长度 | 实际输入 tokens | 基线 TTFT(s) | 新 TTFT(s) | 基线 tok/s | 新 tok/s | 吞吐变化 | 新样本数 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 8K | 8194 | 0.802 | 1.092 | 10221 | 7507 | -26.6% | 20 |
| 32K | 32770 | 3.031 | 3.412 | 10812 | 9603 | -11.2% | 9 |

client ISL/TTFT 包含首 token 前的服务开销及推测解码收尾，不是纯 GPU prefill 内核速度。因此不能仅凭此表认定 B12X prefill 内核本身变慢。

## 效果解释与下一步

1. 固定 K7 确实生效，但更多草稿并不保证更高输出速度。C1 首轮估算 steps/s 从 29.74 降到 3.59，effective accepted length 从 1.52 增至 2.68，接受长度的收益不足以覆盖步速下降。
2. C32 首轮估算 steps/s 从 518.54 降到 113.67，effective accepted length 从 2.22 增至 2.58，同样主要表现为执行步速退化，而非接受长度降低。这些是计数推导值，不是 GPU profiler 的直接测量。
3. C4 的基线实际也已执行 K7，新配置吞吐仍提高约 3.2 倍，说明仅用“原来草稿太短”解释提升不充分。调优结果及重启后的运行状态可能参与影响，但本次没有消融实验，不能分别确定两项变化的贡献。
4. 建议下一步保留 B12X 调优，恢复 adaptive verification、仍以 K7 为上限，再按同一梯度复测。这样才能判断是否可以保留调优收益而避免固定 K7 的退化。若仍有 C1/C32 异常，再针对内核选择、图捕获/执行路径和 NUMA 做定位。

当前按用户要求保留 `B12X_AUTOTUNE=1 + fixed K7`，没有擅自恢复 adaptive。基线远端备份为 `/home/devv/ds41-flash-tp8/compose.before-tuned-k7.yaml`；若恢复该文件会同时关闭 autotune，不等同于建议的单变量测试。

## 健康检查与复现

12 个正式 decode 窗口均无请求错误、容量限制、预热超时、underfilled 或 failure_reason；实际并发达到目标、平均等待队列为 0。普通和思考模式 smoke 均正常完成，算术结果 391。测试后 `/health=200`、容器 running、restart count=0、running/waiting requests=0。各 GPU 仍为 300W power limit，显存占用 71,117–71,145 MiB / 73,415 MiB。

原始数据及启动日志：[bench-tuned-k7-20261011/](bench-tuned-k7-20261011/)，包含 `decode.json`、`decode-repeat.json`、`decode-repeat-high.json`、`prefill.json`、`server.log`。远端同名归档目录位于 `/home/devv/ds41-flash-tp8/`；容器内正式结果为 `/cache/bench-tuned-k7-20261011-clean/`。

复现脚本：[bench-tuned-k7.sh](bench-tuned-k7.sh)，调用共享 `deployments/benchmark/run.py`；其远端依赖已同步至 `/home/devv/benchmark/`。在远端运行，使用新的独立目录，并在配置改变后从启动日志更新 KV budget：

```bash
bash bench-tuned-k7.sh /cache/bench-tuned-k7-new-run 5722954
```
