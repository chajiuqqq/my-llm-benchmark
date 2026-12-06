# DeepSeek-V4.1-Flash / TP4 RTX PRO 6000（GPU 2,3,4,5 同 NUMA）

测试日期：2026-12-05（UTC）。主机 `aiserver03`（`10.10.80.30`），4 × RTX PRO 6000
Blackwell Server Edition 96GB，驱动 580.178.04。容器 `ds41-tp4-bench-1205`，镜像
`sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522`，
端口 `127.0.0.1:48164`。

本轮目的：验证 TP6 记录能否降到 4 张卡运行，并实测显存占用、峰值吞吐与长上下文表现。

## GPU 选择与 NUMA

使用 **GPU 2,3,4,5**，全部位于 **NUMA node 1**（CPU 16-31,48-63）。
`nvidia-smi topo -m` 显示这 4 张卡彼此为 `NODE`（同 NUMA 内经 PCIe Host Bridge），
与 GPU 0,1（NUMA node 0）之间为 `SYS`（跨 UPI）。因此本轮不跨 NUMA。

测试期间临时停用 `cg-local/d-705400127` 与 `cg-local/d-769001443`
（HAMi 虚拟化各占 1 卡），`cg-tenant/d-20` 固定在 GPU0，全程未受影响。

## 配置

| 项 | 值 |
|---|---|
| TP / PP / DCP | 4 / 1 / 1 |
| GPU | `device=2,3,4,5` |
| `MAX_MODEL_LEN` | 131072 |
| `MAX_NUM_SEQS` | 128（与 TP6 记录一致） |
| `MAX_NUM_BATCHED_TOKENS` | 4096 |
| `GPU_MEMORY_UTILIZATION` | 0.95 |
| `B12X_AUTOTUNE` | 0 |
| oneshot 阈值 | `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0`、`..._FUSED_ADD_RMS_NORM_MAX_SIZE=0` |
| 推测解码 | dspark `--draft-tokens 7`、`--adaptive-verification=true`、`--adaptive-verification-cost-scale 0.5` |
| Engram | `--engram-table-memory ram` |

除 TP 与 GPU 编号外，其余参数与 `../pro6000-deepseek-v4.1-flash-vllm-tp6-pp1/full-20261204`
完全相同，便于对照。

## 显存占用（每卡，实测）

| 项 | TP4（4 卡） | TP6（6 卡）参照 |
|---|---:|---:|
| 权重（Model loading） | 74.29 GiB | 50.85 GiB |
| 权重 + non-torch | 77.92 GiB | 54.45 GiB |
| 峰值激活 | 0.81 GiB | 0.81 GiB |
| CUDA Graph | 1.70–1.72 GiB | 1.74–1.80 GiB |
| KV cache | 约 10.4 GiB | 33.37 GiB |
| 合计（0.95 util） | 约 90.2 GiB | 约 90.2 GiB |

- **KV cache = 4,097,591 tokens**，`Maximum concurrency for 131,072 tokens per request: 31.26x`
  （TP6 为 13,713,898 tokens / 104.63x），约为 TP6 的 29.9%。
- Engram 走主机内存不占显存：`Engram mapped-host RAM: 188.83 GiB packed tables across TP4`，
  每 rank 每层 23.60 GiB（TP6 为 15.74 GiB），总量与 TP6 相同。
- 磁盘权重 475.25 GiB（48 个 safetensors）；`quantization_config` 为
  `fp8` + `expert_dtype: fp4`，加载时量化落显存。

## 峰值吞吐测试（context=0，3 轮中位数）

`peak/`：`--suite legacy --rounds 3 --concurrency 1,2,4,8,16,32,48,64,96,128 --prefill-contexts 8k`

| 并发 | 合计 TPS | 单请求 TPS | 相对上一档 | 标记 |
|---:|---:|---:|---:|---|
| 1 | 210.04 | 206.13 | — | |
| 2 | 337.15 | 167.99 | +60.52% | |
| 4 | 443.82 | 109.31 | +31.64% | |
| 8 | 622.38 | 78.24 | +40.23% | |
| 16 | 922.61 | 59.00 | +48.24% | |
| 32 | 1306.80 | 41.83 | +41.64% | |
| 48 | 1636.14 | 34.57 | +25.20% | |
| 64 | 1842.87 | 29.45 | +12.64% | |
| **96** | **1977.31** | 21.06 | +7.30% | |
| 128 | 1947.21 | 15.61 | −1.52% | 停滞 + 单请求 < 20 |

30 行样本全部 `ok`，6 个 job 退出码均为 0。

**峰值判定**：

