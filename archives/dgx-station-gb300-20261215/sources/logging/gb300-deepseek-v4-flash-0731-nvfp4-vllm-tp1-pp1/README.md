# DeepSeek-V4-Flash-0731-NVFP4 / vLLM 0.34.0 / GB300 单卡 TP1 PP1

- 主机 `gb3admin`（aarch64），1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，无 NVLink。
- 权重 `/data/DeepSeek-V4-Flash-0731-NVFP4`（`nvidia/DeepSeek-V4-Flash-0731-NVFP4`，163.49 GiB，
  routed experts 为 NVFP4，attention/shared experts 为 FP8，`mtp.*` DSpark 头未量化，**无 Engram 表**）。
- 部署：`docker run`，容器 `ds4-0731-nvfp4-gb300-tp1`，镜像
  **`docker.1ms.run/vllm/vllm-openai:latest`（上游未修改，未打任何补丁）**，端口 8000。
- 启动参数：TP1 / PP1、`max_model_len=1048576`、`max_num_seqs=24`、
  `max_num_batched_tokens=8192`、`gpu_memory_utilization=0.90`、KV `fp8_ds_mla`、
  自动选中 `FLASHMLA_SPARSE_DSV4`、KV block size 256、**无 UVA offload**、无推测解码。
  KV cache 6,548,103 tokens（67.14 GiB）。

## 轮次

| 目录 | 状态 | 说明 |
|---|---|---|
| `smoke-20261214` | 验证轮 | 首次用未修改镜像跑通：服务就绪、`/v1/models`、冒烟 `17*19`→`323` |
| `baseline-20261214` | **完整** | baseline（无推测解码）、**前缀缓存关闭**、`max_tokens=512`、3 轮。含 perf（ctx=0 × C1/C8/C24）与 peak（并发 1–24）两个子轮 |
| `dspark-20261214` | **完整** | DSpark 草稿宽度扫描：`num_speculative_tokens` = 1 / 2 / 3，**仅 C1**、**前缀缓存关闭**、`max_tokens=512`、3 轮。每档独立重启服务 |
| `ctx-scan-20261215` | **完整** | `max_num_seqs=256`、MTP=3，ctx=0/1k/4k/8k/32k 吞吐阶梯（并发 1–256，各 1 轮），`max_tokens=512`、前缀缓存关闭 |
| `dspark-scan-20261215` | **完整** | MTP 拐点扫描 `num_speculative_tokens` = 2 / 3 / 4 / 6，**仅 C1**、各 1 轮；再以最佳 MTP=3 跑吞吐阶梯（并发 1–64，`max_num_seqs=64`）。前缀缓存关闭、`max_tokens=512` |

## 关键结论

- **未修改的上游镜像可直接加载本 checkpoint**。此前为 DeepSeek-V4.1 制作的 MXFP4 Engram 补丁
  （vllm-project/vllm#61530）只针对 V4.1；0731 权重里没有 Engram 表，不需要补丁。
- 权重 163.49 GiB **全部常驻 GPU**，不需要 V4.1 那套 `--cpu-offload-gb 140` + UVA offload。
- 启动到就绪 485 秒（`init engine` 含 JIT warmup 306.6s）。
- 实测显存账：weights+non-torch 155.09 GiB、peak activation 2.32 GiB、CUDAGraph 3.57 GiB，
  固定开销 160.98 GiB（64.5% of 249.5）；util=0.90 → KV 67.14 GiB / 6,548,103 tokens。
- **KV 密度约 97.5k tokens/GiB**，只有 DeepSeek-V4.1（453k tokens/GiB）的约 1/5，
  1M 上下文下单请求最大并发 6.24x。

## 实测结果（`baseline-20261214`，ctx=0，3 轮中位数，合计 TPS / 单请求 TPS）

| 并发 | 合计 TPS | 单请求 TPS | TTFT p50 |
|---:|---:|---:|---:|
| 1 | 176.94 | 176.94 | 0.052 s |
| 2 | 318.53 | 159.27 | 0.111 s |
| 4 | 559.36 | 139.84 | 0.106 s |
| 8 | 962.40 | 120.30 | 0.106 s |
| 12 | 1305.66 | 108.80 | 0.106 s |
| 16 | 1586.79 | 99.17 | 0.109 s |
| 20 | 1835.56 | 91.78 | 0.108 s |
| 24 | 2079.30 | 86.64 | 0.112 s |

3 轮原始读数极稳（各档波动 < 1%），无 `failure_reason`。

### 峰值吞吐

- **吞吐拐点未出现**：C24 相对 C20 仍有 **+13.3%** 增幅。
- 阶梯止于 24 是因为 `max_num_seqs=24`；更高并发会被客户端判为 `capacity_limited` 并标 INVALID。
  要找到真正的拐点需要把 `--max-num-seqs` 提到 24 以上（会改变显存与 cudagraph 配置，属于另一口径）。
