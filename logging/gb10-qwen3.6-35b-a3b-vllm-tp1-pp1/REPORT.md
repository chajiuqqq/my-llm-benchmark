# Qwen3.6-35B-A3B (NVFP4-Fast + MTP2) — NVIDIA GB10 基础性能测试报告

日期：2026-11-18（Asia/Taipei）。服务地址：`http://192.168.39.82:8000`（主机 `pindev@192.168.39.82` / `aitopatom-ae7f`）。

![Qwen3.6-35B-A3B GB10 性能实测卡](cards/qwen36-35b-a3b-gb10-performance-card.png)

> 可编辑性能卡源码：[qwen36-35b-a3b-gb10-performance-card.html](cards/qwen36-35b-a3b-gb10-performance-card.html)

---

## 1. 结论摘要

本次使用 [`deployments/benchmark/run.py`](../benchmark/run.py) 流程与 `llm_decode_bench.py` v0.7.9（单轮、容器内 loopback 客户端）对 `http://192.168.39.82:8000` 上的 **Qwen/Qwen3.6-35B-A3B（NVFP4-Fast + MTP2）** 完成了 `0–256K` 上下文 × `1–8` 并发稳态 Decode 基准与冷 Prefill TTFT 实测，并全程以 1 Hz 采集了 GPU/统一内存/温度/功耗/频率遥测（共 1,745 秒样本，耗时约 29.1 分钟）。

> **重要前提（配置变更说明）**：测试前检查发现该 NIM 镜像内置配方 `/opt/nim/nvfp4_fast-mtp.yaml` 默认设置 `max_num_seqs: 1`（仅允许单请求串行执行，尽管 KV 预算高达 3.95M tokens）。经用户确认后，**仅将 `max_num_seqs` 放开为 `16`**（通过 `NIM_RECIPE_CONFIG_FILE=/opt/nim/.cache/nvfp4_fast-mtp-seq16.yaml` 覆盖，其余模型、量化、MTP-2、`gpu_memory_utilization=0.6` 与 `max_model_len=262144` 完全保持不变）并重启容器后再测真实 1–8 并发。

| 维度 | 核心实测结果 |
|---|---|
| **短提示 Decode（0K，77 tok）** | C1 **72.43 tok/s**（单路 73.00，TPOT 13.70 ms）→ C8 **302.36 tok/s**（单路 38.41，TPOT 26.04 ms，**4.17×** 并发扩展） |
| **长上下文 Decode（128K，131,072 tok）** | C1 **56.32 tok/s** → C8 **200.48 tok/s**（单路 25.58，TPOT 39.21 ms，较 0K 下降 33.7%） |
| **256K 上限 Decode（实测 248,180 tok ≈ 242.4K）** | C1 **49.39 tok/s** → C8 **161.84 tok/s**（单路 20.35，TPOT 49.56 ms，较 0K 保持 **53.5%** 吞吐） |
| **冷 Prefill TTFT（C1，无前缀缓存命中）** | 0K（77 tok）**0.119 s** → 4K **0.680 s**（6,136 tok/s）→ 8K **1.397 s** → 32K **6.619 s**（4,880 tok/s）→ 128K **47.955 s**（2,684 tok/s）→ ~242K **146.654 s**（1,693 tok/s） |
| **MTP-2 推测解码** | 全程 45,512 次 draft，pos0 接受率 **75.78%**、pos1 **53.05%**、总接受率 **64.41%**，有效接受长度 **2.17–2.37 tok/step**（全程均值 2.29） |
| **显存 / 统一内存占用** | 121.62 GiB OS 统一内存中：模型权重 **22.15 GiB** + KV 池 **45.54 GiB**（3,932,160 tokens / 15.00× @ 256K）；`VLLM::EngineCore` 峰值 **71.32 GiB**，整机内存峰值 **83.49 GiB**（余量 **38.13 GiB**），全程 **0 抢占 / 0 OOM / 0 错误** |
| **温度、功耗与能效** | 空载 **35.0 °C / 10.1 W**；0K C8 稳态仅 **46.4 °C / 28.4 W**（能效 **10.66 tok/J**）；256K C8 均功耗 **73.0 W**；冷 Prefill / 256K 预热峰值 **78 °C（SoC 89.9 °C）/ 96.8 W**；全程 GPU 总耗电仅 **26.33 Wh**（94.8 kJ） |

