# 权重与 KV 显存占用对比：DeepSeek-V4-Flash-0731 / DeepSeek-V4.1-Flash / Kimi-K2.5-NVFP4

整理日期 2026-10-14。**仅使用已有数据**（两份部署 README、启动日志、性能报告，
用户提供的 Kimi-K2.5-NVFP4 测试截图、TP8 配置与启动命令，以及公开的 SGLang 源码/文档
和 `nvidia/Kimi-K2.5-NVFP4` 仓库元数据），未重新部署、未连接远端、未新增测试。
归档数据标注来源路径，截图与外部来源标注来源；缺失数据统一用 `-`。

## 口径与统一维度

- DeepSeek 归档单位为 **GiB**（1 GiB = 2³⁰ B）。显存总量取启动日志的 `device total` 可用值，
  不是卡的标称容量：PRO 6000 96GB → 94.97 GiB，PRO 5000 72GB → 71.12 GiB。
- Kimi 截图标为 **GB**，但算术校验显示它是二进制 GiB：`328,538 tokens × 35,136 B =
  11,543,511,168 B = 10.75 GiB`，与截图的 “10.75” 逐位吻合；若按十进制 GB 应为 11.54。
  本文保留截图原文的 “GB” 字样，数值按 GiB 解读。
- 三份部署的“每卡”= 每个 TP rank。Kimi 使用 8 张卡，配置为 TP8（用户补充确认）；
  单卡显存账按截图原文记录。
- KV 统一成三个可比维度：**每卡 KV 池（GiB）/ 上报逻辑 KV tokens / 密度（tokens·GiB⁻¹）**，
  Kimi 缺失的统一单位数据填 `-`。密度与每 token 字节数均为该部署的**每卡有效值**，
  受 TP 数、缓存布局和运行配置影响，不代表模型固有的 KV 字节数。
- 跨 TP 比较同时提供“全卡每 1M 逻辑 tokens 的 KV 池预算”：每卡数值乘实际参与卡数。
  逻辑 KV tokens 不再乘 TP。该值由池容量反推，用于部署预算比较，不是逐请求增量显存实测。
- 上报 KV tokens 是**请求共享的逻辑总量**，不是单请求上下文上限
  （0731 `max_model_len=1048576`；4.1f `max_model_len=131072`）。

## 总览

| 项目 | DeepSeek-V4-Flash-0731 | DeepSeek-V4.1-Flash | Kimi-K2.5-NVFP4 |
|---|---|---|---|
| 数据来源 | 0731 部署归档，v10 | 4.1f 部署归档，v6 A/B off | 用户提供的测试截图 |
| 卡型 / 卡数 | RTX PRO 6000 96GB × 2 | RTX PRO 5000 72GB × 8 | RTX PRO 6000 96GB × 8 |
| TP | 2 | 8 | 8（用户确认） |
| 权重量化 | `deepseek_v4_fp8` | - | NVFP4（用户注明） |
| KV dtype | FP8 | FP8 | `fp8_e4m3`（默认 `auto` 解析，未显式指定，见 §2.4） |
| 单独的每卡模型加载占用 | - | 50.14 GiB（`Model loading took`） | 62.5 GB（截图“模型权重”） |
| 每卡权重 + non-torch | 82.2 GiB（合并口径） | 52.17 GiB | - |
| 全卡模型加载占用合计 | - | ≈401.12 GiB（50.14 × 8） | ≈500 GB（62.5 × 8，按单卡账等量外推） |
| 全卡权重 + non-torch 合计 | ≈164.4 GiB（82.2 × 2） | ≈417.36 GiB（52.17 × 8） | - |
| 每卡静态开销（截图口径，CUDA Graph/NCCL 等） | - | - | 19.8 GB |
| 每卡非 KV 固定预算（各来源口径） | ≈83.95 GiB | ≈54.95 GiB | ≈82.3 GB（62.5 + 19.8） |
| 主机内存额外占用 | - | Engram 表 188.83 GiB（TP8 合计，≈23.6 GiB/rank） | - |
| 显存预算参数 | `gpu_memory_utilization=0.965` | `gpu_memory_utilization=0.95` | `mem-fraction-static=0.9` |
| KV 池（每卡） | 7.6 GiB | 12.78 GiB | 10.75 GB |
| 上报 KV tokens / 截图最高 tokens | 1,145,270 | 5,236,339（完整验证另报 5,244,362） | 328,538（256K 配置）；328,597（8K 配置） |
| KV 密度（每卡预算口径） | ≈150,690 tokens/GiB | ≈409,730 tokens/GiB | ≈30,560 tokens/GiB（由截图两值相除） |
| 每 token KV（每卡预算口径） | ≈7.0 KiB | ≈2.6 KiB | ≈34.3 KiB（MLA 61 层 × 576 元素 × 1 B，见 §2.4） |
| 每 1M tokens KV（每卡预算口径） | ≈6.64 GiB | ≈2.44 GiB | ≈32.72 GiB |
| 每 1M tokens KV（全卡预算口径） | ≈13.27 GiB（TP2） | ≈19.53 GiB（TP8） | ≈261.8 GiB（TP8 ×8，KV 复制假设未核验） |
| 单卡剩余显存 | - | - | 2.95 GB（256K 配置）；5.95 GB（8K 配置） |

