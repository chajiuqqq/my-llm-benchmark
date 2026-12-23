# 10.10.80.30:48000 DeepSeek-V4-Flash-0731 文档配置 TP2 复测

日期：2026-10-11。目的：停掉原 TP3 部署（保留容器），按 `models/deepseek-v4-flash.md`
重新以 TP2/DCP1 部署 0731，实测是否达到文档性能。

## 结论

按文档配置的 TP2 部署健康、五轮采样无错误。**C1 中位数 182.3 tok/s（文档 212.5，−14.2%）、
C8 中位数 600.1 tok/s（文档 667.5，−10.1%）、32K 冷预填 11,131 tok/s（文档 11,392，−2.3%）**。
没有达到文档数值，但差距与“主机/GPU SKU 差异”高度一致，而**不是**本次配置错误。

- 文档测表用的是 **RTX PRO 6000 Blackwell Max-Q Workstation Edition + PCIe switch**；
  本机是 **RTX PRO 6000 Blackwell Server Edition，GPU0/1 直连 root port（拓扑 NODE）**。
- 同仓库 `models/ds4f-b12x-pcie-autotune.md` 在**同一实验内**做过这两种主机的 TP2 对照：
  Server Edition 直连机相对 Workstation+switch 机为 **C1 −13.3%、C8 −11.7%**。
  这与本轮观测到的 −14.2% / −10.1% 基本吻合，可解释绝大部分差距。
- 本机 GPU 满频运行，无降频、无功耗/温度受限，也基本没有同卡干扰。

## 环境与口径

- 目标：`pindev@10.10.80.30`（aiserver03），API `http://10.10.80.30:48000`。
- 新容器 `ds4-0731-kk-tp2-20261010`；原容器 `ds4-0731-r27` 已 `docker stop`（保留，未删除）。
- 镜像：`ghcr.io/local-inference-lab/vllm:karmic-kraken-beta-20260922-3221ccacf71002ea`
  （实际 digest `sha256:bf2c8f5d…c397c77522`）。实际 vLLM `0.1.dev21691+g622912b9b`，NCCL 2.31.2。
- 权重：`/data2/DeepSeek-V4-Flash-0731` 只读挂载为 `/model`；config / generation_config /
  safetensors index 的 SHA256 与文档样本一致，但下载记录 repo SHA `7872f01b…` 与文档
  profile revision `9e165c30…` 不同，未逐字节比对全部权重。
- 参数与文档 profile 一致：TP2/DCP1、DSpark K5、B12X attention+MoE、FP8 KV、prefix cache、
  async scheduling、`max_num_seqs=8`、`max_num_batched_tokens=4096`、`max_model_len=1048576`、
  `gpu_memory_utilization=0.975`、block-size 256、graph cap 48；服务端 `top_p=1.0`。
- 实测报告上下文长度 1,048,576；**上报 KV cache 1,288,411 tokens**（文档 KK 1,301,500，−1.0%）。
- 采样：benchmark v0.7.9，temperature=1、top_p=1、respect EOS、max_tokens 8192；
  每轮 C1/C8 各自预热后测 30 秒，冷 32K prefill 约 30 秒；共 5 轮，取中位数。
- 客户端为当前工作机到 `10.10.80.30` 的网络路径，与文档同版本脚本（客户端 SHA 与文档记录略有差异）。

关键运行时确认：TP all-reduce 后端 `['B12X_PCIE','PYNCCL']`（B12X 生效），EP 组仅 `PYNCCL`；
GPU KV cache 1,288,411 tokens，1M 请求最大并发 1.23x；`/health` 200，测试后 0 running / 0 waiting。

## 稳态输出（五轮样本 → 中位数）

| 指标 | 五轮样本 | 中位数 | 文档 KK | 差异 |
|---|---|---:|---:|---:|
| C1 输出 TPS | 192.8, 171.3, 182.3, 172.8, 201.9 | **182.3** | 212.5 | −14.2% |
| C8 合计 TPS | 602.6, 593.9, 603.4, 597.7, 600.1 | **600.1** | 667.5 | −10.1% |
| C1 verifier steps/s | 67.08, 67.77, 67.46, 67.75, 67.70 | **67.70** | 75.45 | −10.3% |
| C8 verifier steps/s | 223.45, 224.81, 223.97, 225.57, 222.82 | **223.97** | 249.68 | −10.3% |
| C1 有效接受长度 | 2.874, 2.528, 2.702, 2.551, 2.983 | 2.702 | ~2.94 | 略低 |

- C1 窗口输出 5,139–6,056 tokens，C8 窗口 17,814–18,095 tokens，均来自 OpenAI continuous usage。
- 每轮 C1/C8 均 `num_errors=0`、无 loop、无 capacity_limited / underfilled / warmup_timed_out；
  C8 平均等待队列 0，`max_running=8`、`effective_concurrency=8`，窗口干净。
- 输出速度 ≈ verifier steps/s × 有效接受长度。**C1/C8 的 step 速率都比文档低约 10%**，
  即单步执行成本更高，而接受长度只有小幅差异 —— 差距来自执行侧而非调度或接受率。
- C1 样本波动较大（171–202 tok/s），说明存在明显的运行间抖动；最好一轮 201.9 已接近文档区间。

## 冷预填充

| 名义长度 | 实际 tokens | TTFT (s) | 输入 tok/s | 样本 | 文档 | 差异 |
|---:|---:|---:|---:|---:|---:|---:|
| 32K | 32,770 | ≈2.95 | 11,131 | 10/10/10/10/9 | 11,392 | −2.3% |