---

## 2. 硬件与系统环境

完整采集证据见 [evidence/hardware.txt](evidence/hardware.txt)。

| 项目 | 规格 / 实测值 |
|---|---|
| 整机型号 | **GIGABYTE AI TOP ATOM**（版本 `B.1`，主板 `GIGABYTE P4242`） |
| GPU / SoC | **1 × NVIDIA GB10**（Blackwell 架构，PCIe `0000000F:01:00.0`，标称最高核心频率 `3,003 MHz`，TP=1） |
| CPU | **20 核 ARM Grace**（`aarch64`，1 NUMA 节点：`10 × Cortex-X925 @ 3.90 GHz` + `10 × Cortex-A725 @ 2.81 GHz`，L2 25 MiB，L3 24 MiB） |
| 统一内存 | **128 GB LPDDR5X 统一内存**（Linux `MemTotal` 可见 **121.62 GiB** / `130,591,662,080 B`，Swap 16.0 GiB 几乎未用） |
| 操作系统与内核 | Ubuntu 24.04.5 LTS（Noble Numbat），内核 `7.0.0-1025-nvidia`（aarch64） |
| NVIDIA 驱动 / CUDA | Driver `580.178.04`，`nvidia-smi` 报 CUDA `13.0`（容器内 PyTorch `2.11.0+cu130`） |
| 桌面环境背景负载 | 主机运行 GNOME 桌面（Xorg / gnome-shell / Firefox 等），占 GPU 内存约 `571–621 MiB`（`0.56–0.61 GiB`） |

---

## 3. 模型、NIM 容器与配置

原始容器配置见 [evidence/original-container-inspect.json](evidence/original-container-inspect.json)，原启动日志见 [evidence/original-startup.log](evidence/original-startup.log)，放开并发后的启动日志见 [evidence/seq16-startup.log](evidence/seq16-startup.log)。

| 项目 | 值 |
|---|---|
| 容器名与镜像 | `nim-qwen3.6-35b-a3b-spark` · `resource.turingcm.com/spark/qwen3.6-35b-a3b-spark:latest` |
| NIM 版本 / 引擎 | NIM `1.7.0-variant`（API `3.1.0`，`nimlib 0.18.1`），后端 **vLLM `0.24.0`**（V1 Engine，`vllm/vllm-openai:v0.24.0-ubuntu2404`） |
| 模型身份 | `Qwen/Qwen3.6-35B-A3B`（架构 `Qwen3_5MoeForConditionalGeneration` + `Qwen3_5MoeMTP`，混合 Gated DeltaNet + Attention MoE） |
| Checkpoint 来源 | `modelscope://unsloth/Qwen3.6-35B-A3B-NVFP4-Fast:04147e3a15e9a1adb6d45fd7ee907b6b9d4be033`（5 个 safetensors 分片，共 22.02 GiB 磁盘 / 22.15 GiB 加载占用） |
| 选中 NIM Profile | `271fe9451edab1e935c63f7bc412a7b0f15418866b4e22bc4cea38c7bf35d03f`（`gpu=gb10, llm_engine=vllm, precision=nvfp4_fast, recipe=mtp, tp=1`） |
| 算子与加速后端 | NVFP4 GEMM：`FlashInferCutlassNvFp4LinearKernel`；NVFP4 MoE：`FLASHINFER_CUTLASS`；FP8 线性层：`CutlassFP8ScaledMMLinearKernel`；GDN Prefill：`Triton/FLA`；Attention：`FLASHINFER`；Sampler：`FlashInfer`；`torch.compile` + `PIECEWISE` CUDA Graph（15 档 `1..96`） |
| 核心引擎参数 | `max_model_len=262144`、`max_num_batched_tokens=8192`、`gpu_memory_utilization=0.6`、`enable_prefix_caching=True`、`enable_chunked_prefill=True`、`mamba_cache_mode=align`、`speculative_config={method: mtp, num_speculative_tokens: 2}`、`reasoning_parser=qwen3`、`tool_call_parser=qwen3_coder` |
| **本次唯一改动** | `max_num_seqs`: **`1` → `16`**（通过 `-e NIM_RECIPE_CONFIG_FILE=/opt/nim/.cache/nvfp4_fast-mtp-seq16.yaml` 注入） |
| 启动与 KV 分配 | 权重加载 149.33 s（22.15 GiB），引擎初始化 124.89 s（编译 50.04 s）；可用 KV Cache **45.54 GiB**（`3,932,160` tokens，`262,144` 上下文理论最大并发 **15.00×**，较 `max_num_seqs=1` 时的 45.78 GiB / 3,951,435 tokens 仅因多捕获 15 档 CUDA Graph 减少 0.24 GiB） |