> 合计值表示各卡占用之和，可能含复制参数或运行时开销，不等于磁盘 checkpoint 大小。
> Kimi 两个 0.9 配置的 KV 接近，但剩余显存不同，保留各自读数。
> 两种显存预算参数的实现口径未核验，不把相同小数当成完全等价配置。

## 1. 模型权重实际占用

### 0731（PRO 6000 96GB，TP2，util 0.965）

vLLM 启动日志的每 rank 显存账（与利用率无关的固定部分）：

```
device total              94.97 GiB
weights + non-torch       82.2  GiB     <- 权重与非 PyTorch 开销合并
peak activation           1.2   GiB
CUDA graph pool           0.55  GiB
固定开销合计              83.95 GiB     (88.4% of 94.97)
利用率下限                0.884
```

- 归档里**没有**单独的 `Model loading took … GiB` 行，只有合并值 82.2 GiB。
  纯权重占用填 `-`，不借用其他模型的 non-torch 开销反推。
- 该部署 checkpoint 的磁盘实际字节数为 `-`。仓库旧文档的“~200GB”是近似说明；
  2026-07-22 的 `DeepSeek-V4-Flash` 159.6 GB 清单早于 0731，
  不能证明本部署的 `DeepSeek-V4-Flash-0731` 权重大小，因此不纳入实测表。

证据：`deployments/ds4-flash-0731/v10/reports/performance-20261011-tp2-u965.md:29-42`、
`deployments/ds4-flash-0731/reports/tp-sweep.md:207-209`

### 4.1f（PRO 5000 72GB，TP8，util 0.95）

启动日志逐 rank 一致：

```
Model loading took           50.14 GiB     <- 模型加载显存，8 个 rank 全部相同
consumed memory (weights+non-torch) 52.17 GiB
peak activation               0.83 GiB
CUDAGraph memory              1.95 GiB  (实测区间 1.93–1.95)
固定开销合计                 54.95 GiB  (77.3% of 71.12)
device free on startup        69.45/71.12 GiB
```

- 模型加载显存合计 ≈ 50.14 × 8 = **401.12 GiB**，保留日志口径，
  不据此推断磁盘 checkpoint 的实际字节数；磁盘大小填 `-`。
- **Engram 表不在 GPU 上**：`Engram mapped-host RAM: 188.83 GiB packed tables across TP8`，
  每 rank 两层各 11.80 GiB，合计 23.60 GiB/rank。这是 pinned host RAM，
  计入主机内存预算而不是卡上显存。

证据：`deployments/ds41-flash-pro5000-tp8/bench-oneshot-ab-20261013/off/server.log:22,105-112,145,164-172,295-310`、
`deployments/ds41-flash-pro5000-tp8/README.md:240`、
`models/deepseek-v4.1-flash/r37/release.md:66-67`

### Kimi-K2.5-NVFP4（8 × PRO 6000 96GB，TP8）

用户提供的启动命令（SGLang）：

