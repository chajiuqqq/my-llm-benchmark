# Preston Logan：Qwen4-35B-A3B NVFP4 / vLLM on a Single DGX Spark

来源：[GitHub 仓库](https://github.com/prestonlogan/Qwen4-35B-Single-DGX-Spark)。
整理日期：2026-12-14。**作者自报，未在本仓库复现。**

## 定位

单 GB10 上的通用方案，包含两种模式：

- **standard**：vLLM，直接加载 RadixArk NVFP4 checkpoint，并对 dense 层做 online quantization。
- **fast**：可选的 Hibana 引擎，routed experts 使用 3-bit GPTQ 权重；速度更快，但精度与 API 行为不同。

仓库抓取 commit：`5509c884b65fa7b12868db143a758c9ba4d4b0eb`（release/v1.8.1）。

## Checkpoint

| 项目 | 内容 |
|---|---|
| Target | [`RadixArk/Qwen4-35B-A3B-NVFP4`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-NVFP4) |
| 固定 revision | `7d83fac3c8f038eebf69d6373e332853fb5001a7` |
| 原生上下文 | 262K；35B total / 3B active MoE；多模态 |
| Drafter | `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`，约 0.8 GB |
| 默认在线 dense 量化 | 60 GDN + 80 shared expert projections 用 Marlin `nvfp4_weight_only`；20 attention projections 用 `fp8_per_channel`；indexer 保持 BF16 |
| 是否写派生 checkpoint | 默认不写；加载时量化 |
| KV / indexer KV | 均 FP8；默认 pool 1,893,582 tokens，约 7.2 个 262K 上下文 |
| Fast mode experts | [`prestonlogan/Qwen4-35B-A3B-Experts-W3-GPTQ-Hibana`](https://huggingface.co/prestonlogan/Qwen4-35B-A3B-Experts-W3-GPTQ-Hibana) @ `4c786e3`，约 13 GB |

## 镜像与版本

| 模式 | 运行时 | 版本 / 镜像 |
|---|---|---|
| standard | vLLM Docker Compose | `vllm/vllm-openai:qwen4-arm64-cu132@sha256:d835af2c76ac370346ada7d8e8e61152fbf0a401b03f7732be3039fb49951d67` |
| fast | Hibana 源码 + `uv sync` | [`prestonlogan/hibana`](https://github.com/prestonlogan/hibana) @ `4073e1f`；CUDA 13 toolkit；本地编译 kernels |

standard 镜像内部版本与 [FP8 方案](preston-fp8-vllm.md#镜像与版本) 相同：vLLM
`0.1.dev26393+gf247de72b`、PyTorch 2.14.0+cu132、FlashInfer 0.7.6、Triton 3.8.0。

## 部署配置：standard

```bash
cp .env.example .env
./start.sh
./tools/check.py
```

| 参数 | 默认值 |
|---|---|
| TP / PP | TP=1；PP 未显式设置 |
| Context | 262,144 |
| GPU memory utilization | 0.60 |
| KV / indexer KV | `fp8` / `fp8` |
| Engram / PLE | disk offload 开启 |
| Prefix caching | 开启 |
| FlashInfer autotune | 关闭 |
| MoE backend | `marlin` |
| Speculation | DFlash2，3 tokens，probabilistic + block rejection；draft LM head NVFP4；draft MLP/FC `nvfp4_weight_only` |
| 服务 | `0.0.0.0:8000/v1`；支持 tools、thinking、SSE、图像 |
| 离线 | 默认 0；缓存齐全后设 `HF_HUB_OFFLINE=1` |

切换到内置 MTP head：

```json
{"method":"mtp","num_speculative_tokens":1,"index_share_for_mtp_iteration":true,"draft_lm_head_quantization":"fp8"}
```

默认 FP8 KV 下 DFlash2 只能启动 3 draft tokens；8 tokens 会触发 QSA ring capacity 校验，需要同时改
`KV_CACHE_DTYPE=auto`（BF16 KV）。

## 部署配置：fast（Hibana）

```bash
echo MODE=fast >> .env
./start.sh
./tools/check.py
```

| 项目 | 设置 |
|---|---|
| Experts | 3-bit GPTQ routed experts；其余 trunk/attention/vision/drafter 复用原 checkpoint |
| Profile | Hibana `fast`；DFlash2 + n-gram drafts；NVFP4 trunk 与 NVFP4 KV |
| Sampled draft | `HIBANA_ACCEPT_SOFT=0`，精确验证 |
| Expert budget | 允许跳过低排名 experts，输出接近但不等同 full routing |
| 限制 | 不是 vLLM；flags/logs/edge cases 不同；`usage.prompt_tokens` 约为 vLLM 的两倍 |

可选 prose/image profile 使用更小 expert budget 16:64 和 sibling-leaf tree verification，但 agent 速度下降，
输出进一步偏离 full routing。

## 实测性能（作者自报）

输出 tok/s，单请求除并发行外为 1 路。v1.0.0 是原始 checkpoint 的无加速基线。

Changelog 中 standard agent 的 cold median 为 **106.49 tok/s**（mean 108.84），README Speed 表取整为 106.5；
fast agent 的 median 为 **195.77 tok/s**（mean 191.03）。长 prompt 数值报告的是 bench target size，
不是 API 实际 prompt tokens。

| Workload | 设置 | Fast | Standard | v1.0.0 | Fast speedup |
|---|---|---:|---:|---:|---:|
| Agent turns | sampled、thinking on、tools | **195.8** | 106.5 | 32.8 | 5.98× |
| Prose | T=0 | **140.5** | 95.4 | 33.5 | 4.20× |
| Code | T=0 | **175.2** | 120.4 | 33.3 | 5.27× |
| Image prose | T=0 | **151.5** | 106.0 | 33.2 | 4.56× |
| Prose | sampled，T=1.0 | **131.1** | 87.8 | 32.7 | 4.01× |
| Code | sampled，T=1.0 | **193.5** | 105.1 | 32.6 | 5.93× |
| Image prose | sampled，T=1.0 | **138.8** | 109.9 | 32.0 | 4.34× |
| 4 路并发 | sampled，合计 | **235.6** | 219.0 | 110.9 | 2.12× |
| 8 路并发 | sampled，合计 | **320.3** | 293.2 | 172.2 | 1.86× |
| 4K prompt | sampled | **237.4** | 157.3 | 未测 | — |
| 32K prompt | sampled | **171.5** | 110.3 | 未测 | — |
| 100K prompt | sampled | **144.7** | 107.4 | 未测 | — |

测量说明：v1.0.0（12-04）与 standard（12-05）在同一 Spark；fast（12-09）在 Hibana 团队借出的第二张 Spark，
bench 文件 hash 相同。fast 长 prompt 使用作者 bench 的 target size，实际 token 数约为 vLLM 的两倍。

## 实测质量（作者自报）

质量 gate 为固定测试集，不是通用 benchmark。数字均以“通过数 / 总数”表示：

| Test | v1.0.0 | Standard v1.8.0 | Fast v1.8.0 |
|---|---:|---:|---:|
| 60-step chain | 10/10 | 10/10 | 10/10 |
| Math | 5/5 | 5/5 | 5/5 |
| Code | 3/4 | 4/4 | **3/4** |
| Tool calls | 5/6 | 6/6 | **6/6** |
| Long-context needle | 3/3 | 3/3 | 3/3 |
| 300-item list copy | 6/10 | 8/10 | **28/40** |
| Thinking loops | 0 / 38 runs | 0 / 38 runs | 2 / 40 runs |

- Standard 在每项固定测试中不低于 v1.0.0。
- Fast 在工具调用和长列表复制上更好，但 code 3/4、长列表 28/40（70%），且出现 2 次 repeat loop。
- v1.7.0 fast 曾达到 code 4/4、list 31/40；v1.8.0 是回归后的结果，不能引用旧版数字代替当前版本。
- **temperature 0 不是 bit-exact**：相同 8 prompts 的两轮输出在 drafter 开/关、atomic add 开/关下均差异 7–8 条。
  作者明确说明 drafter 不是原因。

## 风险与选型

- Standard 是更稳妥的默认：官方 API 行为、vLLM 生态、无引擎切换，质量门槛清晰。
- Fast 更快，但 expert skipping 和 3-bit experts 会改变输出；不能称为严格无损。
- 若需要严格 FP8-only，应使用 [Preston FP8 方案](preston-fp8-vllm.md)，而不是本方案的 online NVFP4 dense 层。