---

## 4. 测试工具、脚本适配与口径说明

1. **编排脚本**：使用 [`deployments/benchmark/run.py`](../benchmark/run.py)（新增向后兼容的 `--contexts`、`--prefill-contexts`、`--phase-file` 可选参数，原有 3 项单元测试扩展后全部通过）与 [`deployments/benchmark/summarize.py`](../benchmark/summarize.py)。
2. **压测客户端**：基于仓库内 `llm_decode_bench.py` v0.7.9 复制至 [bench-client/llm_decode_bench.py](bench-client/llm_decode_bench.py)，放入容器挂载目录 `/opt/nim/.cache/bench/` 以 **loopback（`http://127.0.0.1:8000`）** 执行，消除局域网抖动；仅做 3 处最小化 NIM 适配：
   - `/metrics` 返回 404 时回退至 NIM 的 `/v1/metrics`（完整采集 `vllm:*` 并发、队列、KV 与 MTP 指标）；
   - `/tokenize` 返回 404 时回退至 NIM 的 `/v1/messages/count_tokens`（实测 3,515 token 样例与 `/v1/chat/completions` 返回的 `usage.prompt_tokens` 逐 token 完全一致）；
   - 将原脚本第 15623 行硬编码的 `max_prefill = min(131072, ...)` 放开至 `server_context_length - 64`，以支持 256K 档位冷 Prefill。
3. **测试矩阵与窗口**：**单轮（`--rounds 1`，非多轮中位数）**；Decode 覆盖 `0 / 4K / 32K / 128K / 256K上限` × 并发 `1, 2, 4, 8`，每上下文预热 15 s，每并发全并发就绪后测量 30 s，`temperature=1`、`respect EOS`、`max_tokens=8192`、`kv_budget=3,932,160`；冷 Prefill 单独运行 `--prefill-only --prefill-contexts 4k,8k,32k,128k,252928 --prefill-duration 30 --prefill-metric client`（C1、每次请求独立前缀避免前缀缓存命中）。
4. **256K 场景输入长度与 `summarize.py` 容差说明（重要）**：
   - 模型总上限为 `262,144` tokens；为给输出预留 `max_tokens=8192` 与 `1024` 校准余量，`256K` 场景的输入目标设定为 **`252,928` tokens（~247K）**，**并非完整 262,144-token 输入**。
   - 校准 `252,928` 时，`llm_decode_bench.py` 二分搜索的初始上界 `high = ctx × 8`（约 202 万字符、超 320K tokens）触发了 NIM `/v1/messages/count_tokens` HTTP 500，客户端自动回退为 8K 单点标定（`6.20 chars/token`），最终实测 `usage.prompt_tokens` 为 **248,180 tokens（242.4 Ki）**（Decode）与 **248,225 tokens（242.4 Ki）**（Prefill）。
   - 该值较目标 `252,928` 偏低 `-1.88%`，超出 `summarize.py` 默认的 `±0.5%` exact-target 严格容差，因此原始 [summary.md](results/run-20261118-seq16/summary.md) 将 256K 四格标为 `INVALID`（原因仅为 `observed input outside exact-target tolerance`）。这 4 个格子本身均为 **0 错误、0 循环、100% 有效并发（1/2/4/8）**，原始数值完整保留在 [samples.csv](results/run-20261118-seq16/samples.csv) 与 [decode-256k.json](results/run-20261118-seq16/decode-256k.json)，下表按**实测输入 `248,180` tokens**如实展示。
