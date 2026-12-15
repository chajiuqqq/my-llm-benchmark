# tonyd2wild：Qwen4-35B-A3B FP8 / NVFP4 / TensorFold on DGX Spark

来源：[GitHub 仓库](https://github.com/tonyd2wild/Qwen4-35B-A3B-DGX-Spark)。
整理日期：2026-12-14。**作者自报，未在本仓库复现。**

## 定位

同一张 GB10 上的多引擎 A/B，包含 vLLM FP8/NVFP4、SGLang FP8/NVFP4 + DFlash2，以及
TensorFold NVFP4 + DFlash2 的四个 profile。核心贡献是：

- FP8 n-gram/Engram 表的 RAM vs SSD 放置对 KV pool 的影响。
- GB10 上 MTP=1 优于 MTP=3 的实测。
- TensorFold 上不改变权重的 lossless 调优，以及 MXFP8 dense hybrid 的速度/精度取舍。

仓库抓取 commit：`d7c3e1bf7fcf55a54570e03f47ed7ad4f0d4e986`。

## Checkpoint

| 用途 | Checkpoint | 说明 |
|---|---|---|
| FP8 target | [`Qwen/Qwen4-35B-A3B-FP8`](https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8) | 60.2 GB，33 shards |
| NVFP4 target | [`RadixArk/Qwen4-35B-A3B-NVFP4`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-NVFP4) | 46.9 GB，11 shards；routed experts NVFP4 W4A4，PLE FP8，其余 BF16 |
| Drafter | [`RadixArk/Qwen4-35B-A3B-Dflash2`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2) | 0.75 GB；模型卡未列许可证 |
| TF `fast` | 由 `tensorfold/mx8_convert.py --shared` 生成 | 320 个 dense tensors 转 MXFP8；2.65 → 1.37 GiB，新增约 1.4 GB shard |
| TF `head` | `--head-only` | 仅 `lm_head` 转 MXFP8；0.95 → 0.49 GiB |
| TF `fast-plus` | `--fast-plus` | 563 tensors（dense + `lm_head` + hyper-connections）；4.23 → 2.18 GiB |

`fast` / `fast-plus` 是改变权重的衍生 checkpoint；`lossless` / `head` 仍基于 RadixArk 权重，
其中 `head` 只量化输出头。

## 镜像与版本

| 引擎 | 部署方式 | 版本 |
|---|---|---|
| vLLM FP8/NVFP4 | Docker | `vllm/vllm-openai:qwen4` @ `sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286`，26.7 GB |
| SGLang FP8/NVFP4 | venv 源码安装 | PR #55182 head `b69214f35`；torch 2.14.1+cu130、FlashInfer 0.7.4、sglang-kernel 0.4.11、Transformers 5.19.0、Triton 3.8.0 |
| TensorFold | 源码构建 | TensorFold 1.3.8 @ `c05d9ff3` + keys recipe 四补丁（recipe `439809d`）；Zig 0.17.0；`-Dsm=121 -Dflashnext-shape=a3b`；XGrammar 0.2.8 |

主机：GB10 / SM121 / aarch64，121.6 GiB unified memory，driver 580.178.04，Ubuntu 24.04.5，
kernel 7.0.0-1025-nvidia，Docker 29.6.2。vLLM 镜像内为 vLLM `0.1.dev26393+gf247de72b`、
torch 2.14.0+cu132、Transformers 5.24.1、FlashInfer 0.7.6、Python 3.14。

## 部署配置：vLLM FP8 / NVFP4

```bash
./launch/context.sh                    # FP8 CONTEXT，推荐
./launch/speed.sh                      # FP8 SPEED
./launch/vllm_nvfp4.sh                 # NVFP4 CONTEXT + MTP=1
```

共同参数：

| 参数 | 值 |
|---|---|
| TP | 1 |
| Context | 262,144 |
| Max sequences | 8 |
| KV dtype | FP8；SM12x 的 NVFP4 QSA 缺少 `cake_qsa_nvfp4` 源码，不能直接用 recipe 默认值 |
| MTP | 1；`index_share_for_mtp_iteration=true` |
| Prefix cache / tools / reasoning | 开启；qwen4 parsers |
| Offline | `HF_HUB_OFFLINE=1`、`VLLM_USE_RUST_FRONTEND=1` |
| 显存预算 | CONTEXT 0.62；SPEED 0.68 |

FP8 CONTEXT 的关键参数：

```bash
--engram-config '{"disk_offload":true}' \
--gpu-memory-utilization 0.62 \
--speculative-config '{"method":"mtp","num_speculative_tokens":1,"index_share_for_mtp_iteration":true}'
```

### SPEED vs CONTEXT

SPEED 将约 20.5 GB n-gram 表留在 RAM；CONTEXT 用 SSD offload。二者 util 均为 0.68、256K、MTP=1、FP8 KV。

| 指标 | SPEED | CONTEXT |
|---|---:|---:|
| KV pool | 596,285 tokens | 3,145,728 tokens |
| 单路 decode（3 次均值） | 42.79 tok/s | 42.17 tok/s |
| C4 合计 | 103.6 tok/s | 102.1 tok/s |
| ~9K 冷 TTFT | 2.315 s | 2.357 s |
| util 0.62 能否启动 | 不能 | 能 |

结论：CONTEXT 约损失 1.5% decode 和 40 ms 冷 TTFT，换取 **5.3× KV pool**。在 0.62 时 pool 为
2,575,287 tokens；0.68 时作者注明 3,145,728 可能触及 block-count cap，不能保证全部 40.4 GiB 可用。

### MTP sweep

| Draft tokens | 单路 | C4 合计 | Acceptance length |
|---|---:|---:|---:|
| 0 | 30.6 | 88.8 | — |
| **1** | **~41–43** | **~101–106** | 1.71–1.73 |
| 3（64K ctx） | 35.0 | 81.5 | 1.9–2.3 |

MTP=1 相对无 MTP 约 +38% 单路；MTP=3 在 4 路时甚至慢于关闭。MTP=2 未测。

## 部署配置：SGLang + DFlash2

```bash
./launch/sglang_nvfp4_dflash2.sh
# FP8 target:
MODEL_DIR=$HOME/qwen4/Qwen4-35B-A3B-FP8 \
SERVED=qwen4-35b-a3b-fp8 PLE_ARGS= ./launch/sglang_nvfp4_dflash2.sh
```

- Context 262K，mem fraction 0.65，max running requests 8，chunked prefill 8192。
- DFLASH block size 8，draft KV BF16，block verification。
- NVFP4 使用 `--no-ple-offload-embedding`；FP8 需要 `PLE_ARGS=`。
- 首次启动 JIT + graph capture 约 9–13 分钟；作者因磁盘空间未使用 SGLang Docker 镜像。

## 部署配置：TensorFold

```bash
./launch/tensorfold.sh                    # lossless
PROFILE=head ./launch/tensorfold.sh       # 仅 lm_head MXFP8
PROFILE=fast ./launch/tensorfold.sh       # 320 tensors MXFP8
PROFILE=fast-plus ./launch/tensorfold.sh  # 563 tensors MXFP8
```

| 项目 | 默认值 |
|---|---|
| Context | 262,144 |
| 并发模型 | 8 streams × 262K KV；524K 时 5 streams，1M 时 2 streams |
| Prompt cache | 0；开启后 cache hit 的 DFlash2 decode 约慢 12% |
| Memory guard | MemAvailable <14 GiB 杀服务；加载前要求 ≥60 GiB |
| Ready | 约 30 秒 |
| 不支持 | 图像输入；非零 `presence_penalty` / `frequency_penalty`（HTTP 400） |

四个 lossless 运行期开关：

| 开关 | 效果 |
|---|---|
| `TF_FLASHNEXT_TABLE_WARM=1` | 将 19 GiB FP8 n-gram 表读入 page cache；单/4/8 路约 +6.3% |
| `TF_DFLASH_GRAPH=1` | drafter holds/absorbs 的 CUDA graph replay；约 +1.5% |
| `TF_Q35_DFLASH_ABSORB_BATCH=1` | shared-round absorb 合并；4 路约 +3%，8 路约 +6% |
| `TF_FLASHNEXT_CHUNK_SOLO=16384` | 单请求 16K-row prompt pass；9K–32K TTFT 约 -3% |

## 实测性能：统一 A/B client

同一 Spark、同一 `bench/ab_bench.py`：512-token 输出、thinking off、3 次单路 + 1 次 4 路、冷 ~9K prompt。
vLLM FP8 A/B util=0.68；其余如各表配置。TF 因不支持 penalty，A/B 未发送 `presence_penalty`。

| Tier | Weights | Runtime | 单路 tok/s | C4 合计 tok/s | ~9K 冷 TTFT | KV |
|---|---|---|---:|---:|---:|---|
| FP8 SPEED | 官方 FP8 | vLLM，util 0.68 | 42.79 | 103.6 | 2.315 s | 596,285 |
| FP8 CONTEXT | 官方 FP8 | vLLM，util 0.68 | 42.17 | 102.1 | 2.357 s | 3,145,728 |
| FP8 + DFlash2 | 官方 FP8 | SGLang | 40.41 | 91.5 | 2.445 s | 385,472（BF16） |
| NVFP4 + DFlash2 | RadixArk NVFP4 | SGLang | 49.10 | 115.6 | 2.151 s | 858,816（BF16） |
| NVFP4 + MTP1 | RadixArk NVFP4 | vLLM，util 0.62 | 48.06 | **140.9** | **1.793 s** | 3,577,711（FP8） |
| TF lossless | RadixArk NVFP4 | TensorFold | 59.73 | 146.6 | 2.050 s | 8 × 262K 固定窗口 |
| TF fast | 320-tensor MXFP8 | TensorFold | 71.58 | 151.2 | 2.208 s | 8 × 262K |
| TF fast-plus | 563-tensor MXFP8 | TensorFold | **78.22** | **166.43** | 2.341 s | 8 × 262K |

### TensorFold 16-prompt suite

Greedy、thinking off、262K、fresh server first pass。Mean 是各 prompt 速率均值；weighted 是总 tokens / 总 decode 秒。

| Prompt | vLLM NVFP4 | TF lossless | TF head | TF fast | TF fast-plus |
|---|---:|---:|---:|---:|---:|
| Code | 56.4 | 128.3 | 138.8 | 150.4 | **171.8** |
| Math | 55.4 | 143.7 | 145.3 | 164.0 | **186.2** |
| Prose | 49.2 | 58.9 | 63.4 | 69.8 | **83.7** |
| JSON | 57.2 | 157.2 | 148.1 | 162.7 | **185.5** |
| **Mean** | **52.3** | **96.7** | **99.5–101.2** | **109.6** | **125.5** |
| Weighted | — | 74.4 | 79.7 | 87.6 | 100.0 |

`perf.py` 的 sampled essay、512 out、3 轮中位数，合计 tok/s：

| Users | Lossless | Head | Fast | Fast-plus |
|---:|---:|---:|---:|---:|
| 1 | 57.0 | 61.2 | 67.1 | **75.1** |
| 2 | 89.4 | 94.1 | 100.2 | **111.6** |
| 4 | 138.9 | 138.4 | 156.2 | **160.1** |
| 8 | 188.1 | 188.9 | 212.5 | **223.3** |

`head` 的统一 A/B client 单路读数为 60.6–61.8 tok/s（JSON 均值 61.18），上表 61.2 来自 `perf.py`；
`fast-plus` 的 A/B 为 78.22 tok/s。两套 client 不能混为同一个数字。

## 实测质量

### vLLM / SGLang tiers

**只做了速度与功能检查，没有运行精度评测。** 已报告：

- vLLM FP8 / NVFP4、SGLang NVFP4 的 `get_weather` 工具调用正确。
- vLLM FP8 / NVFP4 thinking-on `17×23` 回答 391。
- 图像测试不稳定：同一 Air Jordan 11 Low 照片，FP8 至少识别对型号/配色但 high/low 不一致；SGLang NVFP4
  曾误称 Air Jordan 13；vLLM NVFP4 只给出模糊型号。每档仅 1 次，不能当作统计质量结论。

### TensorFold tiers

| Check | Lossless | Head | Fast | Fast-plus |
|---|---:|---:|---:|---:|
| Suite gate | 16/16 ×3 | 16/16 ×3 | 16/16 ×3 | 16/16 ×3 |
| 32K / 128K needle | 6/6 | 未公布 | 6/6 | 128K 3/3 |
| Sorting / JSON extraction | 25/25，25/25 | 未公布 | 25/25，25/25 | 未公布 |
| 3-digit multiply，thinking on | 197/197 | 未公布 | 200/200 | 未公布 |
| **One-shot arithmetic，thinking off，400 题** | **237/400** | **240/400**（p=0.375） | **210/400**（p=0.007） | **206/400**（vs fast p=0.755） |
| Thinking-on suite，5 prompts | 5/5 | 5/5 | **4/5** | 5/5 |
| Greedy agreement with BF16 plain decode | identical | 99.23% | 97.1% | 97.22% |

关键解读：

- `lossless` 的 48/48 byte-identical 是相对**同权重 TensorFold plain decode**，不是相对 Qwen BF16。
- `head` 在 400 题中 395 题与 stock 相同，算术未显示下降，是速度/精度的较稳妥折中。
- `fast` / `fast-plus` 的无思考算术从 59.3% 降至 52.5% / 51.5%；thinking-on 能掩盖这个损失，但 `fast` 仍有
  一个 Python 自测失败案例。
- 所有结论都来自小规模自建 gate，不是公开 benchmark；复现前应针对实际任务补测。

### TensorFold 长上下文

stock/lossless 权重下：32K 3/3、128K 3/3、233K 1/1；466K 1/1；932K 1/1。
1M 配置下最大 TTFT 463.1 s。`fast-plus` 只报告 128K 3/3，未报告 524K/1M。

## 风险与选型

- **优先低风险速度**：TensorFold `head`，需要源码构建但不接受 `fast` 的算术损失。
- **优先极限速度**：`fast-plus`，必须接受 MXFP8 改变权重，并先跑自己的算术/代码/agent 评测。
- **优先完整 API、图像、Docker**：vLLM NVFP4 CONTEXT；4 路和冷 TTFT 不输 TF lossless，KV pool 更大。
- **优先官方权重**：FP8 CONTEXT；不要与 NVFP4/TensorFold 的速度直接横比。
- 作者明确未测：vLLM/SGLang 精度、SGLang Docker、FP8 KV 的 SGLang、TF FP8 KV、>2K 输出、
  多 Spark、长多轮工具调用等。
