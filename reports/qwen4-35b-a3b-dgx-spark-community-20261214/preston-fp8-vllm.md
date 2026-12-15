# Preston Logan：Qwen4-35B-A3B FP8 on a Single DGX Spark

来源：[GitHub 仓库](https://github.com/prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark)。
整理日期：2026-12-14。**作者自报，未在本仓库复现。**

## 定位

在单张 GB10 上使用**官方 FP8 checkpoint**，保持所有权重、激活、KV cache 和 drafter 为 FP8 或 BF16，
不使用任何 4-bit 路径。默认 vLLM + DFlash2，适合需要官方权重、完整功能与较完整质量对照的场景。

仓库抓取 commit：`a58e86815e862d7aecbb29b45403b79da3627299`（release/v1.1）。

## Checkpoint

| 项目 | 内容 |
|---|---|
| Target | [`Qwen/Qwen4-35B-A3B-FP8`](https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8) |
| 固定 revision | `4d35041fcd017a5608bd83bb65388757919d029c` |
| 规模 | 约 60 GB，33 shards；35B total / 3B active MoE；原生多模态；262K 上下文 |
| Drafter | [`RadixArk/Qwen4-35B-A3B-Dflash2`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)，约 0.8 GB |
| Drafter revision | `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7` |
| Routed experts | checkpoint 原生 128×128 block FP8 |
| Online dense 量化 | 241 层：60 GDN + 80 shared expert + 20 attention + 81 hyper-connection `input_mix_weight_up`，全部 `fp8_per_block` |
| Kernel | GB10 使用 W8A16 `HummingFP8ScaledMMLinearKernel`；routed experts 使用 Marlin W8A16，`VLLM_MARLIN_USE_ATOMIC_ADD=0` |
| KV cache | 主 KV 与 indexer KV 均 FP8；pool **1,335,430 tokens**，约 5.09 个 262K 上下文 |

注意：抓取日 Hugging Face 上官方 FP8 仓库的 HEAD 已变为另一个 revision，部署时必须使用上方固定值或作者快照。

## 镜像与版本

| 项目 | 内容 |
|---|---|
| 部署 | Docker Compose，host network，`gpus: all` |
| 镜像 | `vllm/vllm-openai:qwen4-arm64-cu132` |
| 镜像 digest | `sha256:d835af2c76ac370346ada7d8e8e61152fbf0a401b03f7732be3039fb49951d67` |
| vLLM | `0.1.dev26393+gf247de72b` |
| PyTorch / CUDA | 2.14.0+cu132 / 13.2 |
| FlashInfer / Triton | 0.7.6 / 3.8.0 |
| Transformers | 5.24.1 |
| 主机 | GB10，SM121；driver 580.178.04；Linux 7.0.0-1025-nvidia，aarch64 |

`vllm/vllm-openai:qwen4` 在作者 arm64 环境解析到相同 digest，但仓库仍显式固定 arm64 tag + digest。

## 部署配置

```bash
cp .env.example .env
./start.sh
./tools/check.py
```

默认 API：`http://127.0.0.1:8000/v1`。

| 参数 | 默认值 |
|---|---|
| TP / PP | TP=1；PP 未显式设置 |
| Context | 262,144 |
| GPU memory utilization | 0.60 |
| KV / indexer KV | `fp8` / `fp8` |
| Engram / PLE | `--engram-config {"disk_offload":true}` |
| Prefix caching | 开启 |
| FlashInfer autotune | 关闭 |
| MoE backend | `marlin`，atomic add 关闭 |
| 推测解码 | DFlash2，3 draft tokens，probabilistic sampling + block rejection |
| Draft LM head | FP8；词表裁剪到 65,536；draft MLP `fp8_per_block` |
| 服务参数 | `--trust-remote-code --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4` |
| 离线 | 默认 `HF_HUB_OFFLINE=0`；权重齐全后可设 1 |

### Speculative config

```json
{"method":"dflash","model":"<DFLASH_MODEL>","num_speculative_tokens":3,"draft_sample_method":"probabilistic","rejection_sample_method":"block","draft_lm_head_quantization":"fp8","quantization_config":{"targets":{"re:.*\\.mlp\\.(gate_up_proj|down_proj)$":"fp8_per_block","re:.*\\.fc$":"fp8_per_block"}}}
```

### 回到 stock FP8 对照

```bash
SPECULATIVE_CONFIG=off \
TARGET_QUANTIZATION_CONFIG=off \
KV_CACHE_DTYPE=auto \
INDEXER_KV_DTYPE=bf16 \
MOE_BACKEND=auto \
ENABLE_PREFIX_CACHING=0 \
./start.sh
```

## 实测性能（作者自报）

2026-12-05，冷重启后测量；单请求除特别注明外为 1 路。Stock FP8（F00）是同一官方 checkpoint，
BF16 KV、无 speculation、无 online quantization。

| Workload | 设置 | v1.1.0 | Stock F00 | Speedup |
|---|---|---:|---:|---:|
| Agent turns | sampled、thinking on、tool calls | **80.4** | 30.1 | 2.67× |
| Prose | temperature 0 | **74.7** | 30.7 | 2.43× |
| Code | temperature 0 | **95.4** | 30.6 | 3.12× |
| Image prose | temperature 0 | **82.8** | 30.5 | 2.71× |
| Prose | sampled，T=1.0 | **73.0** | 29.9 | 2.44× |
| Code | sampled，T=1.0 | **82.1** | 29.8 | 2.75× |
| Image prose | sampled，T=1.0 | **78.2** | 29.8 | 2.62× |
| 4 路并发 | sampled，合计 | **160.4** | 79.9 | 2.01× |
| 8 路并发 | sampled，合计 | **206.1** | 113.9 | 1.81× |
| 4K prompt | 4,008 tokens，sampled | **107.8** | 29.3 | 3.68× |
| 32K prompt | 32,004 tokens，sampled | **80.9** | 29.5 | 2.74× |
| 100K prompt | 99,949 tokens，sampled | **92.9** | 29.1 | 3.19× |

单位均为输出 tok/s。prose/code/image 使用 `bench_quick.py` 首轮中位数；agent 使用 8 轮多轮工具调用，
80.4 是 cold median（changelog 精确值 80.37，mean 81.44）；长 prompt 报告 API 实际 prompt tokens。
4/8 路并发在 changelog 中给出 Compose verify 值 158.7 / 208.9，README 表则保留 160.4 / 206.1。

## 实测质量（作者自报）

Graded gate v2，对照为冻结的 stock FP8 `bench/fp8_f00_quality_v2_ref.json`：
**PASS，35/38 ok，对照亦 35/38；0 regressions、0 warnings、38 轮中 0 thinking loops。**

| Test | v1.1.0 | F00 |
|---|---:|---:|
| 60-step chain | 10/10 | 10/10 |
| Math | 5/5 | 5/5 |
| Code | 4/4 | 4/4 |
| Tool calls | 6/6 | 6/6 |
| Long-context needles | 3/3 | 3/3 |
| 300-item list copy | 7/10（score 0.3617） | 7/10（score 0.3340） |

另报告 9/9 功能检查、8/8 realistic tool calls 通过。

### 重复性与边界

- **短 prompt**：v1.1.0 默认 Marlin 路径在 temperature 0 下只有 4/8 bit-exact repeat；这是相对 v1.0.0 Triton
  8/8 的明确性能/确定性取舍。需要确定性时用 `MOE_BACKEND=triton`、清空 `VLLM_DISABLED_KERNELS` 并改回
  `fp8_per_channel`。
- **长 prompt**：即使 Triton，warm prefix-cache hit 与 cold prefill 在 temperature 0 下也可能不同；作者观察到
  23.9K-token prompt 的差异，归因于 hybrid prefix cache 分页和 QSA indexer reduction order。
- **DFlash2 on/off**：M=4 verify 与 M=1 decode 不是 batch-invariant，3/8 short prompts 输出一致；不能仅凭
  temperature 0 的文本差异判断 drafter 是否改变分布。
- 没有公开标准 benchmark 分数；gate 的通过不代表所有任务无损。
