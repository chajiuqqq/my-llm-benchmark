# DeepSeek V4.1 Flash NVFP4 / TP8 RTX PRO 5000：关闭 B12X PCIe oneshot 后的解码、长上下文与冷 prefill

测试日期：2026-10-13（America/New_York；服务器日志用 UTC，正式窗口在 2026-10-14 UTC 早期）。
服务 `100.91.163.25:8000`，8 × RTX PRO 5000 72GB Blackwell，容器 `ds41-flash-nvfp4-tp8`，
镜像 `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`。

结论：只把 `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` 与
`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE` 从 96 KiB 置 0（其余不动，仍挂
[NVFP4 兼容 overlay](../README.md#required-compatibility-overlay)），NVFP4 的短提示词解码
从「比满血版低 5–7%」变为**同档或略高**：ctx=0 的 C1 203.0、C2 343.0、C8 644.9、
C32 1260.1 tok/s，分别比满血版同配置高 9.5% / 3.7% / 2.1% / 0.6%。共享逻辑 KV 容量
7,450,435 tokens，比满血版的 5,244,362 高 42%。长上下文与冷 prefill 未见退化。
这使 NVFP4 在本次部署中同时拿到「吞吐持平满血版」与「KV 容量更充裕」。

本报告与满血版的 [oneshot 阈值优化报告](../../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/performance-oneshot-off-tp8-20261013.md)
使用同一台机器、同一套口径，两个部署先后各跑一次，属历史对照而非同时 A/B。

## 配置

相对[原 NVFP4 部署](performance-20261013.md)只改两个环境变量：

| 变量 | 本部署（off） | 原 NVFP4 部署（on） |
|---|---:|---:|
| `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` | 0 | 98304（96 KiB） |
| `VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE` | 0 | 98304（96 KiB） |

其余不变：TP8/DCP1、`--checkpoint original`、RAM Engram、DSpark K7、
`--adaptive-verification=true --adaptive-verification-cost-scale 0.5`、probabilistic 草稿采样、
131072 context、32 request slots、4096 prefill budget、`B12X_AUTOTUNE=1`、GPU-only prefix cache、
每卡 300 W 上限，挂载 `overlays/quant_config.py`。启动日志确认
`Using B12X PCIe all-reduce (algorithm=oneshot, one-shot max=0, fused max=0, two-shot bf16 max=off, DMA min=6291456)`；
容器内变量读回为 `0` / `0`。本次为已缓存 runtime 卷的第二次启动，容器起至就绪约 7 分钟
（首次启动约 36 分钟）。启动 KV cache 为 18.13 GiB / GPU、**7,450,435 logical tokens**；
测试时 `--kv-budget 7450435`。

## 测试口径

镜像内 `llm_decode_bench.py` v0.7.9，远端 loopback 客户端，15 秒预热、30 秒稳态窗口，
respect EOS，max_tokens=8192、temperature 1、top_p 0.95，OpenAI stream continuous usage 计数。
矩阵为 context = 0 / 4K / 32K / 121856，并发 1,2,4,8,16,32，外加冷 prefill 8K/32K；
**每格五轮取中位数**（runner 默认）。用共享 runner 原样执行：

```bash
python3 /home/devv/benchmark/run.py /cache/bench-nvfp4-oneshot-off-ctx-20261013 \
  --container ds41-flash-nvfp4-tp8 --model DeepSeek-V4.1-Flash-NVFP4 \
  --suite full --rounds 5 --kv-budget 7450435 \
  --local-dir /home/devv/ds41-flash-nvfp4-tp8/bench-nvfp4-oneshot-off-ctx-20261013
```

“128K”档受 131072 total limit 约束，为输出预留空间后输入目标为 121856 tokens，不是完整
131072-token 输入。全部 8 个 smoke 组通过（含两种思考模式、`391`、`multiply` 工具调用、
纯红图与四并发算术）。

## 三方对比（ctx = 0，合计 TPS，tok/s）

| 并发 | 满血·优化前 | 满血·优化后 | NVFP4·优化后 | NVFP4 vs 满血(off) | NVFP4 vs 满血(on) |
|---:|---:|---:|---:|---:|---:|
| 1 | 47.90 | 185.36 | 203.04 | +9.5% | ×4.24 |
| 2 | 61.30 | 330.68 | 343.04 | +3.7% | ×5.60 |
| 4 | 311.20 | 464.36 | 471.90 | +1.6% | ×1.52 |
| 8 | 414.15 | 631.67 | 644.93 | +2.1% | ×1.56 |
| 16 | 765.60 | 784.49 | 799.09 | +1.9% | ×1.04 |
| 32 | 1253.35 | 1252.36 | 1260.11 | +0.6% | ×1.01 |

- 「满血·优化前」= 原版 checkpoint、oneshot on、cost-scale 0.5，2026-10-10 单次启动的
  每并发 2 窗口中位数（[来源](../../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/performance-adaptive-cost-scale-20261010.md)）。
- 「满血·优化后」= 原版 checkpoint、oneshot off，2026-10-14 五轮中位数
  （[来源](../../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/performance-oneshot-off-tp8-20261013.md)）。
- 「NVFP4·优化后」= 本报告，NVFP4 checkpoint + overlay、oneshot off，五轮中位数。

历史 NVFP4（oneshot on）为 C1 45.48、C2 56.68、C8 422.88，本轮 off 后分别升到
203.04 / 343.04 / 644.93，说明原先「NVFP4 小并发落后满血版」主要来自 oneshot，而非量化本身。

## 分解：执行步速与每步产出（NVFP4，ctx=0）

步速用 `server_steps_per_s`，接受长度用 `server_accept_len_effective`，均由 token 计数推导，
非 GPU profiler 直测。TTFT 为每窗口请求 TTFT p50 的中位数，样本少，不代表生产分位数。

| 并发 | 步速 steps/s | 有效接受长度 | 自适应草稿深度 | TTFT p50 (s) |
|---:|---:|---:|---:|---:|
| 1 | 76.90 | 2.64 | 5.57 | 0.287 |
| 2 | 137.50 | 2.49 | 3.32 | 0.305 |
| 4 | 193.70 | 2.42 | 2.99 | 0.454 |
| 8 | 292.80 | 2.22 | 2.21 | 0.564 |
| 16 | 345.50 | 2.30 | 3.92 | 0.599 |
| 32 | 553.90 | 2.28 | 2.55 | 0.698 |

与满血版 off 组（C1 74.1 / 2.50、C8 289.5 / 2.17、C32 551.0 / 2.28）相比，步速与接受长度
几乎一致；NVFP4 的领先来自更轻的执行路径，而非投机效率变化。

## 长上下文（NVFP4，合计 TPS，tok/s）

| 并发 | 0 | 4K | 32K | 121856 | 121856 vs 0 |
|---:|---:|---:|---:|---:|---:|
| 1 | 203.04 | 197.73 | 200.32 | 201.41 | -0.8% |
| 2 | 343.04 | 335.40 | 339.84 | 333.67 | -2.7% |
| 4 | 471.90 | 466.32 | 466.54 | 459.30 | -2.7% |
| 8 | 644.93 | 649.25 | 643.01 | 626.51 | -2.9% |
| 16 | 799.09 | 804.27 | 792.88 | 764.41 | -4.3% |
| 32 | 1260.11 | 1253.94 | 1236.05 | 1187.20 | -5.8% |

衰减幅度与满血版 off 组同量级（满血版 121856 档 C32 −5.5%）。121856 档 C32 的 TTFT p50
为 2.77 秒，接受长度 2.30，说明长上下文的代价仍主要在首字与 KV 读取，而非投机效率。

### 无效单元格说明

共享 runner 把 NVFP4 的 3 个单元格标为 `capacity_limited`：`decode-1`（ctx=0, C4）、
`decode-4k-4`（4K, C4）、`decode-128k-4`（121856, C8）。该标记定义为窗口内平均排队 > 0。
这 3 格各自的五轮 TPS 与同格其余轮一致、无请求错误，且所需 KV 远小于 7.45M 预算，
判定为单轮窗口起始的瞬时排队，而非真实容量不足。上表按五轮中位数采纳这三格；如需严格
只取标记为 `ok` 的轮次，C4/C8 数值变化在 1–2% 以内。原始每轮值与标记保留在
`../benchmarks/bench-nvfp4-oneshot-off-ctx-20261013/samples.csv`。

## 冷预填充

| 名义长度 | 实际输入 tokens | TTFT (s) | 输入 tokens / TTFT (tok/s) | 样本数 |
|---:|---:|---:|---:|---:|
| 8K | 8194 | 0.784 | 10447 | 29 |
| 32K | 32770 | 3.010 | 10884 | 9 |

冷 prefill 不经过 oneshot 小消息 all-reduce，其与满血版（10292/10574）及历史 NVFP4
（9611/9813）之间的差异视为轮次与主机状态波动，不归因于本次改动。

## 判定

- 小并发解码大幅提升：NVFP4 C1/C2/C8 相对 oneshot on 提升约 ×4.5 / ×6.1 / ×1.5。
- 与满血版 off 同档或略高：ctx=0 六档 +0.6% ~ +9.5%，C16/C32 仍在噪声内。
- 长上下文未退化：0→121856 衰减 ≤5.8%，与满血版 off 同量级。
- KV 容量更充裕：7,450,435 vs 满血版 5,244,362 logical tokens（+42%）。

因此把两个 oneshot 阈值置 0 固化进 NVFP4 的 `compose.yaml`（见 [README](../README.md)）。

## 局限与未验证项

- 每个配置各一次启动、五轮窗口，未做多启动重复；启动间执行路径差异不能排除。
- 未做精度评测；NVFP4 只验证了功能与吞吐，量化对输出质量的影响未测。
- 视觉路径、thinking=true 的长链路质量、超过 32 并发的排队行为未测。
- 只测 0/4K/32K/121856 四档；更大输入受 131072 总上限约束。
- `server_steps_per_s` 与接受长度由 token 计数推导，不是 GPU profiler 直测。

## 原始数据

`../benchmarks/bench-nvfp4-oneshot-off-ctx-20261013/`：`decode-{1..5}.json`、`decode-4k-{1..5}.json`、
`decode-32k-{1..5}.json`、`decode-128k-{1..5}.json`、`prefill-{1..5}.json`、对应 `.log`、
`samples.csv`、`summary.md`、`manifest.json`；启动/健康证据 `../evidence/oneshot-off/smoke-oneshot-off.json`、
`../evidence/oneshot-off/ready-gpu-oneshot-off.csv`、`../evidence/oneshot-off/ready-container-oneshot-off.json`、`../evidence/oneshot-off/bench-nvfp4-oneshot-off-ctx-run.log`。
服务器副本位于 `/home/devv/ds41-flash-nvfp4-tp8/bench-nvfp4-oneshot-off-ctx-20261013/`。
三方对比图见
[`../ds41-flash-pro5000-tp8/cards/oneshot-three-way/three-way-comparison.png`](../../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/cards/oneshot-three-way/three-way-comparison.png)。
