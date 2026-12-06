# DeepSeek-V4.1-Flash / TP6 RTX PRO 6000：标准 benchmark（full 套件）

测试日期：2026-12-04 启动，2026-12-05 01:48 UTC 结束。主机 `aiserver03`
（`10.10.80.30`），6 × RTX PRO 6000 Blackwell Server Edition 96GB（SM120，
PCIe 无 NVLink），驱动 580.178.04。容器 `ds41-tp6-full-1204`，镜像
`sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522`，
端口 `127.0.0.1:48163`。

本轮目的：补齐本配置缺失的长上下文数据。`results-20261204` 与
`peak-20261204` 均只测 context=0，本轮按标准 full 套件跑 0 / 4K / 32K / 128K
四档上下文 × C1–C32。

## 配置

与 `peak-20261204` 完全一致（`MAX_NUM_SEQS=128`），便于两组数据互相参照：

| 项 | 值 |
|---|---|
| TP / PP / DCP | 6 / 1 / 1 |
| `MAX_MODEL_LEN` | 131072 |
| `MAX_NUM_SEQS` | 128 |
| `MAX_NUM_BATCHED_TOKENS` | 4096 |
| `GPU_MEMORY_UTILIZATION` | 0.95 |
| `B12X_AUTOTUNE` | 0 |
| oneshot 阈值 | `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0`、`..._FUSED_ADD_RMS_NORM_MAX_SIZE=0` |
| 推测解码 | dspark `--draft-tokens 7`、`--adaptive-verification=true`、`--adaptive-verification-cost-scale 0.5` |
| Engram | `--engram-table-memory ram` |
| KV cache | 13,713,898 logical tokens（与 `peak-20261204` 相同） |

启动日志确认 `tensor_parallel_size=6`、`pipeline_parallel_size=1`、`max_num_seqs=128`。

## 测试口径

镜像内 `llm_decode_bench.py` v0.7.9（SHA-256
`e8c75b34e5ecbf1f0aca99cb1dfe9660f3838bbc79b81369321db80dbb5e5faa`），
远端 loopback 客户端，15 秒预热、30 秒稳态窗口，respect EOS、max_tokens=8192、
temperature 1、exact `/tokenize` 校准，关闭硬件监控与 resume。

- decode：context = 0 / 4096 / 32768 / 121856，并发 1,2,4,8,16,32，**5 轮取中位数**
- 冷 prefill：8K、32K，5 轮
- `--suite full --rounds 5 --kv-budget 13713898 --model-context-limit 131072`
- 长上下文自动带 `--cell-warmup-timeout-seconds 600`

**120 行样本全部 `ok`**：24 个 decode 单元格与 10 个 prefill 单元格均无请求错误、
无容量限制、无排队、无预热超时、无 underfilled。25 个 job 退出码均为 0，
`planned_cells` 中 `kv_budget_exceeded` 为空（128K × C32 需 4,161,536 tokens，
占预算 30.3%）。

## 结果：合计 TPS（5 轮中位数）

| 输入 | 实际 tokens | C1 | C2 | C4 | C8 | C16 | C32 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 91 | 205.58 | 288.18 | 416.96 | 580.15 | 805.97 | 1285.60 |
| 4K | 4096 | 202.58 | 293.21 | 417.67 | 593.47 | 826.64 | 1299.00 |
| 32K | 32768 | 203.64 | 284.80 | 415.12 | 583.10 | 817.84 | 1279.61 |
| 128K | 121856 | 206.22 | 283.70 | 420.48 | 579.51 | 796.35 | 1260.94 |

相对同一并发下 ctx=0 的变化：

| 输入 | C1 | C2 | C4 | C8 | C16 | C32 |
|---|---:|---:|---:|---:|---:|---:|
| 4K | −1.46% | +1.74% | +0.17% | +2.30% | +2.56% | +1.04% |
| 32K | −0.94% | −1.17% | −0.44% | +0.51% | +1.47% | −0.47% |
| 128K | +0.31% | −1.55% | +0.84% | −0.11% | −1.19% | **−1.92%** |