```bash
sglang serve --model-path /mnt/modules/Kimi-K2.5-NVFP4 \
  --tp 8 \
  --trust-remote-code \
  --tool-call-parser kimi_k2 \
  --reasoning-parser kimi_k2 \
  --quantization modelopt_fp4 \
  --mem-fraction-static 0.9 \
  --context-length 8192
```

该命令**没有传 `--kv-cache-dtype`**，KV dtype 走 SGLang 默认值 `auto`；
在本 checkpoint 上 `auto` 解析为 FP8 E4M3，依据见 §2.4。

截图给出的“满载”单卡账如下，单位沿用原图的 GB：

| 项目 | 单卡占用 | 8 卡合计（按单卡账等量外推） |
|---|---:|---:|
| 模型权重 | 62.5 GB | ≈500 GB |
| 静态开销（CUDA Graph/NCCL 等） | 19.8 GB | ≈158.4 GB |
| KV Cache 池 | 10.75 GB | ≈86 GB |
| 安全余量（Free） | 2.95 GB | ≈23.6 GB |

该单卡账合计为 96 GB，与截图的标称容量账一致；缺少原始日志，
无法将 19.8 GB 继续拆成图池、通信池和其他开销。
截图 “GB” 的含义由 §2.4 的算术自检确定为二进制 GiB。
8 卡合计是算术外推，未有逐卡快照核验。
TP8 与启动命令由用户补充确认。模型磁盘占用、主机 RAM 占用、镜像版本及测试日期均为 `-`。

证据：本次对话中用户提供的 Kimi-K2.5-NVFP4 测试截图、TP8 配置与启动命令。

## 2. KV 大小

### 实测对照

| 模型 | 卡型（可用） | util | 每卡 KV | 上报 KV tokens | 密度 tokens/GiB | 每 token |
|---|---:|---:|---:|---:|---:|---:|
| 0731（v10，TP2，KK 镜像） | PRO 6000 96GB（94.97 GiB） | 0.965 | 7.6 GiB | 1,145,270 | ≈150,690 | ≈7.0 KiB |
| 0731（v2，TP2，KK 镜像） | PRO 6000 96GB | 0.975 | 8.55 GiB | 1,288,411 | ≈150,690 | ≈7.0 KiB |
| 0731（v1，旧 r27 镜像） | PRO 6000 96GB | 0.88 | 17.99 GiB | 1,658,649 | ≈92,200 | ≈11.6 KiB |
| 4.1f（v6，TP8） | PRO 5000 72GB（71.12 GiB） | 0.95 | 12.78 GiB | 5,236,339 | ≈409,730 | ≈2.6 KiB |
| Kimi-K2.5-NVFP4（TP8，8K 配置） | 8 × PRO 6000 96GB | 0.9（`mem-fraction-static`） | 10.75 GiB | 328,597（截图最高 tokens） | ≈30,560 | ≈34.3 KiB |
| Kimi-K2.5-NVFP4（TP8，128K 配置） | 8 × PRO 6000 96GB | 0.8（`mem-fraction-static`） | 1.34 GiB | 40,898（截图最高 tokens） | ≈30,560 | ≈34.3 KiB |
| Kimi-K2.5-NVFP4（TP8，256K 配置） | 8 × PRO 6000 96GB | 0.9（`mem-fraction-static`） | 10.75 GiB | 328,538（截图最高 tokens） | ≈30,560 | ≈34.3 KiB |

- 0731 的 150,690 tokens/GiB 是报告里给出的实测密度（`performance-20261011-tp2-u965.md:39`）；
  4.1f 的密度由 5,236,339 ÷ 12.78 GiB 得出。
- 4.1f 的 v6 完整验证（`bench-oneshot-off-ctx-20261013`）KV 预算为 **5,244,362** tokens，
  与 A/B off 启动的 5,236,339 差异来自 block 取整与启动间波动，不构成配置版本差异。
- 0731 的 v1 使用 TP3，v10 使用 TP2，镜像与调度参数也不同。
  两者的每卡有效密度差约 1.63 倍，不能单独归因于镜像。