预填包含网络与首 token 前处理，是 client 指标；预填接近文档，与“预填更偏计算、解码更偏
每步通信/发射”的差距分布一致。

## 为什么没有达到文档数值

1. **主机/卡型不同（主因）**。文档 `models/ds4-flash.md` 的测表是 Max-Q Workstation Edition
   + PCIe switch；本机是 7× Server Edition，GPU0/1 在 NUMA0、拓扑 `NODE`（经 PCIe Host Bridge，
   非 NVLink、非 PCIe switch）。`models/ds4f-b12x-pcie-autotune.md` 的同实验 TP2 对照给出
   Server Edition 直连机 **C1 130.4 vs 150.4、C8 515.3 vs 583.7**，即 −13.3% / −11.7%，
   与本轮 −14.2% / −10.1% 吻合。
2. **不是降频/功耗**。5 轮期间 GPU 峰值约 2422 MHz（上限 2430 MHz），峰值功耗约 473 W
   （上限 600 W），温度 ≤64 °C，无 throttle 原因位。
3. **不是同卡争用**。测试窗口内 GPU2/3 空闲，GPU4/5 仅有残留显存分配、利用率为 0；
   GPU0/1 仅本服务在跑。
4. **cudagraph 降级不是本次特有偏差**。运行时把请求的 `FULL_AND_PIECEWISE` 覆盖为
   `FULL_DECODE_ONLY`（“模型不提供 compiled submodule / breakable graphs”）。本容器环境与
   文档 frozen compose 完全相同（`VLLM_USE_BREAKABLE_CUDAGRAPH=0`、`VLLM_USE_AOT_COMPILE=1`、
   `VLLM_USE_MEGA_AOT_ARTIFACT=1`），因此同一镜像下文档配置也会走同样的降级；不能据此归因差距。
5. 对照：文档另有 “Saved JJ R9” 列（C1 214.9 / C8 611.9 / 32K 11,167）。本轮 C8 600.1 略低于
   JJ R9，C1 182.3 低于 JJ R9，同样落在上述主机差距量级内。

## 与旧 TP3 部署对比

| 指标 | 旧 TP3 (r27 镜像, NUM_SEQS=16) | 新 TP2 (文档 profile) | 文档 TP2 |
|---|---:|---:|---:|
| C1 TPS | 172.1 | **182.3** (+5.9%) | 212.5 |
| C8 合计 TPS | 619.4 | 600.1 (−3.1%) | 667.5 |
| C1 steps/s | 64.15 | **67.70** (+5.5%) | 75.45 |
| C8 steps/s | 231.42 | 223.97 (−3.2%) | 249.68 |
| 32K 冷预填 | 10,218 | **11,131** (+8.9%) | 11,392 |

- TP2 在 C1 与冷预填上明确优于旧 TP3；C8 基本持平（略低 3%），差异主要来自镜像/TP 尺寸不同
  （旧机为 gilded-gnosis r27 镜像、TP3 且 `NUM_SEQS=16`）。
- 旧 TP3 的已知问题（`unsupported world size 3`，回退 PyNCCL）在 TP2 上消除：B12X PCIe
  all-reduce 已生效。
- 旧 TP3 在 C16/C32 上靠 `NUM_SEQS=16` 把并发堆到约 890/940 TPS（C32 容量受限）；本 TP2
  使用文档默认 8 槽，高并发吞吐需另测。

## 可选优化方向（未执行，需确认后重启服务）

按证据强弱排序，均需重启（缓存卷保留，重新捕获 cudagraph 约 15 s，必要时再编译）：

1. **接受主机上限**：文档数属另一种主机；本机在受控对照中本就低约 12%。若目标是“超过文档”
   而非“对齐文档”，应换用 Workstation+switch 主机，而不是调参。
2. **提高并发槽**：`MAX_NUM_SEQS` 8 → 16（或 32），可显著抬高 C16/C32 合计吞吐，对 C8 无益；
   代价是显存与延迟。旧 TP3 用 16 槽在 C16 已达 890 TPS，值得在 TP2 复测。
3. **预填预算**：`MAX_NUM_BATCHED_TOKENS` 4096 → 8192 提升长上下文预填吞吐（文档
   autotune 记录中 8K→64K 预填更高），但会把瞬时 token 预留从 8,192 翻到 16,384，降低 KV 容量。
4. **all-reduce 粒度**：`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=64KB` 等参数可做小范围扫描；
   文档显示“按行数校准 B12X/NCCL”比静态选择略好，但那是研究镜像，不建议直接上生产。
5. **MoE/编译缓存**：首次启动做了约 32 分钟 B12X 编译/自动调优；若换缓存目录或换卡，需重跑，
   自动调优结果可能不同，建议固定缓存以保证可比性。

## 原始数据

目录 `../experiments/document-five-rounds/`：
`bench.sh`（复现，参数 1=bench 脚本、2=结果目录，需 `KV_BUDGET`）、`summarize.py`（汇总+有效性校验）、
`decode-1..5.json`、`prefill-1..5.json`、`bench.log`、`gpu-telemetry.csv`、`deploy.sh`、
`resolved-profile.json`、`deployment-state.json`、`README.md`。
旧部署报告已归入 [v1](../../v1/README.md)，原始 `decode.json`、
`prefill.json` 在 [../../v1/experiments/baseline/](../../v1/experiments/baseline/)。

回滚（目标机执行，保留容器与卷）：

```bash
docker stop ds4-0731-kk-tp2-20261010
docker start ds4-0731-r27
```