- **峰值档位 C96 = 1977.31 tok/s**，单请求 21.06 tok/s，仍高于 20 下限。
- **承载并发 = C96**：C96 满足增幅 +7.30% ≥ 5% 且单请求 21.06 ≥ 20。
- C128 同时触发两条（吞吐 −1.52% < 5%，单请求 15.61 < 20），确认已过拐点。

与 TP6 相比，峰值档位与承载并发都从 C64 推到 C96，峰值吞吐高 6.5%。

## 标准 benchmark（full 套件，5 轮中位数）

`full/`：`--suite full --rounds 5 --concurrency 1,2,4,8,16,32 --prefill-contexts 8k,32k`

合计 TPS：

| 输入 | 实际 tokens | C1 | C2 | C4 | C8 | C16 | C32 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 91 | 209.04 | **INVALID** | 445.38 | 620.54 | 929.16 | 1298.04 |
| 4K | 4096 | 214.62 | 348.62 | 445.56 | 631.22 | 953.23 | 1308.53 |
| 32K | 32768 | 202.63 | 342.12 | 443.45 | 620.56 | 936.52 | 1295.24 |
| 128K | 121856 | 211.81 | 329.96 | 439.65 | 613.48 | 913.07 | **INVALID** |

TTFT p50（秒）：

| 输入 | C1 | C2 | C4 | C8 | C16 | C32 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 0.323 | — | 0.654 | 0.678 | 0.652 | 0.738 |
| 4K | 0.305 | 0.438 | 0.785 | 0.864 | 0.905 | 0.794 |
| 32K | 0.519 | 0.699 | 1.013 | 1.109 | 1.778 | 2.365 |
| 128K | 0.778 | 0.891 | 1.375 | 2.015 | 3.287 | — |

冷 prefill：8K 9029 tok/s（TTFT 0.908 s），32K 9455 tok/s（TTFT 3.466 s）。

128K 相对 ctx=0 的吞吐变化：C1 +1.32%、C4 −1.29%、C8 −1.14%、C16 −1.73%。

### 两处 INVALID（`work_exit=1` 的原因）

1. **128K × C32 — KV 预算不足，全部 5 轮缺失**。
   32 × (121856 + 8192) = 4,161,536 tokens > KV 4,097,591，差 1.5%。
   manifest 中 `kv_budget_exceeded` 标记为 `[('128k', 32)]`，属预期行为，
   **不是测试失败**。128K 最高可测到 C16（需 2,080,768 tokens）。
2. **ctx=0 × C2 — 单轮请求错误 + 循环输出**。
   `decode-2.json / ctx=0 / C2: num_errors=2; loop_detected=True`，
   且有效并发 < 95%。按口径「任一轮无效则整格 INVALID」，
   该格不参与中位数，原始值保留在 `samples.csv`。
   这是单次运行异常，不是容量问题；峰值测试（3 轮）的 C2 为 337.15 tok/s 全部 ok。

## 与 TP6 对比

| 项 | TP4（GPU 2-5） | TP6（6 卡） |
|---|---:|---:|
| KV cache | 4,097,591 tokens | 13,713,898 tokens |
| 131072 上下文最大并发 | 31.26x | 104.63x |
| 系统峰值 | 1977.31 tok/s（C96） | 1857.03 tok/s（C96） |
| 承载并发 | C96 | C64 |
| C32 合计 TPS（ctx=0） | 1298.04 | 1285.60 |
| 128K @ C32 | 不可测（KV 超限） | 1260.94（−1.92%） |
| 冷 prefill 8K | 9029 tok/s | 12876 tok/s |

TP4 峰值略高于 TP6，但**冷 prefill 8K 低 29.9%**（9029 vs 12876 tok/s），
长上下文能力受 KV 限制明显：128K 只能到 C16，TP6 可到 C32。

## 现场恢复

收尾日志：`Finished 2026-12-05T04:58:23+00:00 work_exit=1 restore_exit=0`。
`work_exit=1` 来自上述 INVALID；**恢复本身成功**：两个 cg-local deployment 均
`1/1`，4 个 singlenodedeployment 均 `enabled=true`，GPU 占用回到
86799 / 0 / 0 / 0 / 24397 / 24397 MiB。

## 文件

| 文件 | 内容 |
|---|---|
| `ds41-tp4-bench.sh` | 部署 + 峰值测试 + full 套件 + 恢复脚本 |
| `server.log` | 服务启动日志（含显存分解） |
| `models.json` / `smoke.json` | `/v1/models` 与冒烟生成 |
| `maintenance.log` | 脚本全流程输出（含 INVALID 明细与恢复） |
| `peak/` | 峰值测试：manifest、samples.csv、summary.md、3 轮 decode/prefill |
| `full/` | 标准套件：manifest、samples.csv、summary.md、5 轮各上下文数据 |