- Kimi 的最高 tokens 与 DeepSeek 的上报逻辑池容量并列保留，但截图缺少字段定义，
  不将它解读为已验证的单请求最大输入长度。
- Kimi 的密度与每 token 值是截图两列相除 + MLA 尺寸自检的结果（见下节），不是日志直出；
  三行互相一致，但来源仍为截图。

证据：`deployments/ds4-flash-0731/v10/reports/performance-20261011-tp2-u965.md:39,44-50`、
`deployments/ds4-flash-0731/v1/logs/original-runtime.log:7-8`、
`deployments/ds41-flash-pro5000-tp8/bench-oneshot-ab-20261013/off/server.log:214,218`、
`deployments/ds41-flash-pro5000-tp8/README.md:240`

### Kimi 截图的三组原始参数

| `--mem-fraction-static` | `--context-length` | 单卡 KV（原图） | 最高 tokens（原图） | 单卡显存剩余（原图） |
|---:|---:|---:|---:|---:|
| 0.9 | 8192（8K） | 10.75 GB | 328,597 | 5.95 GB |
| 0.8 | 131072（128K） | 1.34 GB | 40,898 | 15.24 GB |
| 0.9 | 262144（256K） | 10.75 GB | 328,538 | 2.95 GB |

0.8 / 128K 行的最高 tokens 为 40,898，低于配置的 context length 131072，
保留原图读数，不将配置值当作已经成功完成的上下文测试长度。
“满载账”的 2.95 GB Free 对应 256K 行；8K 行另有 5.95 GB 的剩余记录，
截图未说明差异原因，不合并为一个余量。

### Kimi KV dtype：默认 `auto` 解析为 FP8 E4M3

启动命令没有传 `--kv-cache-dtype`，走 SGLang 默认值 `auto`。**`auto` 不是无条件 FP8**，
它按 checkpoint 的量化元数据解析，链路如下：

1. SGLang 文档：`--kv-cache-dtype` 默认 `auto`，含义是“use model data type”；
   显式启用 FP8 需要传 `--kv-cache-dtype fp8_e4m3` / `fp8_e5m2`。
2. SGLang 源码 `python/sglang/srt/mem_cache/kv_cache_dtype.py::configure_kv_cache_dtype`：
   `auto` 分支读取 `quant_config.kv_cache_quant_algo`，**仅当该值为字符串 `"FP8"`** 时
   解析为 `torch.float8_e4m3fn`；否则回落到 `model_dtype`（本 checkpoint 为 bf16）。
3. `nvidia/Kimi-K2.5-NVFP4` 的量化元数据声明了 FP8 KV：
   - `hf_quant_config.json` → `"quantization": {"quant_algo": "NVFP4", "kv_cache_quant_algo": "FP8", ...}`
   - `config.json` → `quantization_config.kv_cache_scheme = {"type": "float", "num_bits": 8, "dynamic": false}`；
     SGLang 的 `ModelOptFp4Config.from_config()` 在缺 `kv_cache_quant_algo` 时由该字段推导为 `"FP8"`。

**结论：默认就是 FP8，解析结果为 `fp8_e4m3`，无需显式传参。**

算术自检（同时解释了截图 “GB” 实为 GiB）：
Kimi-K2.5 是 DeepSeek-V3 架构的 MLA 模型，`num_hidden_layers=61`、
`kv_lora_rank=512`、`qk_rope_head_dim=64`，每 token 压缩 KV = 61 × (512 + 64) = **35,136 元素**。

| 截图行 | 最高 tokens | × 35,136 B | 折算 | 截图值 |
|---|---:|---:|---|---:|
| 0.9 / 256K | 328,538 | 11,543,511,168 B | 10.750 GiB / 11.54 GB | 10.75 GB |
| 0.9 / 8K | 328,597 | 11,545,584,192 B | 10.752 GiB / 11.55 GB | 10.75 GB |
| 0.8 / 128K | 40,898 | 1,436,992,128 B | 1.338 GiB / 1.44 GB | 1.34 GB |