5. **前缀缓存口径区分**：服务默认开启 `enable_prefix_caching=True`。稳态 Decode 同一上下文内后续请求会共享填充前缀，因此 Decode 表中的 `TTFT p50` 为**热前缀场景**延迟，远低于冷 Prefill；真实冷启动首字延迟请以第 6 节冷 Prefill 为准。

---

## 5. Decode 并发与上下文性能实测

原始汇总：[summary.md](results/run-20261118-seq16/summary.md) · [samples.csv](results/run-20261118-seq16/samples.csv) · [decode.json](results/run-20261118-seq16/decode.json) · [decode-4k.json](results/run-20261118-seq16/decode-4k.json) · [decode-32k.json](results/run-20261118-seq16/decode-32k.json) · [decode-128k.json](results/run-20261118-seq16/decode-128k.json) · [decode-256k.json](results/run-20261118-seq16/decode-256k.json)。

| 场景 | 目标输入 | 实际输入 (usage) | 并发 | 合计 TPS (tok/s) | 单请求 TPS (tok/s) | TPOT avg (ms) | TPOT p50 / p90 (ms) | 窗口 TTFT p50 (ms) | Verifier steps/s | MTP 接受长度 | 有效并发 | 合计 TPS vs 0K | TPOT vs 0K |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **0K** | 0 | 77 | 1 | **72.43** | 73.00 | 13.70 | 13.70 / 13.70 | 118.5 | 31.9 | 2.27 | 1.0 | — | — |
| **0K** | 0 | 77 | 2 | **116.02** | 58.28 | 17.16 | 17.16 / 17.19 | 1,519.4 | 52.4 | 2.22 | 2.0 | — | — |
| **0K** | 0 | 77 | 4 | **181.79** | 45.71 | 21.89 | 22.08 / 22.30 | 1,216.6 | 80.6 | 2.26 | 4.0 | — | — |
| **0K** | 0 | 77 | 8 | **302.36** | 38.41 | 26.04 | 25.99 / 26.65 | 1,481.3 | 133.9 | 2.26 | 8.0 | — | — |
| **4K** | 4,096 | 4,096 | 1 | **69.14** | 69.69 | 14.35 | 14.35 / 14.35 | 719.6 | 31.9 | 2.17 | 1.0 | -4.5% | +4.8% |
| **4K** | 4,096 | 4,096 | 2 | **114.12** | 57.79 | 17.31 | 17.31 / 17.42 | 1,356.8 | 51.5 | 2.21 | 2.0 | -1.6% | +0.9% |
| **4K** | 4,096 | 4,096 | 4 | **175.72** | 44.59 | 22.43 | 22.42 / 22.95 | 2,764.7 | 78.9 | 2.23 | 4.0 | -3.3% | +2.5% |
| **4K** | 4,096 | 4,096 | 8 | **292.28** | 36.43 | 27.48 | 27.39 / 28.74 | 4,935.8 | 128.8 | 2.27 | 8.0 | -3.3% | +5.5% |
| **32K** | 32,768 | 32,768 | 1 | **66.53** | 66.98 | 14.93 | 14.93 / 14.93 | 920.8 | 30.5 | 2.18 | 1.0 | -8.1% | +9.0% |
| **32K** | 32,768 | 32,768 | 2 | **113.01** | 57.16 | 17.50 | 17.50 / 17.52 | 1,675.9 | 50.0 | 2.26 | 2.0 | -2.6% | +2.0% |
| **32K** | 32,768 | 32,768 | 4 | **167.43** | 42.47 | 23.55 | 23.58 / 23.94 | 3,278.4 | 74.3 | 2.25 | 4.0 | -7.9% | +7.6% |
| **32K** | 32,768 | 32,768 | 8 | **264.32** | 33.35 | 30.03 | 29.70 / 31.23 | 5,534.8 | 117.5 | 2.25 | 8.0 | -12.6% | +15.3% |
| **128K** | 131,072 | 131,072 | 1 | **56.32** | 57.00 | 17.54 | 17.54 / 17.54 | 2,424.8 | 25.5 | 2.21 | 1.0 | -22.2% | +28.1% |
| **128K** | 131,072 | 131,072 | 2 | **92.55** | 47.21 | 21.18 | 21.18 / 21.24 | 4,461.5 | 42.6 | 2.17 | 2.0 | -20.2% | +23.4% |
| **128K** | 131,072 | 131,072 | 4 | **140.81** | 35.62 | 28.09 | 28.05 / 28.83 | 8,573.7 | 61.2 | 2.30 | 4.0 | -22.5% | +28.3% |
| **128K** | 131,072 | 131,072 | 8 | **200.48** | 25.58 | 39.21 | 38.51 / 41.23 | 6,897.0 | 88.2 | 2.27 | 8.0 | -33.7% | +50.6% |
| **256K上限*** | 252,928 | 248,180 | 1 | **49.39** | 50.06 | 19.98 | 19.98 / 19.98 | 4,284.5 | 22.3 | 2.21 | 1.0 | -31.8% | +45.8% |
| **256K上限*** | 252,928 | 248,180 | 2 | **82.45** | 41.90 | 23.87 | 23.87 / 24.21 | 7,953.5 | 37.1 | 2.22 | 2.0 | -28.9% | +39.1% |
| **256K上限*** | 252,928 | 248,180 | 4 | **110.68** | 28.19 | 35.56 | 34.85 / 37.62 | 15,052.6 | 50.5 | 2.19 | 4.0 | -39.1% | +62.4% |
| **256K上限*** | 252,928 | 248,180 | 8 | **161.84** | 20.35 | 49.56 | 47.99 / 54.54 | 12,188.5 | 68.4 | 2.37 | 8.0 | -46.5% | +90.3% |

