# gb10-qwen4-35b-a3b-vllm-tp1-pp1

Qwen4-35B-A3B 在 spark-189a 单张 NVIDIA GB10（121.69 GiB 统一内存）上的 vLLM TP1/PP1 基础性能测试，
开启前缀缓存、MTP-7 推测解码。

| 项 | 值 |
|---|---|
| 模型 | `Qwen4-35B-A3B-FP8`（`/home/devv/models/Qwen4-35B-A3B-FP8`，57G，ModelScope） |
| 引擎 | vLLM `0.1.dev26393+gf247de72b`（镜像 `vllm/vllm-openai:qwen4`，aarch64），TP1 / PP1 |
| 硬件 | spark-189a `10.10.20.79`，1 × NVIDIA GB10，驱动 580.196.07 |
| 上下文 | `max_model_len=262144`，`max_num_seqs=64`，`max_num_batched_tokens=8192`，`block_size=3360`，`gpu_memory_utilization=0.8` |
| KV cache | `kv_cache_dtype=fp8`，`indexer_kv_dtype=fp8`，983,849 tokens（Maximum concurrency 3.75x @262144） |
| 推测解码 | MTP-7，`index_share_for_mtp_iteration=true`；实测接受长度 2.00–2.18 tok/step |
| 前缀缓存 | 开启（`enable_prefix_caching=True`） |
| 轮次 | `full-20261207`：5 轮，decode `0,4k,32k,128k,256k` × `1,2,4,8,16,32`，冷 prefill `8k,32k` |

部署脚本：[`deployment/qwen4-35b-a3b-gb10-spark189a-tp1-deploy.sh`](../../deployment/qwen4-35b-a3b-gb10-spark189a-tp1-deploy.sh)；
本记录专属 bench 脚本：[`full-20261207/bench-full.sh`](full-20261207/bench-full.sh)。

## 与请求配置的两处偏离（必读）

1. **KV dtype 用 `fp8`，不是 recipe 的 `nvfp4`。** GB10 的 compute capability 是 `(12,1)`，
   而镜像内 FlashInfer 0.7.6 的 `flashinfer.experimental.cake_qsa_nvfp4` 只映射 `(12,0)→sm_120a`，
   `arch_for_capability((12,1))` 返回 `None`，vLLM 在 KV cache 初始化阶段直接报错
   `QSA NVFP4 on SM12x requires cake_qsa_nvfp4 kernel sources`。NVFP4 KV 在本机是硬限制，
   需等 FlashInfer 支持 SM121。QSA 本身支持 `fp8`，故改用 `fp8`。
2. **权重用 FP8 checkpoint，不是 BF16。** 请求的 `/home/devv/models/Qwen4-35B-A3B`（106G BF16）
   在本机无法服务：`gpu_memory_utilization=0.85` 时加载权重耗尽统一内存，内核报
   `NVRM: NV_ERR_NO_MEMORY`，主机失去响应需重启。FP8 checkpoint（`server.log` 记录
   `Checkpoint size: 56.03 GiB`、`Model loading took 37.5 GiB`）可稳定运行。

完整过程见 [`full-20261207/maintenance.log`](full-20261207/maintenance.log)。

## 基础矩阵结论（`full-20261207`，5 轮中位数）

| 场景 | C1 合计 TPS | C2 合计 TPS | C4 合计 TPS | C8 合计 TPS | C1 单请求 TPS |
|---|---:|---:|---:|---:|---:|
| 0（89 tok） | 22.18 | 37.20 | 56.93 | 89.34 | 22.85 |
| 4K | 22.37 | 38.22 | 58.06 | 90.73 | 22.85 |
| 32K | 21.87 | 37.66 | 57.48 | 93.61 | 22.23 |
| 128K | 21.21 | 37.66 | 57.68 | — | 21.30 |
| 256K（252928 tok） | 21.67 | 36.80 | — | — | 21.62 |

完整表格见 [`full-20261207/results/summary.md`](full-20261207/results/summary.md)，
逐轮指标见 `results/samples.csv`，原始 JSON 与日志同目录。

### 冷 prefill（client 口径，5 轮中位数）

| 输入 | tok/s |
|---:|---:|
| 8192 | 5209 |
| 32768 | 5666 |

### 无效格子说明

`work_exit=1`，30 格中 15 格 `ok`、15 格 INVALID，分两类：

- **KV 预算不足，计划阶段即跳过（8 格）**：`32K×C32`、`128K×C8/C16/C32`、`256K×C4/C8/C16/C32`。
  记录在 `manifest.json` 的 `kv_budget_exceeded`（KV 预算 983,849 tokens，
  `8 × (131072 + 8192) = 1,112,576` 超限）。属容量受限，未降低并发或缩短输出。
- **服务侧过载导致客户端 ReadTimeout（7 格）**：`0/4K/32K` 的 C16 与 C32（32K 的 C32 已被上条跳过）。
  服务端日志显示 `Running: 8 reqs, Waiting: 24 reqs`、`GPU KV cache usage: 89.8%`，
  即 KV 容量把实际并发卡在 8，排队导致超时。`decode-4.json / ctx=0 / C32` 另有 `loop_detected=True`。
  按流程规则不降并发、不缩输出，如实记为 INVALID。

据此，本轮实测最高有效并发：0/4K/32K 为 **C8**，128K 为 **C4**，256K 为 **C2**。

## 口径与限制

- GB10 为统一内存，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A；
  四个时点的原始输出仍完整保存在 `gpu-memory.log`，并额外记录了 `free -g`。
- `gpu_memory_utilization=0.8` 时 vLLM 提示保留 16.5 GiB 设备内存不计入 KV cache，
  该余量供统一内存下的桌面与系统使用。
- 推测解码接受长度仅 2.00–2.18 tok/step（MTP-7），vLLM 启动时已警告
  `Enabling num_speculative_tokens > 1 will run multiple times of forward on same MTP layer,
  which may result in lower acceptance rate`；不能据此推断 MTP-7 的收益。
- 与 [`gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1`](../gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md)
  **不能直接同口径对比**：模型（Qwen4 vs Qwen3.6）、checkpoint 精度（FP8 vs NVFP4）、
  KV dtype（fp8 vs auto）、前缀缓存（开 vs 关）均不同。

## 未做的事

- 未跑峰值吞吐与承载并发阶梯（`peak` 套件）；本轮仅基础矩阵。
- 未更新站点与 `reports/` 跨记录汇总。
