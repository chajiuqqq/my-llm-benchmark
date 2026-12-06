# DS4.1 Flash / TP8 PRO 5000：B12X 调优 + 自适应 K7

测试日期：2026-10-10（America/New_York）；服务器 UTC 为 2026-10-11。服务 `100.91.163.25:8000`，8 × RTX PRO 5000 72GB。

结论：这是目前最好的组合，也是第一组没有明显退化的配置。相比原始基线，C4/C8/C32 提升，C1/C2/C16 持平，冷预填充基本持平；相比固定 K7，C1 提升约 5 倍、C32 提升约 4.4 倍，并消除了固定 K7 的主要退化。剩余机会集中在 C2/C4：自适应在那里几乎不草拟，仍有 2–3 倍空间。

## 配置

在 [固定 K7 报告](performance-tuned-k7-20261010.md) 的基础上只把 DSpark 自适应验证从关闭改为开启，草稿上限仍为 7：

- `B12X_AUTOTUNE=1`，保留已缓存的调优结果。
- `--draft-tokens 7 --adaptive-verification=true`，`adaptive-verification-cost-scale` 保持镜像默认 1.0。

镜像仍为 `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`；probabilistic 草稿采样、temperature=1、top_p=0.95、TP8/DCP1、RAM Engram、131072 context、32 slots、4096 prefill budget 和 GPU-only prefix cache 均未变。没有修改功率、驱动或 NUMA 绑定。

启动日志确认 `enable_adaptive_verification=True`、`num_speculative_tokens=7`、`draft_sample_method=probabilistic`、`rejection_sample_method=standard`、`adaptive_verification_cost_scale=1.0`。KV cache 为 5,263,024 logical tokens。

缓存复用效果明显：首轮内核准备 3583 项耗时约 1 分半，命中 2651 项缓存、新增编译 0；引擎初始化（profiling、KV cache、warmup）235.95 秒，对比首次调优的 1537.26 秒。容器 04:21:46 UTC 启动，约 04:29 就绪。

## 测试口径

沿用镜像内 `llm_decode_bench.py` v0.7.9 与相同脚本:远端 loopback 客户端、15 秒预热、各并发达到稳态后计量 30 秒，context=0（实际约 91-token 测试提示词），respect EOS，max_tokens=8192，OpenAI continuous usage 计数，Prometheus 交叉验证，KV budget 5263024。

每个并发两个窗口：`decode.json` 覆盖 C1/C2/C4/C8/C16/C32，`decode-repeat.json` 复测 C1/C4/C8，`decode-repeat-high.json` 复测 C2/C16/C32。这是两轮样本，不是文档的五轮中位数流程。

## 三组配置对比

单位 tok/s，每格为两个窗口的原始值。基线为 adaptive K7 但关闭 autotune；固定 K7 为 autotune 开启、自适应关闭。

| 并发 | 基线 adaptive | autotune + 固定 K7 | autotune + adaptive K7 |
|---:|---:|---:|---:|
| 1 | 45.1 / 46.6 | 9.6 / 9.8 | 48.3 / 48.3 |
| 2 | 77.6 | 256.2 / 262.1 | 79.1 / 79.2 |
| 4 | 100.2 / 94.1 | 319.9 / 312.4 | 111.7 / 121.8 |
| 8 | 403.7 / 385.7 | 427.1 / 421.4 | 416.0 / 425.9 |
| 16 | 779.8 | 670.7 / 673.0 | 780.3 / 785.1 |
| 32 | 1149.1 | 293.8 / 285.4 | 1277.9 / 1290.5 |

相对原始基线的变化（两窗口均值）：C1 +5.3%、C2 +2.0%、C4 +20.3%、C8 +6.6%、C16 +0.4%、C32 +11.7%。相对固定 K7：C1 +5.0 倍、C2 -69%、C4 -65%、C8 持平、C16 +16%、C32 +4.4 倍。

## TTFT

单位秒，每窗口只有约 C 个初始请求，尤其 C1 只有一个样本，不应视为稳定延迟分布。