三行都在 **1 字节/元素（FP8）** 下与截图逐位吻合；若是 bf16（2 字节），同样容量只能装约一半 tokens。
因此截图数据同时支持两个判断：(a) 默认 KV 按 FP8 分配；(b) 截图的 “GB” 是二进制 GiB。

限制：该结论依赖 `/mnt/modules/Kimi-K2.5-NVFP4` 保留原始量化元数据。若本地重新量化，
或删除/改写了 `hf_quant_config.json` 与 `config.json` 里的 `quantization_config`，
`auto` 会回落到 bf16。本地副本未核验。

来源：SGLang `Server Arguments` 文档与 `kv_cache_dtype.py` 源码（公开）；
`nvidia/Kimi-K2.5-NVFP4` 的 `hf_quant_config.json`、`config.json`（公开仓库，未下载权重）。

### 统一到 PRO 6000 96GB 的估算

用 `KV_GiB ≈ util × 94.97 − 固定开销` 换算，固定开销按各自实测值代入
（0731 83.95 GiB；4.1f 54.95 GiB），密度按上表实测值：

| 模型 | util | 预算 | 固定开销 | KV/rank | 估算 KV tokens |
|---|---:|---:|---:|---:|---:|
| 0731（实测，本来就是 PRO 6000） | 0.965 | 91.65 GiB | 83.95 | 7.60 GiB | 1,145,270（实测） |
| 0731（估算） | 0.95 | 90.22 GiB | 83.95 | 6.27 GiB | ≈945,000 |
| 4.1f（估算） | 0.95 | 90.22 GiB | 54.95 | 35.27 GiB | ≈14,450,000 |
| 4.1f（估算） | 0.965 | 91.65 GiB | 54.95 | 36.70 GiB | ≈15,040,000 |
| Kimi-K2.5-NVFP4（截图实测，原单位 GB） | 0.9（`mem-fraction-static`） | - | 82.3 GB（权重 + 静态开销） | 10.75 GB | 328,538 / 328,597（原图，非估算） |
| Kimi-K2.5-NVFP4（截图实测，原单位 GB） | 0.8（`mem-fraction-static`） | - | - | 1.34 GB | 40,898（原图，非估算） |

以上 DeepSeek 估算保持各自 TP（0731 TP2，4.1f TP8）和运行参数不变，
只统一卡型与利用率，**没有统一参与卡数**。约 15 倍的逻辑池容量差同时含有
总卡数、每卡固定开销和缓存布局的影响，不能当作模型固有的 KV 效率倍数。
Kimi TP8 已在 PRO 6000 上测得，直接保留截图记录；缺少统一单位与预算参数定义，
不外推其 0.95 / 0.965 的容量。

### 单请求长上下文的最低利用率

- 0731：一条完整 1M（1,048,576）token 请求需要 **6.96 GiB** KV/rank，
  对应最低 `gpu_memory_utilization ≈ 0.958`；0.965 给出 1.09× 的 1M 容量余量。
  已在 0.965 上实测服务端接受 999,975 prompt tokens 并正常作答。
- 4.1f：`max_model_len=131072`，单请求上限远低于 KV 池容量
  （启动日志 `Maximum concurrency for 131,072 tokens per request: 39.95x`），
  在已归档配置中，一条 131072-token 请求小于上报的逻辑池容量；
  这不是对所有运行状态的显存保证。

## 3. 结论与限制

1. **权重**：0731 每卡 82.2 GiB 是权重 + non-torch，单独权重为 `-`；
   4.1f 每卡模型加载占用 50.14 GiB，8 卡合计约 401.12 GiB，另有 188.83 GiB Engram 在主机内存；
   Kimi 截图每卡权重 62.5 GB，8 卡等量外推约 500 GB。三者磁盘实际大小均为 `-`。
2. **KV**：0731 TP2 为 7.6 GiB/卡、1.145M 逻辑 tokens；
   4.1f TP8 为 12.78 GiB/卡、5.236M（另一次完整验证 5.244M）逻辑 tokens；
   Kimi TP8 截图为 10.75 GiB/卡、约 328.5K 最高 tokens，0.8 配置另报 1.34 GiB / 40,898。
   按 DeepSeek 全卡池预算反推，每 1M 逻辑 tokens 分别约 13.27 / 19.53 GiB；
   Kimi 每卡约 32.72 GiB/M tokens，但其池是否在 TP 间复制未核验，不与其他两行直接并列。
   不能仅凭每卡 KiB/token 判断跨 TP 的模型 KV 效率。