*\* 256K 上限场景实测输入 248,180 tokens（~242.4K），见第 4 节说明；全部 20 格 `num_errors=0`、`loop_detected=False`、`avg_queue_reqs=0.0`。*

**关键观察**：
- **高并发扩展线性度优异**：得益于 MoE 稀疏激活（35B 总参 / 3B 激活）与 NVFP4-Fast 权重压缩，GB10 在 `C1 → C8` 之间仍处于带宽/权重读取主导区，0K 合计吞吐由 `72.43` 提升至 `302.36 tok/s`（**4.17×**），此时单路仍有 `38.41 tok/s`（流畅阅读速度）。
- **混合线性注意力架构的长上下文抗衰减优势**：Qwen3.6-35B-A3B 大量采用 Gated DeltaNet 线性注意力层（恒定状态大小）+ 少量全注意力层；因此在 **32K** 长度下 C1 仅衰减 8.1%、C8 仅衰减 12.6%，即便拉满至 **~242K × 8 并发**，单请求速度仍保持 **20.35 tok/s**（合计 **161.84 tok/s**）。
- **MTP-2 收益稳定**：无论上下文从 77 增长到 248K 还是并发从 1 增长到 8，有效接受长度稳定在 **2.17–2.37 tok/step**，说明 MTP-2 推测解码在全矩阵下持续贡献超过 2× 的每步产出。

---

## 6. 冷 Prefill TTFT 与输入吞吐实测

