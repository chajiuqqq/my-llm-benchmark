# pro6000-qwen4-35b-a3b-vllm-tp1-pp1

Qwen4-35B-A3B（BF16 + NVFP4 KV cache + MTP）在 aiserver03 单张 RTX PRO 6000
Blackwell（96 GB，PCIe 无 NVLink）上的 vLLM TP1/PP1 性能测试。

本记录含两轮：

| 轮次目录 | 配置 | GPU | 内容 |
|---|---|---|---|
| `full-20261206` | 前缀缓存开、MTP-7、`max_tokens=8192`、`block_size=3360` | GPU5 | full 5 轮 |
| `full-20261208` | 前缀缓存关、MTP-3、`max_tokens=1024`、block_size 自动 | GPU1 | full 5 轮 |
| `peak-20261208` | 同上 | GPU1 | peak 3 轮，并发阶梯 1–128 |

部署脚本：[`deployment/qwen4-35b-a3b-pro6000-tp1-deploy.sh`](../../deployment/qwen4-35b-a3b-pro6000-tp1-deploy.sh)。

## 2026-12-08 轮（当前配置）

| 项 | 值 |
|---|---|
| 模型 | `Qwen4-35B-A3B`（`/data/Qwen4-35B-A3B`，BF16，磁盘 113.6 GB / GPU 常驻约 68 GiB） |
| 引擎 | `vllm/vllm-openai:qwen4`（vLLM `0.1.dev26393+gf247de72b`），TP1 / PP1 |
| 推测解码 | MTP，`num_speculative_tokens=3`，`index_share_for_mtp_iteration=true` |
| 缓存 | **前缀缓存关闭**（`--no-enable-prefix-caching`）；`--kv-cache-dtype nvfp4`，indexer KV `fp8` |
| 硬件 | aiserver03 `10.10.80.30`，**GPU1**，驱动 580.178.04 |
| 上下文 | `max_model_len=262144`，`max_num_seqs=64`，`max_num_batched_tokens=8192`，`gpu_memory_utilization=0.92` |
| block size | **自动推算 2176**（未传 `--block-size`） |
| KV cache | 2,050,468 tokens |
| 输出上限 | `max_tokens=1024` |

### full 结论（5 轮中位数）

| 场景 | C1 | C2 | C4 | C8 | C16 | C32 |
|---|---:|---:|---:|---:|---:|---:|
| 0（89 tok） | 170.96 | 275.36 | 442.87 | 676.71 | 1045.98 | 1589.59 |
| 4K | — | — | 416.64 | 624.15 | 929.56 | — |
| 32K | — | — | — | — | — | — |
| 128K | — | — | — | — | — | — |
| 256K（260096 tok） | 53.05 | — | — | — | — | — |

冷 prefill（C1，5 轮中位数）：8K TTFT 0.352 s / 23280 tok/s；32K TTFT 1.290 s / 25411 tok/s。

推测解码 accepted length 中位数约 2.0–2.1（MTP-3 每次草稿 3 tok）。

### peak 结论（3 轮中位数）

短提示（context=0）：

| 并发 | 合计 TPS | 增幅 | 单请求 TPS | 有效并发 |
|---:|---:|---:|---:|---:|
| 1 | 172.48 | — | 173.34 | 1.0 |
| 2 | 267.96 | +55.4% | 135.78 | 2.0 |
| 4 | 438.00 | +63.5% | 110.82 | 4.0 |
| 8 | 671.12 | +53.2% | 86.66 | 8.0 |
| 16 | 1037.73 | +54.6% | 67.22 | 16.0 |
| 32 | 1592.88 | +53.5% | 51.27 | 31.9 |
| 48 | 1783.28 | +12.0% | 42.37 | 42.9 |
| 64 | 1778.80 | **-0.3%** | 42.25 | 42.9 |
| 96 | 1810.54 | +1.8% | 42.39 | 42.9 |
| 128 | 1799.20 | -0.6% | 42.27 | 42.9 |

- **峰值档位 C96，合计 1810.54 tok/s；承载并发 48。**
- **触发条件为吞吐停滞**：C64 相对 C48 增幅 -0.3%，低于 5% 阈值。单请求 TPS
  42.25 仍高于 20，未触发该条件。