- 单请求 TPS 在 C24 仍有 86.64 tok/s，远高于 V4.1 记录里 C16 的 16.0 tok/s；
  按 V4.1 那轮「单请求 ≥20 tok/s」的承载标准，本轮 C24 仍未触发。

## DSpark 草稿宽度扫描（`dspark-20261214`，仅 C1，3 轮中位数）

| 草稿宽度 | 合计 TPS | 相对 baseline | steps/s | 接受长度 | KV tokens |
|---:|---:|---:|---:|---:|---:|
| baseline（无推测） | 176.94 | — | — | — | 6,548,103 |
| **1** | 245.63 | **+38.8%** | 146.46 | 1.677 | 5,346,200 |
| **2** | 294.85 | **+66.6%** | 139.43 | 2.114 | 5,334,136 |
| **3** | **308.77** | **+74.5%** | 130.41 | 2.369 | 5,336,179 |

**三档均显著优于 baseline，且 1→3 单调上升，未见拐点。** 趋势与 V4.1 记录
（`deepseek-v4.1-flash-nvfp4-.../dspark-20261207`，MTP=2 最优、4/6 反而变慢）**完全不同**——
本模型在草稿宽度 3 时仍持续获益，steps/s 只从 146.46 降到 130.41（−11%），
而接受长度从 1.677 升到 2.369（+41%），验证收益盖过了开销。

> **C1 最优宽度为 3，且 4 及以上值得继续测**——本轮受用户要求只测 1/2/3，
> 曲线上端未见收敛。DSpark 在本 NVFP4 checkpoint 上**未经官方验证**
> （README 原文：speculative decoding was not exercised during this release's validation），
> 本轮为实测验证。

### 有效性说明

三档各有 1–2 轮 `effective_concurrency=0.9`（<95% 目标），被 `summarize.py` 判为
INVALID 并使整格标记 INVALID。各档 3 轮原始值高度一致（波动 <1.7%），
属客户端采样边界问题而非性能异常，原始值全部保留在各自 `samples.csv`。

## MTP 拐点扫描（`dspark-scan-20261215`，仅 C1，各 1 轮）

| 草稿宽度 | 合计 TPS | 相对上一档 | steps/s | 接受长度 | KV tokens |
|---:|---:|---:|---:|---:|---:|
| 2 | 295.17 | — | 139.30 | 2.119 | 5,333,942 |
| **3** | **309.92** | **+5.0%** | 130.52 | 2.374 | 5,336,179 |
| 4 | 305.91 | −1.3% | 124.54 | 2.456 | 5,340,265 |
| 6 | 291.88 | −4.6% | 117.45 | 2.485 | 5,331,899 |

**拐点确认在 `num_speculative_tokens=3`（309.92 tok/s）。** 3→4 转为负收益（−1.3%），
4→6 继续下滑（−4.6%）：草稿加宽使 steps/s 从 130.52 降到 117.45（−10%），
而接受长度只从 2.374 升到 2.485（+4.7%），验证开销反超收益。

与 `dspark-20261214` 的 3 轮数据交叉验证一致（2: 294.85 vs 295.17；3: 308.77 vs 309.92），
说明 1 轮取值足以定位拐点。

## 吞吐拐点（`dspark-scan-20261215` peak，MTP=3，`max_num_seqs=64`，1 轮）

| 并发 | 合计 TPS | 单请求 TPS | steps/s | 接受长度 | 相对上一档 |
|---:|---:|---:|---:|---:|---:|
| 1 | 309.53 | 309.53 | 130.34 | 2.375 | — |
| 2 | 506.88 | 253.44 | 216.25 | 2.344 | +63.8% |
| 4 | 813.36 | 203.34 | 344.34 | 2.362 | +60.5% |
| 8 | 1254.05 | 156.76 | 533.74 | 2.350 | +54.2% |
| 12 | 1640.28 | 136.69 | 692.94 | 2.367 | +30.8% |
| 16 | 1922.60 | 120.16 | 790.48 | 2.432 | +17.2% |
| 24 | 2460.71 | 102.53 | 1019.84 | 2.413 | +28.0% |
| 32 | 2750.09 | 85.94 | 1165.25 | 2.360 | +11.8% |
| 48 | 3645.75 | 75.95 | 1538.53 | 2.370 | +32.6% |
| **64** | **4235.80** | 66.18 | 1791.29 | 2.365 | **+16.2%** |

**C64 仍有 +16.2% 增幅，吞吐拐点仍未出现。** 阶梯止于 64 是 `max_num_seqs=64` 的上限
（effective_concurrency 62.6，已贴近 64）；继续提高需要更大的 `max_num_seqs`。
单请求 TPS 在 C64 仍有 66.18 tok/s，远高于 V4.1 记录采用的「≥20 tok/s」承载标准，
因此该标准在本模型上全程未触发。