原始文件：[prefill.json](results/run-20261118-seq16/prefill.json) · [prefill.log](results/run-20261118-seq16/prefill.log)。采用单并发（C1）、`max_tokens=1`、每次样本随机前缀（零前缀缓存命中），按客户端观测 `prompt_tokens / TTFT` 计算。

| 档位 | 目标输入 | 实际输入 (`usage.prompt_tokens`) | 样本数 | 冷 Prefill TTFT (s) | 冷 Prefill 吞吐 (tok/s) | 备注 |
|---|---:|---:|---:|---:|---:|---|
| **0K（参考）** | 0 | 77 | 1 | **0.119 s** (118.5 ms) | — | 取自 `decode.json` C1 首个请求 TTFT p50 |
| **4K** | 4,096 | 4,170 | 30 | **0.680 s** (680 ms) | **6,136** | 30 秒窗口中位数 |
| **8K** | 8,192 | 8,192 | 20 | **1.397 s** | **5,863** | 30 秒窗口中位数 |
| **32K** | 32,768 | 32,300 | 5 | **6.619 s** | **4,880** | 30 秒窗口中位数 |
| **128K** | 131,072 | 128,717 | 1 | **47.955 s** | **2,684** | 单次耗时超 30s 窗口，实采 1 样本 |
| **256K上限*** | 252,928 | 248,225 | 1 | **146.654 s** | **1,693** | 约 2 分 27 秒，单次耗时超 30s 窗口，实采 1 样本 |

**关键观察**：
- `4K → 8K → 32K` 段，冷 Prefill 吞吐维持在 **4,880–6,136 tok/s**，TTFT 近似线性增长（0.68 s → 1.40 s → 6.62 s）。
- 进入 `128K → ~242K` 后，全注意力层的 $O(N^2)$ 计算量成为瓶颈，吞吐回落至 **2,684 → 1,693 tok/s**，~242K 冷首字延迟约 **146.7 s**。
- 对比第 5 节热前缀场景（128K Decode C1 TTFT p50 为 `2.42 s`、~242K 为 `4.28 s`），开启 `enable_prefix_caching=True` 对多轮对话/Agent 长系统提示具有数十倍的 TTFT 收益。

---

## 7. 显存 / 统一内存占用与 KV 缓存分析

NVIDIA GB10 采用 CPU/GPU 共享的 **128 GB LPDDR5X 统一内存**（`nvidia-smi` 设备级 `Memory-Usage` 显示 `Not Supported`，需结合进程级 `nvidia-smi` 与 Linux `/proc/meminfo` 联合观测）。

| 内存项 | 占用量 (GiB) | 占 OS 总内存 (121.62 GiB) | 来源与说明 |
|---|---:|---:|---|
| **模型权重加载**（NVFP4-Fast + MTP） | **22.15 GiB** | 18.2% | 启动日志 `Model loading took 22.15 GiB`（含主模型与 MTP 共享 embedding/lm_head） |
| **KV Cache 预分配池** | **45.54 GiB** | 37.4% | `gpu_memory_utilization=0.6`；容量 **3,932,160 tokens**（`262,144` 上下文 **15.00×** 并发，`block_size=2128`） |
| **vLLM 运行时 / 激活 / CUDA Graph** | **3.63 GiB** | 3.0% | `VLLM::EngineCore` 峰值 `71.32 GiB` (`73,032 MiB`) − 权重 `22.15` − KV `45.54`；初始空载为 `69.52 GiB` (`71,184 MiB`)，跑完长上下文后稳定在 `71.32 GiB` 无持续增长 |
| **vLLM 进程 GPU 显存总计（峰值）** | **71.32 GiB** | **58.6%** | `nvidia-smi` 进程 `VLLM::EngineCore` 实测峰值 `73,032 MiB` |
| 桌面 GUI + 系统进程 | **12.17 GiB** | 10.0% | 含桌面 GPU 进程（Xorg/GNOME/Firefox）约 `0.56–0.61 GiB` 及 OS 进程 |
| **整机统一内存峰值已用** | **83.49 GiB** | **68.6%** | `/proc/meminfo`：`MemTotal - MemAvailable` 全程最高值 |
| **剩余可用统一内存（最低余量）** | **38.13 GiB** | **31.4%** | 全程剩余超 38 GiB 缓冲空间，满足原配方为视觉/视频解码预留 headroom 的设计意图 |