- C48 及以上有效并发恒为 42.9（`max_num_seqs=64` 下受 KV 容量限制），
  因此 C48 之后吞吐不再增长；阶梯已覆盖到拐点后三档（C64/C96/C128）确认平台期。

长上下文（32K）：

| 并发 | 合计 TPS | 增幅 | 单请求 TPS | 有效并发 |
|---:|---:|---:|---:|---:|
| 1 | 142.45 | — | 172.57 | 0.9 |
| 2 | 206.64 | +45.1% | 123.49 | 2.0 |
| 4 | 297.07 | +43.8% | 85.57 | 3.9 |
| 8 | 442.19 | +48.9% | 60.24 | 7.8 |
| 16 | 419.41 | **-5.2%** | 22.34 | 15.4 |
| 32 | 354.43 | -15.5% | **19.66** | 26.5 |
| 48 | 397.82 | +12.2% | 19.66 | 26.5 |

- **峰值档位 C8，合计 442.19 tok/s；承载并发 8。**
- **触发条件为吞吐停滞**：C16 相对 C8 增幅 -5.2%，低于 5% 阈值。
- C32 起单请求 TPS 19.66 **低于 20**，两个条件同时成立。
- C64/C96/C128 三轮全部缺失：KV 预算不足（`64 × (32768 + 1024) = 2,162,688 > 2,050,468`），
  计划阶段即跳过。受 KV 预算限制，32K 最高实测并发为 48。

单请求 TPS 全部取 `output_tps_per_user_avg`，未用 `aggregate_tps / C` 代替。

## 无效格子说明

### full-20261208

`work_exit=1`，21 格 INVALID：

- **4K C1/C2/C32、32K 全部、128K 全部、256K C2+**：`capacity_limited` /
  `underfilled` / 有效并发低于目标 95%。256K 场景单请求需 260096 tokens，
  KV 预算 2,050,468 只够 7 个并发。
- **256K C1 合计 TPS 53.05 但单请求 183.46**：TTFT 约 10.7 s 占掉 30 s 测量窗口
  的三分之一，`aggregate_tps` 按窗口内输出量计算，`output_tps_per_user_avg`
  排除 TTFT。两者口径不同，不是数据错误。

未降低并发或缩短输出。

## 与 2026-12-06 轮的对比

| 项 | full-20261206 | full-20261208 |
|---|---|---|
| 前缀缓存 | 开 | 关 |
| MTP | 7 | 3 |
| `max_tokens` | 8192 | 1024 |
| block size | 显式 3360（运行时 6720） | 自动 2176 |
| KV cache | 936,970 tokens | 2,050,468 tokens |
| 0 场景 C32 合计 TPS | 无效（有效并发 7） | 1589.59 |
| 0 场景最高有效并发 | C4 | C32 |

**两轮不可直接做同口径对比**：前缀缓存、MTP 草稿数、输出上限、block size 与
KV 预算全部不同，吞吐差异不能归因给单一开关。KV 预算翻倍主要来自
`max_tokens` 从 8192 降到 1024（每请求预留 KV 减少）与 block size 变小。

## 与部署相关的三个坑

1. **镜像必须用 `vllm/vllm-openai:qwen4`**：仓库固定的
   `registry.pintechs.com/cg-img-base/vllm/vllm-openai:v0.29.0` 只注册了
   `Qwen4Exp*` 架构，无法解析权重声明的 `Qwen4MoeForConditionalGeneration`。
2. **前缀缓存必须显式关闭**：该版本 `enable_prefix_caching` 默认取模型的
   `is_prefix_caching_supported`（Qwen4 为 True），不传 `--enable-prefix-caching`
   仍然是开启的。开关是 `BooleanOptionalAction`，只有 `--no-enable-prefix-caching`
   能关掉。
3. **MTP 5–8 需要显式 `--block-size`**：QSA indexer 的 ring capacity 为
   `round_up(compress_ratio + num_speculative_tokens, compress_ratio)`，
   `indexer_compress_ratio=4` 时 MTP ≤ 4 得 8、MTP 5–8 得 12。自动推导的
   block size 是 8 的倍数但不是 12 的倍数，MTP 7 会在 KV cache 初始化时断言失败
   （`QSA ring capacity 12 must divide the attention block size 2240`）。
   MTP ≤ 4 无需覆盖。

## 未做的事

- 未更新站点与 `reports/` 跨记录汇总。