3. **Kimi 的 KV dtype**：启动命令未传 `--kv-cache-dtype`，走默认 `auto`；
   该 checkpoint 的量化元数据声明 `kv_cache_quant_algo = "FP8"`，
   SGLang 因此解析为 `fp8_e4m3`。截图三行 tokens×35,136 B 与池容量逐位吻合，
   反证其为 1 字节/元素而非 bf16。若本地副本的量化元数据被改动，该默认会回落到 bf16。
4. **估算口径**：PRO 6000 换算假设 `peak activation` 与 `CUDA graph pool` 与 PRO 5000 相同。
   CUDA graph 池实际随 `max_cudagraph_capture_size` 变化（0731 用 48，4.1f 用 128），
  换算结果应视为量级估算而非可复现配置。
5. **不能混用的口径**：磁盘 checkpoint 大小、模型加载显存和 weights + non-torch 分开记录；
   Kimi 的 “GB” 经算术自检为 GiB，与另两行同为二进制口径，但仍保留原文字样。
   KV 密度须同时考虑 TP、镜像、缓存布局和运行参数；两种显存预算参数未证实等价。
6. 同机另有 4.1f 的 NVFP4 变体（`deployments/ds41-flash-nvfp4-pro5000-tp8`），
   每卡权重 44.87 GiB、KV 可用 18.12 GiB/rank，未纳入本文对比。

## 证据索引

| 数据 | 来源 |
|---|---|
| 0731 固定开销 83.95 GiB、KV 密度、util 表 | `deployments/ds4-flash-0731/v10/reports/performance-20261011-tp2-u965.md` |
| 0731 显存账与利用率下限 | `deployments/ds4-flash-0731/reports/tp-sweep.md` |
| 0731 旧 r27 基线 KV（17.99 GiB / 1,658,649） | `deployments/ds4-flash-0731/v1/logs/original-runtime.log` |
| 0731 当前配置摘要（KV 1,145,270） | `deployments/ds4-flash-0731/v10/config.json` |
| 4.1f 每卡模型加载显存 50.14 GiB、固定开销 54.95 GiB | `deployments/ds41-flash-pro5000-tp8/bench-oneshot-ab-20261013/off/server.log` |
| 4.1f Engram 188.83 GiB host RAM | `models/deepseek-v4.1-flash/r37/release.md`、各 `bench-*/server.log` |
| 4.1f v6 完整验证 KV 5,244,362；v1 另报每卡 12.75 GiB（不同批次） | `deployments/ds41-flash-pro5000-tp8/README.md` |
| 4.1f 当前配置（v6） | `deployments/ds41-flash-pro5000-tp8/compose.yaml` |
| Kimi 单卡权重 62.5 GB、静态开销 19.8 GB、三组参数与 KV/余量、TP8、启动命令 | 用户本次提供的 Kimi-K2.5-NVFP4 测试截图、TP8 配置与 `sglang serve` 启动命令（本地图片文件路径：`-`） |
| SGLang `--kv-cache-dtype` 默认值语义 | SGLang 官方 Server Arguments 文档；`python/sglang/srt/mem_cache/kv_cache_dtype.py::configure_kv_cache_dtype` |
| Kimi checkpoint 声明 FP8 KV | `nvidia/Kimi-K2.5-NVFP4` 的 `hf_quant_config.json`（`kv_cache_quant_algo: "FP8"`）与 `config.json`（`kv_cache_scheme` 8-bit float、61 层、`kv_lora_rank` 512） |
| SGLang 解析 `kv_cache_quant_algo` 的位置 | `python/sglang/srt/layers/quantization/modelopt_quant.py::ModelOptFp4Config.from_config` |
| SGLang 相关已知问题（原 checkpoint FP8 KV 慢） | `troubleshooting/common-issues.md`、`models/kimi-k25.md`（本地归档） |
