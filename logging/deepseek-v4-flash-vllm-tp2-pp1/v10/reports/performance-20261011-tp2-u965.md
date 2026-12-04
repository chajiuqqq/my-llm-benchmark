# DeepSeek-V4-Flash-0731 · TP2 独占 GPU0,1 · util 0.965 实测

日期：2026-10-11。目标机 `pindev@10.10.80.30`（aiserver03），API 端口 48000。
本文是「只保留 GPU0,1 的 TP2、上下文放到 1M、B12X 最优配置、显存利用率 0.965」这一版的
落地配置与实测数据，包括各档并发、**不同上下文长度**的 TPS，以及真实 1M 输入的验证。

## 落地配置

| 项 | 值 |
|---|---|
| 容器 | `ds4-0731-kk-tp2-u965-20261011`（初始 `--restart no`，2026-10-11 09:44 UTC 起服务；后续记录改为 `unless-stopped`） |
| 镜像 | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5d…c397c77522`（`karmic-kraken-beta-20260922-3221ccacf71002ea`） |
| 模型 | `/data2/DeepSeek-V4-Flash-0731` → `/model`（只读 bind） |
| 卡 / 并行 | GPU `0,1`，TP=2，DCP=1，`--network host` |
| 显存利用率 | `GPU_MEMORY_UTILIZATION=0.965` |
| 上下文 | `MAX_MODEL_LEN=1048576` |
| 调度 | `MAX_NUM_SEQS=8`、`MAX_NUM_BATCHED_TOKENS=4096`、block size 256、`max_cudagraph_capture_size=48`、async scheduling 开、chunked prefill 开 |
| 注意力 / MoE | `attention_backend=B12X`、`moe_backend=b12x`（文档 profile 默认，B12X PCIe all-reduce 保持在默认档） |
| KV | `kv_cache_dtype=fp8`，prefix caching 开（retention interval 4096） |
| 推测解码 | `--mode dspark --draft-tokens 5`（K5，probabilistic 草稿 + standard 拒绝采样） |
| 采样 | `override-generation-config '{"temperature":1.0,"top_p":1.0}'`，默认 thinking 开、`reasoning_effort=high` |
| API 自报版本 | vLLM `0.1.dev21691+g622912b9b` |

这套就是文档 profile 的 TP2 形态，唯一与本轮之前不同的是显存利用率 `0.975 → 0.965`。
`VLLM_ENABLE_PCIE_ALLREDUCE` **保持默认（B12X 开）**：ws2 有一条 B12X 专用快车道，
实测比把 TP allreduce 交给 PYNCCL 更快（C1 190.4 → 167.1、C8 601.4 → 587.6），
原因见 `../../reports/tp-sweep.md` 的「TP2 的 B12X vs PYNCCL 对照」。

## 显存与 KV 容量：0.965 能放多少

vLLM 启动日志给出的显存账（每 rank，与利用率无关的固定部分）：

```
device total                          94.97 GiB
weights + non-torch                  82.2  GiB
peak activation                       1.2  GiB
CUDA graph pool                       0.55 GiB
固定开销合计                          83.95 GiB   ->  利用率下限 83.95/94.97 = 0.884
实测 FP8 KV 密度                      约 150,690 tokens / GiB
```

于是 `KV_GiB(util) ≈ util × 94.97 − 83.95`，实测上报值与模型吻合（差 ≤1.3%，来自 block 取整）：

| `gpu_memory_utilization` | 预算 | KV/rank | 上报 KV tokens | 1M 请求并发 | 实测 |
|---:|---:|---:|---:|---:|---|
| 0.88 | 83.6 GiB | **负** | — | — | **起不来**（低于 0.884 下限） |
| 0.958 | 90.98 GiB | 7.03 GiB | ≈1,060,000 | 1.01× | 未实测（仅计算下限） |
| **0.965（当前）** | **91.65 GiB** | **7.6 GiB** | **1,145,270** | **1.09×** | **本文** |
| 0.9718 | 92.29 GiB | 8.34 GiB | ≈1,257,000 | 1.20× | 未实测（仅计算） |
| 0.975 | 92.60 GiB | 8.55 GiB | 1,288,411 | 1.23× | 上一版（已 `docker stop` 保留） |

两个可以直接回答上一轮问题的结论：

1. **0.88 不够**。固定开销 83.95 GiB 已经占掉 88.4%，0.88 连一份 KV 都放不下，服务在
   「Free memory ... less than 0.88」阶段就会失败。
2. **单个 1M 请求的最低利用率是 0.958**（需要 6.96 GiB KV）。0.965 在它之上余 0.7 个点，
   得到 1.09× 的 1M 容量（7.6 GiB KV），同时空出约 2.4 GiB 显存余量给临时激活和碎片。
   0.975 的 KV 只多 11%，但把余量压到接近 0——它的问题不是 OOM（在 0.975 上实测一条完整
   1M 请求，KV 池占用峰值只有 0.657，全程零 OOM），而是没有任何回旋空间。

## 基准口径

- 客户端：目标服务同镜像里的 `/opt/lil/bench/llm_decode_bench.py` v0.7.9，从本工作机
  （`192.168.39.240`）打到 `10.10.80.30:48000`，因此 TTFT 含这段内网传输。
- 稳态：`temperature=1`、`max_tokens=8192`、respect EOS，全并发就绪后预热 15 s，再测 30 s。
  到窗口结束终止长输出，不测整请求完成时间。稳态 TPS 用 OpenAI continuous usage 的
  `completion_tokens` 计数，Prometheus 数据用于调度与计数校验。
- `context=N` 表示每条请求先垫到 N tokens 再开始解码，唯一前缀避免 prefix cache 加速。
- 上下文扫描是**每格一个独立进程**（`../../scripts/ctx-cells.sh`）。上一轮把多格串进一次调用
  （`ctx-sweep.sh` 的 `--no-resume` 批量）会产出与自身复测差 5 倍的脏格
  （C4@32K 76.8 vs 393.0、C1@512K 1.9 vs 160.5），所以本页所有上下文格都是单格单跑。
- **单格单跑仍有约 ±10% 的跑间波动**（见下表样本列），本页一律给中位数并列出全部原始样本，
  不把单次读数当成高精度分位延迟。

## 稳态输出（ctx=0）

| 并发 | 合计 TPS 中位数 | 样本（原始读数） | engine steps/s | 接受长度 | TTFT p50 |
|---:|---:|---|---:|---:|---:|
| 1 | **182.1** | 170.9, 174.3, 177.1, 187.2, 188.5, 189.9（n=6） | 67.25 | 2.70 | 0.479 s |
| 2 | **270.6** | 264.6, 269.5, 270.6, 271.9, 272.9（n=5） | 98.57 | 2.76 | 0.690 s |
| 4 | **396.1** | 387.5, 391.9, 396.1, 400.6, 412.1（n=5） | 146.54 | 2.71 | 0.891 s |
| 8 | **598.3** | 589.4, 592.5, 604.0, 612.6（n=4 有效 +1 个 `capacity_limited`） | 223.87 | 2.69 | 1.973 s |

C1–C8 全部无错误、无循环输出、平均等待队列 0。C8 合计/并发 ≈ 74.8 tok/s。
`engine steps/s` = 合计 TPS ÷ 接受长度，去掉草稿接受率差异，可直接跨配置比较；
接受长度 2.69–2.76 表示每步平均产出约 2.7 个 token（K5 草稿）。

## 不同上下文的输出 TPS（主表）

合计 TPS 中位数，括号里是有效样本数；同一行的并发放进同一列，方便看"上下文变长时谁先掉"。

| 上下文 | C1 | C2 | C4 | C8 |
|---:|---:|---:|---:|---:|
| 0 | 182.1 (6) | 270.6 (5) | 396.1 (5) | 598.3 (4) |
| 8K | **191.4** (2) | 269.4 (2) | **408.4** (2) | **606.9** (3) |
| 32K | 184.5 (2) | 268.3 (2) | 402.2 (2) | 591.4 (1) |
| 128K | 172.4 (2) | 251.0 (2) | 370.9 (2) | — |
| 256K | 159.0 (4) | — | 344.8 (2) | — |
| 512K | 165.0 (3) | — | — | — |

`—` 表示没测：C8 只在 ≤32K 测，因为 8×256K = 2M 已超过 1,145,270 tokens 的 KV 池；
C4 只到 256K（4×256K = 1M，刚好放得下）；512K 只跑单路。

每路均摊（合计 ÷ 并发，不含 TTFT）：

| 上下文 | C2 | C4 | C8 |
|---:|---:|---:|---:|
| 0 | 135.3 | 99.0 | 74.8 |
| 8K | 134.7 | 102.1 | 75.9 |
| 32K | 134.2 | 100.5 | 73.9 |
| 128K | 125.5 | 92.7 | — |
| 256K | — | 86.2 | — |

engine steps/s 与 TTFT（同为中位数），解释上面的形状：

| 上下文 | C1 steps/s | C4 steps/s | C8 steps/s | C1 TTFT p50 | C4 TTFT p50 | C8 TTFT p50 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 67.25 | 146.54 | 223.87 | 0.479 | 0.891 | 1.973 |
| 8K | 66.31 | 141.86 | 208.72 | 0.527 | 0.890 | 1.122 |
| 32K | 65.01 | 139.88 | 208.09 | 0.599 | 1.110 | 1.308 |
| 128K | 62.69 | 126.29 | — | 1.019 | 1.198 | — |
| 256K | 55.41 | 124.41 | — | 1.532 | 2.312 | — |
| 512K | 57.82 | — | — | 2.451 | — | — |

怎么读这张表：

- **0–32K 基本是平的**。C1 在 18× 上下文范围内只在 182–191 之间动，C8 在 586–607 之间动，
  差异落在 ±10% 的跑间噪声内。常规 RAG / 长对话长度下不需要为上下文变长做吞吐预留。
- **128K 起 C1 明显下滑**（182 → 172 → 159），因为单路解码每步都要把整条 KV 读一遍，
  上下文越长每步越贵（steps/s 67.3 → 62.7 → 55.4）。C4/C8 因为每步本来就要读多路 KV，
  相对损失更小（C4 146.5 → 126.3，−14%）。
- **合计 TPS 随并发仍然单调上升**：即使 128K/256K，C4 合计（371/345）仍高于 C1（172/159）。
  也就是说长上下文场景提高并发依然是划算的，只是每路速度下降。
- **256K C1 的中位数被两个低样本拖着**（原始读数 128.2, 147.0, 171.0, 171.8）。同一格跑四次
  跨越 34%，是从未在其它格见到的量级；512K 三次反而稳定在 149.7–169.1。也就是说
  「256K 比 512K 慢」这个反直觉结果**不能当作结论**，只能说明该格有未定位的偶发慢化。
  表格给中位数 159.0 是保守取法。
- **TTFT 随上下文线性上涨**而且 C1 不到 C8 的一半（512K 单路 2.45 s），因为 8 并发时
  8 条唯一前缀要排队过 prefill，测出来的 TTFT 是"最后一条被调度到"的时间。

## 冷预填充（客户端口径，含网络与首 token 前处理）

每条长度约 30 s 窗口内反复发全新唯一前缀的请求，取 TTFT 与输入长度算速率：

| 名义输入 | 实际输入 tokens | TTFT (s) | 输入 tok/s | 样本 |
|---:|---:|---:|---:|---:|
| 8K | 8,194 | 1.450 | 5,652 | 16 |
| 32K | 32,770 | 4.202 | 7,799 | 7 |
| 64K | 65,538 | 8.088 | 8,103 | 4 |
| 128K | 131,074 | 15.215 | 8,766 | 2 |
| ~1M | 999,975 | 187.4 | 5,336 | 1 |

短长度速率低是固定开销（首 token 前处理 + 网络 + 调度）占比大，不是 kernels 慢。
同一天更早的标准扫描里 32K 是 9,160 tok/s（n=8，`../experiments/standard/prefill.json`），与上表 7,799 的差别
属于这台机已知的 prefill 时段漂移（同配置跨时段可差 −16%，见 `../../reports/tp-sweep.md`），
所以**不要跨时段比 prefill**。

## 1M 上下文验证（真实请求，不是配置数字）

`../../scripts/longctx_check.py` 用 `/tokenize` 校准到目标长度后发一条真实请求：

```
[longctx] prompt: 4,896,901 chars -> 999,892 tokens (target 1,000,000)
[longctx] served in 187.4s  prompt_tokens=999975 completion_tokens=31 finish=stop
[longctx] answer='OK'
[longctx] RESULT: PASS (999,975 token prompt answered)
```

服务端接受 999,975 个 prompt token（`max_model_len=1048576`，KV 1.09×）并正常答对。
第二次问「法国首都」的变体在 prefix cache 命中时 6.6 s 返回 `Paris`，说明 1M 前缀能被
prefix caching 复用。

注意本服务器默认 thinking 开、`reasoning_effort=high`：`max_tokens` 给小了（例如 16）时
预算会全部耗在 reasoning 通道里，`content` 返回空——那是客户端检查脚本的假失败，
不是服务异常。`longctx_check.py` 已按此修正默认预算并与 reasoning 通道一起判定。

## 与 0.975 及文档参考的对比

| 指标 | 本机 TP2 @0.965 | 本机 TP2 @0.975 | 文档 TP2 (KK) |
|---|---:|---:|---:|
| KV tokens | 1,145,270 | 1,288,411 | 1,301,500 |
| 1M 请求并发 | 1.09× | 1.23× | — |
| C1 tok/s | 182.1（中位 6 次） | 192.5（5 次中位 182.3） | 212.5 |
| C2 tok/s | 270.6 | 259.8 | — |
| C4 tok/s | 396.1 | 387.1 | — |
| C8 tok/s | 598.3 | 604.9（5 次中位 600.1） | 667.5 |
| 32K 冷预填 | 7,799–9,160 | 11,075–11,131（上午） | 11,392 |

**把利用率从 0.975 降到 0.965，代价只是 11% 的 KV 容量（8.55 → 7.6 GiB/rank），
吞吐落在跑间噪声内**（C1 182 vs 182–193、C8 598 vs 600–605）。换句话说，1.09× 的
1M 余量几乎不花钱，而换来约 2.4 GiB/rank 的显存回旋空间。

与文档 TP2 的差距（C8 598 vs 667.5、预填 vs 11,392）与上一轮结论一致，主要来自
本机与文档机器的硬件/软件栈差异；文档没给上下文维度，本页的上下文数据是新口径。

## 复现

状态（2026-10-11）：48000 上只跑 `ds4-0731-kk-tp2-u965-20261011`（GPU0,1）。
其它 ds4 容器都已 `docker stop` **保留未删**（`ds4-0731-kk-tp2-20261010`、
`ds4-0731-kk-tp4-*`、`ds4-0731-kk-tp3-20261011`、`ds4-0731-r27` 等），GPU2–5 空闲，
GPU6 常驻用户自己的 ComfyUI（855 MiB，未动）。

```bash
# 从本部署工作目录执行；归档后脚本集中在 scripts/
# 起服务（在 aiserver03 上）
TP=2 GPUS=0,1 PORT=48000 UTIL=0.965 ALLREDUCE_MODE=default \
  RESTART_POLICY=unless-stopped \
  NAME=ds4-0731-kk-tp2-u965-20261011 \
  VOLUME=ds4-0731-kk-tp2-20261010-runtime bash scripts/deploy-tp-mode.sh

# 冒烟（失败就不出数）
python3 scripts/smoke.py --host http://10.10.80.30:48000

# 新一轮标准并发扫描（C1/2/4/8 + 32K 冷预填）
KV_BUDGET=1145270 bash scripts/sweep.sh \
  /tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py \
  v10/experiments/new-standard-run

# 新一轮不同上下文的 TPS（每格一个独立进程）
KV_BUDGET=1145270 bash scripts/ctx-cells.sh \
  /tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py \
  v10/experiments/new-context-run
python3 scripts/ctx-table.py    # 从既有归档汇总成上面的主表

# 真实 1M 输入
python3 scripts/longctx_check.py --host http://10.10.80.30:48000 --target-tokens 1000000
```

结果目录：`../experiments/standard/`（标准扫描 + 两次复跑）、`../experiments/context/`（上下文格
`cells/`、`cells2/`、`cells-repeat/`、`cells3/`，预填 `prefill-ctx.json`，1M 验证日志，
汇总 `context-table.txt`）。