**KV Cache 实测利用率**：
- `0K` C8 峰值 `3.92%`；`32K` C8 峰值 `5.00%`；`128K` C8 峰值 `7.36%`；`256K (~242K)` C8（共享前缀）峰值 **`9.96%`**；冷 Prefill `~242K` C1 峰值 **`6.33%`**（与 `248,225 / 3,932,160 = 6.31%` 吻合）。
- 全程 `vllm:num_preemptions_total = 0`，容器 `RestartCount = 0`、`OOMKilled = false`。

---

## 8. 温度、功耗、频率与能效比实测遥测

原始 1 Hz 遥测数据见 [gpu-telemetry.csv](results/run-20261118-seq16/gpu-telemetry.csv)（共 1,745 行），运行前后 Prometheus 计数见 [evidence/metrics-seq16-idle.prom](evidence/metrics-seq16-idle.prom) 与 [evidence/metrics-seq16-post.prom](evidence/metrics-seq16-post.prom)。

### 8.1 分阶段温度、功耗与频率汇总

| 阶段 | 采样时长 (s) | GPU 温度 均 / 峰 (°C) | SoC acpitz 峰值 (°C) | GPU 功耗 均 / 峰 (W) | GPU 频率 均 / 峰 (MHz) | GPU 利用率 均 / 峰 (%) | vLLM 显存峰值 (GiB) | KV 占用峰值 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **空载基线（压测前）** | 11 | 35.0 / 35 | 36.8 | 10.1 / 10.2 | 2,411 / 2,411 | 0 / 0 | 70.27 | 0.00 |
| **Decode 0K（77 tok）** | 180 | 43.2 / 47 | 50.9 | 23.4 / 29.4 | 2,407 / 2,411 | 82 / 95 | 70.28 | 3.92 |
| **Decode 4K** | 187 | 46.3 / 53 | 54.7 | 25.8 / 44.6 | 2,402 / 2,411 | 85 / 96 | 71.32 | 4.95 |
| **Decode 32K** | 207 | 49.6 / 64 | 67.0 | 32.7 / 74.6 | 2,397 / 2,411 | 82 / 96 | 71.32 | 5.00 |
| **Decode 128K** | 303 | 60.5 / 73 | 82.2 | 57.4 / 94.4 | 2,354 / 2,405 | 87 / 96 | 71.32 | 7.36 |
| **Decode 256K上限（~242K）** | 532 | 68.9 / **78** | **89.9** | 74.4 / **96.8** | 2,313 / 2,463 | 89 / 96 | 71.32 | **9.96** |
| **冷 Prefill（4K–242K）** | 315 | 66.1 / **78** | 89.1 | 69.8 / 96.5 | 2,329 / 2,411 | 84 / 95 | 71.32 | 6.33 |
| **全程活动负载（Util>10%）** | 1,576 | 60.5 / **78** | **89.9** | 58.4 / **96.8** | 2,348 / 2,463 | 94 / 96 | 71.32 | 9.96 |
| 压测后冷却（后 10s） | 10 | 57.7 / 61 | 68.6 | 13.0 / 13.6 | 2,398 / 2,398 | 3 / 3 | 71.32 | 0.00 |

### 8.2 按并发拆解稳态 Decode 功耗与能效（tok/J）

