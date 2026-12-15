# gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8

Preston FP8 + DFlash2 方案在 spark-189a 单张 NVIDIA GB10 上的 vLLM TP1 / PP1 实测。

| 轮次 | 范围 | 状态 |
|---|---|---|
| `full-20261214/` | smoke、Quick、Baseline（0/4K/32K/128K/256K × C1–C32，3 轮） | 19/19 任务执行完成；存在 INVALID，peak 未在本轮启动 |
| `peak-20261215/` | 8K × C1–C64，3 轮 | 24 格全部执行；仅 C2 三轮全有效 |
| `failed-smoke-20261214T205218/` | 首次 smoke 失败证据 | 文本检查因 thinking 占满 8-token 预算而截断 |
| `failed-agent-toolcall-20261214T205725/` | 首次 Agent 失败证据 | 回填工具调用缺少 `type: function`，服务端返回 400 |

固定版本：

- 镜像 `vllm/vllm-openai@sha256:d835af2c76ac370346ada7d8e8e61152fbf0a401b03f7732be3039fb49951d67`
- Target `Qwen/Qwen4-35B-A3B-FP8` @ `4d35041fcd017a5608bd83bb65388757919d029c`
- Drafter `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`
- vLLM `0.1.dev26393+gf247de72b`，TP1 / PP1，DFlash2 3 draft tokens，Marlin，FP8 KV

部署材料位于 `deployment/qwen4-35b-a3b-gb10-spark189a-tp1-dflash2/`。每轮的时间、镜像、启动参数和
显存时点见各目录的 `deployment.json` / `deployment.md` / `gpu-memory.log`；自动提取字段的结构化
修正见各目录的 `deployment-startup-supplement.json`。

## 主要结论

- Quick 3 轮中位数：Prose 76.73 / 70.81 tok/s，Code 99.08 / 86.36 tok/s，Image 81.54 / 79.82 tok/s；
  四个 Agent 场景 80.39–88.91 tok/s，全部工具调用成功。
- 0 上下文 Baseline：合计 TPS 从 C1 67.74 增至 C32 394.51；C16 单请求 TPS 20.98，C32 降至 13.45。
- 256K 输入目标 260608 tokens：C1 合计 59.09 tok/s、Prefill 4274.76 tok/s；C2 合计 7.18 tok/s。
- Peak 8K：可严格判定的承载并发为 C2（合计 76.47 tok/s，单请求 46.62 tok/s）。
  C8 起单请求 TPS 低于 20，C32–C64 因 KV 容量把实际运行并发卡在约 19.6–19.8。
- 推测解码有效接受长度约 1.72–2.19 tokens/step（原始值见两轮 `samples.csv`）。

## 口径限制

- Baseline / Peak 是 30 秒稳态窗口，Quick 是有限请求，不能直接横比。
- INVALID 主要来自容量受限、有效并发低于目标 95%、预热超时或 KV 预算跳过；未降低并发或缩短输出。
- 社区报告的 80.4 tok/s 使用作者自己的多轮 agent 客户端；本仓库 Quick Agent 口径不同，不直接等价。
- GB10 为统一内存，`nvidia-smi` 的显存总量/占用返回 N/A，每份采样同时记录 `free -g`。

## 脚本缺陷

`full-20261214/bench-full.sh` 是本轮实际使用的历史脚本，保留原样。它在客户端返回非零退出码时会因 `set -e`
提前退出，且 `after_cleanup` 采样早于容器清理。后续轮次应采用 `peak-20261215/bench-peak.sh` 中已修正的
`run_client` 与清理后采样顺序，不要直接复用历史脚本。