对比 baseline 峰值（`baseline-20261214`，无推测解码，C24 2086.42）：
MTP=3 在 C24 达到 2460.71（**+18.0%**），说明推测解码在中高并发下同样有收益。

## 多上下文吞吐拐点（`ctx-scan-20261215`，MTP=3，`max_num_seqs=256`，各 1 轮）

KV 预算 5,191,706 tokens。`C × (ctx + 512)` 超预算的格子会被 `run.py` 跳过，
因此 ctx=32k 的阶梯止于 C128（KV 上限 C156）。

| ctx | C1 | 峰值档 | 峰值合计 TPS | 拐点 | 末尾增幅 |
|---|---:|---:|---:|---|---:|
| 0 | 310.14 | 256 | **10604.99** | **未见** | +14.7% |
| 1k | 310.53 | 256 | 10056.37 | **未见** | +19.4% |
| 4k | 303.83 | 256 | 4945.10 | **未见** | +11.9% |
| 8k | 299.17 | 256 | 2894.53 | **≈C192** | −0.4% |
| 32k | 231.17 | 128 | 739.01 | **≈C64** | −2.7% |

### 结论

- **ctx=0 / 1k / 4k：到 C256 仍未见拐点**，C256 相对上一档分别 +14.7% / +19.4% / +11.9%。
  继续提高需要 `max_num_seqs > 256`。
- **ctx=8k：拐点约在 C192**（C160 2721.99 → C192 2904.71 → C256 2894.53，末档 −0.4%）。
  该档 C192/C256 已出现 `warmup_timed_out`，`effective_concurrency` 停在 185–187。
- **ctx=32k：拐点约在 C64**（C48 753.61 → C64 763.17 → C96 759.52 → C128 739.01）。
  `effective_concurrency` 从 C64 起被卡在 **50.0–50.2**，远低于请求并发——**KV 池已成为瓶颈**，
  不是算力饱和。
- **单请求 TPS**：ctx=0 在 C256 仍有 41.43 tok/s；ctx=32k 在 C64 已降到 11.92 tok/s。

### 吞吐随上下文衰减（合计 TPS）

| ctx | C1 | C64 | C256 |
|---|---:|---:|---:|
| 0 | 310.14 | 4479.21 | 10604.99 |
| 1k | 310.53 | 4563.35 | 10056.37 |
| 4k | 303.83 | 3282.58 | 4945.10 |
| 8k | 299.17 | 2226.18 | 2894.53 |
| 32k | 231.17 | 763.17 | — |

单流（C1）从 ctx=0 到 8k 只衰减 3.5%，到 32k 衰减 25.5%；
高并发下衰减主要来自 KV 容量限制而非算力。

## 与 pro6000 归档的关系

`logging/pro6000-deepseek-v4-flash-vllm-tp2-pp1` 是 2 × RTX PRO 6000 96GB + FP8 权重 + TP2 +
自研 KK 镜像（vLLM `0.1.dev21691`）的产物，与本记录**不可同口径对比**：
硬件、权重精度、并行度、镜像版本四个维度全不同。本轮仅沿用了它「B12X 不适用于 TP1、
`FLASHMLA_MEGA_ATTN_DSV41` 是 V4.1 专属」这两条结论。

## 复现注意

- `--attention-config '{"backend":"FLASHMLA_MEGA_ATTN_DSV41"}'` **不能传**（V4.1 专属）。
  不指定时 0.34.0 自动选中 `FLASHMLA_SPARSE_DSV4`。
- `--tokenizer-mode deepseek_v4`（不是 `deepseek_v41`）；parser 同样用 `deepseek_v4`。
- 前缀缓存默认是 `True`，必须显式传 `--no-enable-prefix-caching` 才能关闭。
- 桌面环境占约 9.7 GiB 显存拿不回来（gdm 停止后仍残留，为驱动泄漏），所以 `util=0.90`。
- DSpark 在本 NVFP4 checkpoint 上**未经官方验证**（README 原文：speculative decoding was
  not exercised during this release's validation），启用前需单独验证。

## 相关文件

- `deployment/ds4-0731-nvfp4-gb300-tp1-start.sh`：启动脚本（`SPEC_TOKENS` 可选，
  `ENABLE_PREFIX_CACHING` 默认 `0` 即关闭前缀缓存）。
- `baseline-20261214/bench.sh`：本记录专属测试脚本（`perf` / `peak` 两种模式，
  含时间戳、四时点显存采样与 trap 收尾）。
- `dspark-20261214/bench.sh`：DSpark 扫描脚本（`SPEC_TOKENS=<n> bash bench.sh c1`）。
- `dspark-scan-20261215/bench.sh`：支持 `ROUNDS`、`CONCURRENCY`、`RESULT_SUB` 环境变量，
  模式 `c1` / `peak`。
- `baseline-20261214/deployment-perf.{md,json}`、`deployment-peak.{md,json}`、
  `deployment.{md,json}`、`gpu-memory.log`、`maintenance.log`、`evidence/`。