| 场景 × 并发 | 合计输出 TPS | 稳态 GPU 均功耗 (W) | 稳态 GPU 均温度 (°C) | 输出能效比 (tok/J) |
|---|---:|---:|---:|---:|
| **0K × C1** | 72.43 | 22.17 | 40.8 | **3.27 tok/J** |
| **0K × C2** | 116.02 | 24.32 | 43.6 | **4.77 tok/J** |
| **0K × C4** | 181.79 | 25.94 | 45.2 | **7.01 tok/J** |
| **0K × C8** | 302.36 | 28.35 | 46.4 | **10.66 tok/J** |
| **~242K × C1**（含长 prefill/warmup） | 49.39 | 81.36* | 70.9 | — |
| **~242K × C2** | 82.45 | 58.01 | 64.0 | **1.42 tok/J** |
| **~242K × C4** | 110.68 | 62.36 | 65.8 | **1.77 tok/J** |
| **~242K × C8** | 161.84 | 72.95 | 68.3 | **2.22 tok/J** |

*\* `~242K × C1` 窗口包含较长时间的单路 242K 首轮 prefill 与 warmup（高算力 ~90–96 W），故均值高于后续共享前缀的 C2/C4/C8。*

**热与功耗特征总结**：
- **显著的“Decode 省电、Prefill 满载”双态特征**：短上下文 Decode 主要受限于 LPDDR5X 内存带宽，GPU 算力单元远未打满，哪怕 8 并发输出 `302.36 tok/s` 时 GPU 功耗也仅 **28.4 W**、温度 **46.4 °C**（能效高达 **10.66 tok/J**）。
- 进入 128K/242K 长上下文及冷 Prefill 后，计算密度大幅上升，GPU 功耗拉升至 **90–96.8 W**，GPU 温度最高 **78 °C**（SoC 封装传感器峰值 **89.9 °C**），频率从 `2,411 MHz` 平滑回落至 `2,151–2,329 MHz`，全程未出现异常掉速或宕机。
- 全程 29.1 分钟累计处理 `9,601,761` prompt tokens、生成 `104,308` completion tokens，GPU 累计能耗 `94,772.81 J`（仅 **26.33 Wh**）。

---

## 9. 产物索引与复现

- **性能对比卡（HTML / PNG）**：
  - [cards/qwen36-35b-a3b-gb10-performance-card.html](cards/qwen36-35b-a3b-gb10-performance-card.html)
  - [cards/qwen36-35b-a3b-gb10-performance-card.png](cards/qwen36-35b-a3b-gb10-performance-card.png)
  - 生成脚本：[generate_card.py](generate_card.py)
- **原始基准产物（`results/run-20261118-seq16/`）**：
  - 计划与汇总：[manifest.json](results/run-20261118-seq16/manifest.json)、[samples.csv](results/run-20261118-seq16/samples.csv)、[summary.md](results/run-20261118-seq16/summary.md)
  - Decode 原始数据：[decode.json](results/run-20261118-seq16/decode.json)、[decode-4k.json](results/run-20261118-seq16/decode-4k.json)、[decode-32k.json](results/run-20261118-seq16/decode-32k.json)、[decode-128k.json](results/run-20261118-seq16/decode-128k.json)、[decode-256k.json](results/run-20261118-seq16/decode-256k.json)
  - 冷 Prefill 原始数据：[prefill.json](results/run-20261118-seq16/prefill.json)、[prefill.log](results/run-20261118-seq16/prefill.log)
  - 1 Hz 硬件遥测：[gpu-telemetry.csv](results/run-20261118-seq16/gpu-telemetry.csv)
- **客户端与证据**：
  - NIM 适配客户端：[bench-client/llm_decode_bench.py](bench-client/llm_decode_bench.py)、[bench-client/telemetry_sampler.py](bench-client/telemetry_sampler.py)
  - 主机与容器证据：[evidence/hardware.txt](evidence/hardware.txt)、[evidence/seq16-startup.log](evidence/seq16-startup.log)、[evidence/original-startup.log](evidence/original-startup.log)、[evidence/metrics-seq16-idle.prom](evidence/metrics-seq16-idle.prom)、[evidence/metrics-seq16-post.prom](evidence/metrics-seq16-post.prom)