**长上下文对稳态吞吐影响很小**：128K 输入在最高并发 C32 仅 −1.92%
（1260.94 vs 1285.60 tok/s），32K 与 4K 均在 ±3% 内波动，无单调趋势。

## 结果：TTFT p50（秒）

| 输入 | C1 | C2 | C4 | C8 | C16 | C32 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 0.339 | 0.431 | 0.578 | 0.655 | 0.650 | 0.671 |
| 4K | 0.325 | 0.491 | 0.649 | 0.668 | 0.735 | 0.772 |
| 32K | 0.429 | 0.588 | 0.769 | 0.882 | 1.800 | 2.033 |
| 128K | 0.690 | 0.882 | 1.413 | 1.991 | 2.950 | **5.181** |

代价主要落在首字延迟：128K @ C32 达 5.181 s，约为 ctx=0（0.671 s）的 7.7 倍。

## 冷 prefill（5 轮中位数）

| 输入 | 吞吐 | TTFT |
|---:|---:|---:|
| 8K | 12876 tok/s | 0.636 s |
| 32K | 13245 tok/s | 2.474 s |

## 与 Pro 5000 v6 的长上下文对比

Pro 5000 基线：`../pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/bench-oneshot-off-ctx-20261013`
（8 × RTX PRO 5000，5 轮中位数，`MAX_NUM_SEQS=32`，KV 5,244,362）。

128K 相对 ctx=0 的吞吐变化：

| 并发 | PRO 6000 TP6（6 卡） | PRO 5000 TP8（8 卡） |
|---:|---:|---:|
| C1 | +0.31% | +3.74% |
| C8 | −0.11% | −2.14% |
| C16 | −1.19% | −3.07% |
| C32 | **−1.92%** | **−5.53%** |

PRO 6000 的长上下文衰减幅度小于 PRO 5000，但两者卡数、显存、KV 预算、槽位、
驱动与日期均不同，**不能归因于单一硬件因素**。本轮最高并发为 C32，
更高并发下长上下文衰减可能更大，此处不作外推。

## 现场恢复

脚本 `ds41-tp6-full.sh` 临时停用 `cg-local` 的 4 个 singlenodedeployment 版本并把
`cg-tenant/d-20` 缩容，跑完自动恢复。收尾日志：
`Finished 2026-12-05T01:48:36+00:00 work_exit=0 restore_exit=0`。
三个 deployment 均 `1/1`，4 个 singlenodedeployment 均 `enabled=true`，
3 个 GPU 进程与显存总量（86790 + 24388 × 2 MiB）回到测试前水平，
仅调度到的卡号由 GPU4/5 变为 GPU3/4。

## 文件

| 文件 | 内容 |
|---|---|
| `ds41-tp6-full.sh` | 本轮部署 + 测试 + 恢复脚本 |
| `server.log` | 服务启动日志 |
| `models.json` / `smoke.json` | `/v1/models` 与冒烟生成 |
| `maintenance.log` | 脚本全流程输出（含恢复） |
| `results/manifest.json` | 计划、命令、退出码、客户端 SHA-256 |
| `results/samples.csv` | 120 行每轮每格原始指标 |
| `results/summary.md` | 按输入目标与并发汇总的中位数 |
| `results/decode-{1..5}.json/.log` | 5 轮 ctx=0 原始数据与日志 |
| `results/decode-4k-{1..5}.json/.log` | 5 轮 4K 原始数据与日志 |
| `results/decode-32k-{1..5}.json/.log` | 5 轮 32K 原始数据与日志 |
| `results/decode-128k-{1..5}.json/.log` | 5 轮 128K 原始数据与日志 |
| `results/prefill-{1..5}.json/.log` | 5 轮冷 prefill 原始数据与日志 |