| 并发 | 基线 p50 | 固定 K7 p50 | adaptive+autotune p50 两轮 |
|---:|---:|---:|---:|
| 1 | 0.315 | 0.296 | 0.304 / 0.289 |
| 2 | 0.480 | 0.503 | 0.426 / 0.451 |
| 4 | 0.327 | 0.742 | 0.582 / 0.605 |
| 8 | 0.663 | 1.157 | 0.586 / 0.606 |
| 16 | 0.643 | 0.644 | 0.601 / 0.630 |
| 32 | 0.731 | 0.731 | 0.741 / 0.738 |

自适应模式的 TTFT 在 C2/C4/C8 反而低于基线。C1/C16/C32 与基线接近。

## 冷预填充

单并发、唯一前缀避免缓存命中、精确校准输入，每个长度 30 秒，单轮。

| 名义长度 | 实际输入 tokens | 基线 tok/s | 固定 K7 tok/s | adaptive+autotune tok/s | 对比基线 |
|---:|---:|---:|---:|---:|---:|
| 8K | 8194 | 10221 | 7507 | 9929 | -2.9% |
| 32K | 32770 | 10812 | 9603 | 10480 | -3.1% |

预填充恢复至基线附近，固定 K7 下 8K 约 -27%、32K 约 -11% 的退化已消失。

## 机制观察

自适应验证按每请求的草稿置信度决定验证预算，不是固定每步验证 7 个；`--draft-tokens 7` 只是上限。本轮草稿计数的测量结果：

| 并发 | 草稿数（两轮） | 草稿 tokens（两轮） | effective accept len | steps/s |
|---:|---:|---:|---:|---:|
| 1 | 798 / 810 | 798 / 810 | 1.62 / 1.62 | 29.9 / 29.8 |
| 2 | 58 / 55 | 74 / 72 | 1.02 / 1.02 | 77.5 / 77.6 |
| 4 | 1028 / 1156 | 7196 / 8092 | 1.73 / 1.81 | 64.4 / 67.3 |
| 8 | 5344 / 5312 | 37408 / 37184 | 2.33 / 2.41 | 178.2 / 177.0 |
| 16 | 9972 / 9984 | 40560 / 40560 | 2.30 / 2.31 | 339.3 / 339.3 |
| 32 | 17170 / 17067 | 40040 / 39960 | 2.21 / 2.22 | 579.1 / 580.1 |

C1 实际只用约 K1，C2 几乎不草拟，C8 以上接近但未用满 K7。C32 的 steps/s 从基线 518.5 升到 579.1（+11.7%），接受长度基本不变（2.22 对 2.21），说明本轮增益主要来自 B12X 调优带来的执行速度，而不是草稿接受率。

固定 K7 的问题在 C1 和 C32 都表现为执行步速崩溃（C1 估算 steps/s 从约 29.9 掉到 3.6，C32 从 518.5 掉到 113.7），自适应模式不再触发该路径。

## 剩余机会

C2 与 C4 是自适应控制器的弱点：接受长度 1.02 和 1.73–1.81，明显低于 C8 的 2.33–2.41；固定 K7 在这两点分别达到 256 和 312–320 tok/s，约为自适应的 3.2 倍和 2.7 倍。基线在这两点也是同样表现，说明与 B12X 调优无关，而是自适应决定几乎不草拟。

镜像提供 `--adaptive-verification-cost-scale`，小于 1 会保留更多草稿。已按此做一组 0.5 的对照实验，结果见 [performance-adaptive-cost-scale-20261010.md](performance-adaptive-cost-scale-20261010.md)。

## 健康检查与原始数据

12 个正式 decode 窗口均无请求错误、容量限制、预热超时、underfilled 或 failure_reason；实际并发达到目标、平均等待队列为 0。普通与思考模式 smoke 均正常，算术结果 391。测试后 `/health=200`、容器 running、restart count=0、running/waiting requests=0。GPU 维持 300W power limit。

原始数据与启动日志：[bench-adaptive-tuned-20261011/](bench-adaptive-tuned-20261011/)，含 `decode.json`、`decode-repeat.json`、`decode-repeat-high.json`、`prefill.json`、`samples.csv`、`summary.md`、`server.log`。远端副本位于 `/home/devv/ds41-flash-tp8/bench-adaptive-tuned-20261011/`。

复现：

```bash
python3 /home/devv/benchmark/run.py /cache/bench-adaptive-tuned-new --suite tuned --rounds 1 --kv-budget 5263024
```
