# pro6000-qwen4-35b-a3b-vllm-tp1-pp1

Qwen4-35B-A3B（BF16 + NVFP4 KV cache + MTP-7）在 aiserver03 单张 RTX PRO 6000
Blackwell（96 GB，PCIe 无 NVLink）上的 vLLM TP1/PP1 基础性能测试。

| 项 | 值 |
|---|---|
| 模型 | `Qwen4-35B-A3B`（`/data/Qwen4-35B-A3B`，BF16，磁盘 113.6 GB / GPU 常驻约 68 GiB） |
| 引擎 | `vllm/vllm-openai:qwen4`（vLLM `0.1.dev26393+gf247de72b`），TP1 / PP1 |
| 推测解码 | MTP，`num_speculative_tokens=7`，`index_share_for_mtp_iteration=true` |
| 缓存 | 前缀缓存开启；`--kv-cache-dtype nvfp4`，indexer KV `fp8` |
| 硬件 | aiserver03 `10.10.80.30`，GPU5，驱动 580.178.04 |
| 上下文 | `max_model_len=262144`，`max_num_seqs=64`，`max_num_batched_tokens=8192`，`gpu_memory_utilization=0.92`，`block_size=3360` |
| KV cache | 936,970 tokens |
| 轮次 | `full-20261206`，5 轮，decode `0,4k,32k,128k,256k` × `1,2,4,8,16,32`，冷 prefill `8k,32k` |

部署脚本：[`deployment/qwen4-35b-a3b-pro6000-tp1-deploy.sh`](../../deployment/qwen4-35b-a3b-pro6000-tp1-deploy.sh)；
本记录专属 bench 脚本：[`full-20261206/bench-full.sh`](full-20261206/bench-full.sh)。

## 结论（5 轮中位数）

| 场景 | C1 合计 TPS | C2 合计 TPS | C4 合计 TPS | C1 单请求 TPS |
|---|---:|---:|---:|---:|
| 0（89 tok） | 114.39 | 180.93 | 291.88 | 113.80 |
| 4K | 112.76 | 187.13 | 300.72 | 113.86 |
| 32K | — | 184.68 | 299.17 | — |
| 128K | 108.27 | 182.85 | 291.77 | 110.43 |
| 256K（252928 tok） | 113.77 | 182.70 | — | 115.57 |

冷 prefill（C1，5 轮中位数）：8K TTFT 0.368 s / 22274 tok/s；32K TTFT 1.293 s / 25342 tok/s。

推测解码：各场景 accepted length 中位数 1.90–2.04（MTP-7 每次草稿 7 tok，实际接受约 2），
verifier steps/s 约 57（C1）/ 93（C2）/ 146（C4）。逐轮数值见 `results/samples.csv`。

完整表格见 [`full-20261206/results/summary.md`](full-20261206/results/summary.md)，
逐轮指标见 `results/samples.csv`，原始 JSON 与日志同目录。

## 有效并发受 KV 容量限制

本轮 `work_exit=124`（客户端 timeout 到时收尾，teardown 正常），主因是**容量受限**：

- **C8 及以上全部 INVALID**：KV cache 仅 936,970 tokens（BF16 权重占 68 GiB，
  剩余 17.06 GiB 给 KV）。每个请求按 `max_tokens=8192` 生成，加上 block size
  被对齐到 6720 tokens，稳态下同时在跑的请求只有 6–7 个，其余因 `capacity` 排队
  （`num_requests_waiting_by_reason{reason="capacity"}`）。表现为
  `warmup_timeout` + `effective_concurrency` 6–7 < 目标，
  0/4K/32K 场景的 C8/C16/C32 均如此。
- **32K C32、128K C8+、256K C4+ 计划阶段即缺失**：KV 预算不足，格子没有生成。
- **两格因输出循环被判无效**：`4K × C8`（第 4 轮）与 `32K × C1`（第 4 轮）
  触发 `loop_detected`，`aggregate_tps=-3.0` 哨兵值，原始证据在对应 JSON。
  按「任一轮无效则整格 INVALID」，`32K × C1` 整格无中位数（其余 4 轮
  合计 TPS 为 111.94 / 117.59 / 115.09 / 116.99）。

未降低并发或缩短输出；受 KV 预算限制，各场景最高有效实测并发为
0/4K/32K → C4，128K → C4，256K → C2。

## 与部署相关的两个坑

1. **镜像必须用 `vllm/vllm-openai:qwen4`**：仓库固定的
   `registry.pintechs.com/cg-img-base/vllm/vllm-openai:v0.29.0` 只注册了
   `Qwen4Exp*` 架构，无法解析权重声明的 `Qwen4MoeForConditionalGeneration`
   （`AutoConfig` 直接报 `model type qwen4_moe` 不识别）。
2. **MTP 7 需要显式 `--block-size`**：QSA indexer 的 ring capacity 为
   `round_up(compress_ratio + num_speculative_tokens, compress_ratio)`，
   `indexer_compress_ratio=4` 时 MTP ≤ 4 得 8、MTP 5–8 得 12。自动推导的
   block size 2240 是 8 的倍数但不是 12 的倍数，MTP 7 会在 KV cache 初始化时
   断言失败（`QSA ring capacity 12 must divide the attention block size 2240`）。
   显式传 `--block-size 3360`（12、16、64 的公倍数）后启动成功；
   运行时 mamba 页对齐进一步把有效 block size 提到 6720。

## 未做的事

- 未跑峰值吞吐与承载并发阶梯（README 第 6 节）：当前 KV 预算下有效并发上限约 7，
  阶梯无法覆盖到拐点之后，需先解决容量问题（如换 FP8 权重）再测。
- 未更新站点与 `reports/` 跨记录汇总。
