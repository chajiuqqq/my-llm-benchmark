# DeepSeek-V4.1-Flash：8 × RTX PRO 5000 72GB 部署与优化记录

2026-10-10 在 `devv@100.91.163.25` 部署原始 checkpoint，2026-10-13 完成 B12X PCIe oneshot 对照与完整验证，当前运行 **v6：autotune + 自适应 K7 + cost-scale 0.5 + oneshot off**。[NVFP4 部署](../pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1/README.md) 与本部署共用这 8 张 GPU，处于停止状态；本文数据均来自原始 checkpoint。

版本号按**服务配置**分配：不同配置各占一个版本，同配置的首测、复测、上下文扫描和 A/B 测试归入同一版本。未采用的实验配置也保留版本号；测试轮数、上下文和启动时测得的 KV 预算不同，不单独增加版本。早期报告中的“当前”“最优”指当时的状态，以本文的 v6 为当前设置。

## 版本与配置总览

各版本共同使用 TP8 / DCP1、DSpark `--draft-tokens 7`、probabilistic 草稿采样、RAM Engram、131072 总上下文、32 请求槽位、4096 prefill budget、GPU-only prefix cache、B12X attention/linear/MoE 内核及完整 decode CUDA graphs。测试期间每卡功率上限为 300 W，未修改 GPU 时钟、驱动或 NUMA 绑定。

下表的 oneshot 阈值同时指 `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` 与 `VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE`。v1–v5 使用原默认值 98304（96 KiB），v6 将二者显式置 0；`VLLM_PCIE_TWOSHOT_ALLREDUCE_MAX_SIZE=off`、`VLLM_PCIE_DMA_MIN_BYTES=6291456` 保持不变。

| 版本 | 测试日期 | `B12X_AUTOTUNE` | `--adaptive-verification` | `--adaptive-verification-cost-scale` | oneshot 阈值 | 相对前序配置的调整与结论 |
|---|---|---:|---|---:|---:|---|
| [v1](performance-20261010.md) | 2026-10-10 | 0 | true | 1.0（默认） | 98304 | 原始基线，自适应 K7 上限 |
| [v2](performance-tuned-k7-20261010.md) | 2026-10-10 | 1 | false | 不生效 | 98304 | 相对 v1 开启调优并固定 K7；C1/C32 严重退化，未采用 |
| [v3](performance-adaptive-tuned-20261010.md) | 2026-10-10 | 1 | true | 1.0 | 98304 | 相对 v2 恢复自适应验证；保留调优，消除固定 K7 的主要退化 |
| [v4](performance-adaptive-cost-scale-20261010.md) | 2026-10-10、2026-10-13 | 1 | true | 0.5 | 98304 | 相对 v3 降低验证成本系数；C4 大幅提升，曾作为默认配置；另见[上下文测试](performance-context-cs05-20261010.md)、[A/B on 组](performance-oneshot-ab-20261013.md) |
| [v5](performance-adaptive-cost-scale-20261010.md) | 2026-10-10 | 1 | true | 0.25 | 98304 | 相对 v4 继续降低成本系数；低并发退化，测试后回到 v4 |
| **[v6](performance-oneshot-off-tp8-20261013.md)** | **2026-10-13** | **1** | **true** | **0.5** | **0** | **在 v4 上关闭 oneshot；小并发大幅提升，完整验证后采用**；另见[A/B off 组](performance-oneshot-ab-20261013.md) |

2026-10-10 的调优测试日期采用 America/New_York，服务器日志与原始数据目录为 2026-10-11 UTC；2026-10-13 的 oneshot 报告按 UTC 记日。

## 短提示 decode 实测总览

C1/C2/C4/C8/C16/C32 表示并发请求数，单位均为**合计输出 tok/s**。context=0 表示不添加额外填充，实际请求约含 91 tokens 提示词。

v1–v5 保留报告中的首轮 / 复测原始值；v1 的 C2/C16/C32 只有一轮。v6 为完整上下文验证的**五轮中位数**，不是择优值。各列轮数及启动状态不同，跨版本的小幅差异只作参考；oneshot 的受控 A/B 单列在 v6 小节。

| 并发 | [v1：原始基线](performance-20261010.md) | [v2：固定 K7](performance-tuned-k7-20261010.md) | [v3：adaptive 1.0](performance-adaptive-tuned-20261010.md) | [v4：adaptive 0.5](performance-adaptive-cost-scale-20261010.md) | [v5：adaptive 0.25](performance-adaptive-cost-scale-20261010.md) | [v6：oneshot off](performance-oneshot-off-tp8-20261013.md) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 45.1 / 46.6 | 9.6 / 9.8 | 48.3 / 48.3 | 47.5 / 48.3 | 37.1 / 36.8 | **185.36** |
| 2 | 77.6 | 256.2 / 262.1 | 79.1 / 79.2 | 61.8 / 60.8 | 37.7 / 54.1 | **330.68** |
| 4 | 100.2 / 94.1 | 319.9 / 312.4 | 111.7 / 121.8 | 334.6 / 287.8 | 320.4 / 324.7 | **464.36** |
| 8 | 403.7 / 385.7 | 427.1 / 421.4 | 416.0 / 425.9 | 418.7 / 409.6 | 411.3 / 422.6 | **631.67** |
| 16 | 779.8 | 670.7 / 673.0 | 780.3 / 785.1 | 771.9 / 759.3 | 754.4 / 744.4 | **784.49** |
| 32 | 1149.1 | 293.8 / 285.4 | 1277.9 / 1290.5 | 1243.9 / 1262.8 | 1215.1 / 1204.5 | **1252.36** |

## 各版本优化过程

### [v1：原始部署基线](performance-20261010.md)

配置：`B12X_AUTOTUNE=0`，自适应验证开启，K7 为草稿上限，cost-scale 默认 1.0，oneshot 使用默认 96 KiB 阈值。

实测 C1 为 45.1 / 46.6 tok/s，C8 为 403.7 / 385.7，C32 为 1149.1。短提示 C1 TTFT 为 0.315 / 0.302 秒；冷 prefill 8K/32K 为 10221 / 10812 tok/s，TTFT 为 0.802 / 3.031 秒。首轮全梯度加 C1/C4/C8 复测共 9 个 decode 窗口均无请求错误。

这是后续优化的比较起点。初始启动约 11 分钟，其中引擎 profiling/cache/warmup 为 425 秒。报告：[原始基线](performance-20261010.md)。

### [v2：开启 B12X autotune，同时固定 K7（未采用）](performance-tuned-k7-20261010.md)

相对 v1 修改两项：`B12X_AUTOTUNE=1`，并通过 `--adaptive-verification=false` 固定完整 K7；其余服务参数保持不变。

实测 C2 从 77.6 升到 256.2 / 262.1，C4 从 100.2 / 94.1 升到 319.9 / 312.4；但 C1 掉到 9.6 / 9.8，C32 掉到 293.8 / 285.4。首轮相对 v1，C1 下降 78.7%、C32 下降 74.4%，均已复测确认。冷 prefill 8K/32K 也降到 7507 / 9603 tok/s，分别下降 26.6% / 11.2%。

固定 K7 增加的每步接受 token 数不足以补偿执行步速下降，因此未作为通用配置采用。本次同时修改了调优与验证策略，不能仅凭 v1/v2 对比拆分两项变化的贡献。首次调优到 API 就绪约 29 分钟，引擎初始化 1537 秒；选中的计划与编译产物保存在 runtime 卷。报告：[autotune + 固定 K7](performance-tuned-k7-20261010.md)。

### [v3：保留 autotune，恢复自适应 K7](performance-adaptive-tuned-20261010.md)

相对 v2 只恢复 `--adaptive-verification=true`，草稿上限仍为 7，cost-scale 保持默认 1.0；复用已缓存的调优结果。

实测 C1 恢复到 48.3 / 48.3，C32 恢复到 1277.9 / 1290.5，分别约为 v2 的 5.0 倍和 4.4 倍。相对 v1，C4 两轮均值提升约 20%、C32 约 12%，C1/C2/C16 接近基线。冷 prefill 8K/32K 为 9929 / 10480 tok/s，恢复至基线附近。

这是第一组消除固定 K7 主要退化、同时保留调优收益的配置。但 C2 为 79.1 / 79.2、C4 为 111.7 / 121.8，仍明显低于固定 K7 在这两个并发点的结果，因此继续扫描验证成本系数。缓存启动约 8 分钟，引擎初始化降至 235.95 秒。报告：[autotune + 自适应 K7](performance-adaptive-tuned-20261010.md)，也作为 [cost-scale 扫描](performance-adaptive-cost-scale-20261010.md) 的 1.0 对照组。

### [v4：cost-scale 降为 0.5，合并参数扫描、上下文测试与 A/B on 组](performance-adaptive-cost-scale-20261010.md)

相对 v3 只设置 `--adaptive-verification-cost-scale 0.5`。该参数缩放自适应验证估计的增量目标验证成本，小于 1 倾向保留更多草稿。

同配置的三批实验归入本版本：

| 实验 | 轮数与范围 | 实测结果 |
|---|---|---|
| [cost-scale 扫描的 0.5 组](performance-adaptive-cost-scale-20261010.md) | 短提示 C1–C32，每并发两轮；冷 prefill 单轮 | C4 两轮均值 311.2，对 v3 的 116.8 提升约 166%；C2 从 79.2 降到 61.3，约 -23%；C32 均值 1253.4 |
| [上下文扫描](performance-context-cs05-20261010.md) | 0 / 4K / 32K / 121856 输入，C1–C32，每格单轮 | C32 从短提示 1240.03 降到 121856 输入的 1184.04（-4.5%）；TTFT p50 从 0.753 升到 3.002 秒 |
| [oneshot A/B 的 on 组](performance-oneshot-ab-20261013.md) | 短提示 C1/C2/C8，每并发五轮 | 中位数为 47.70 / 72.36 / 422.78；复现关闭 oneshot 前的小并发瓶颈 |

v4 相对 v3 的主要收益是 C4，代价是扫描中的 C2 下降；C1/C8/C16/C32 的两轮均值差异约在 2% 内。上下文扫描的 C2 为 82.71–83.56，A/B on 组为 72.36，说明同配置不同批次也有波动，应分别保留，不能当作新版本或挑选最好值替代。

上下文扫描的短提示 C4 被 runner 标为 `capacity_limited=True`、INVALID，该格不作为有效基准；4K/32K/121856 的 C4 分别为 311.68 / 306.17 / 323.59。冷 prefill 在参数扫描中为 9719 / 9992 tok/s，在上下文测试中为 9547 / 10151。长上下文主要增加 TTFT，高并发稳态 decode 衰减较小。

v4 是成本系数扫描后采用的配置；v5 测试结束后回到 v4，直至 2026-10-13 的 oneshot 优化。

### [v5：cost-scale 继续降为 0.25（未采用）](performance-adaptive-cost-scale-20261010.md)

相对 v4 只设置 `--adaptive-verification-cost-scale 0.25`，其余保持不变。

实测 C1 为 37.1 / 36.8、C2 为 37.7 / 54.1，两轮均值相对 v4 分别下降约 23% / 25%；C16/C32 均值也下降约 2% / 3%。C4 为 320.4 / 324.7，均值较 v4 略高约 4%，但处于 v4 的跨轮波动范围内，不能说明继续降低系数有稳定收益。冷 prefill 8K/32K 为 9812 / 10330 tok/s。

该设置没有显示足以抵消低并发退化的收益，未采用，测试后恢复 v4。报告：[cost-scale 扫描的 0.25 组](performance-adaptive-cost-scale-20261010.md)。

### [v6：关闭 B12X PCIe oneshot（当前采用）](performance-oneshot-off-tp8-20261013.md)

以 v4 为基础，保留 cost-scale 0.5，只把以下两个阈值由 98304 同时置 0：

```yaml
B12X_AUTOTUNE: "1"
VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE: "0"
VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE: "0"
```

在这台双路 Xeon 6515P、TP8 跨 UPI 的主机上，小消息因此改走 PYNCCL。受控 A/B 每并发五轮，直接比较相同成本系数下的 v4（on）与 v6（off）：

| 并发 | [v4：oneshot on](performance-oneshot-ab-20261013.md) | [v6：oneshot off](performance-oneshot-ab-20261013.md) | 提升倍数 |
|---:|---:|---:|---:|
| 1 | 47.70 | 186.08 | ×3.90 |
| 2 | 72.36 | 331.75 | ×4.58 |
| 8 | 422.78 | 634.63 | ×1.50 |

单位 tok/s，均为五轮中位数。TTFT p50 基本不变：C1 约 0.31 → 0.29 秒，C2 0.46 → 0.43 秒，C8 0.63 → 0.58 秒。由服务端计数推导，C1 估算步速提高约 2.5 倍、有效接受长度提高约 1.57 倍；C8 的收益主要来自步速提高。数据支持通信执行路径是小并发瓶颈，但没有做 GPU profiler 或控制器内部定位。

随后保持同一配置，完成 C1–C32 × 四档上下文及 8K/32K 冷 prefill 的五轮验证。24 个 decode 单元格与 2 个 prefill 单元格的每轮均有效。短提示 C1/C2/C8 为 185.36 / 330.68 / 631.67，与 A/B off 组差异小于 1%；C16/C32 为 784.49 / 1252.36，未发现高并发退化。配置已写入 [compose.yaml](compose.yaml) 并重启生效，缓存启动到就绪为 419 秒，约 7 分钟。

报告：[oneshot 阈值 A/B 的 off 组](performance-oneshot-ab-20261013.md)、[oneshot-off 完整验证](performance-oneshot-off-tp8-20261013.md)。这两批实验属于同一 v6。

## [v6：当前配置的上下文与延迟表现](performance-oneshot-off-tp8-20261013.md)

合计 TPS，单位 tok/s，每格为五轮中位数。4K/32K 分别为 4096/32768 输入 tokens；“128K 场景”的实际输入为 **121856 tokens**，为输出与校准预留空间，不能表述为完整 131072-token 输入。

| 并发 | 短提示（约 91 tokens） | 4K | 32K | 121856 | 121856 相对短提示 |
|---:|---:|---:|---:|---:|---:|
| 1 | 185.36 | 199.95 | 185.82 | 192.30 | +3.7% |
| 2 | 330.68 | 340.22 | 331.91 | 335.63 | +1.5% |
| 4 | 464.36 | 457.10 | 457.74 | 449.25 | -3.3% |
| 8 | 631.67 | 636.26 | 626.57 | 618.14 | -2.1% |
| 16 | 784.49 | 805.08 | 792.11 | 760.41 | -3.1% |
| 32 | 1252.36 | 1255.66 | 1242.47 | 1183.06 | -5.5% |

关键延迟同样取各轮统计值的中位数。TPOT 不含 TTFT，来自每请求平均 token 间隔；合计 TPS / 并发只是平均分摊吞吐，不等同于单请求 TPS 或 TPOT 的倒数。

| 输入 | 并发 | TTFT p50（秒） | TPOT p50（毫秒） |
|---|---:|---:|---:|
| 短提示 | 1 | 0.292 | 5.46 |
| 短提示 | 2 | 0.432 | 6.19 |
| 短提示 | 8 | 0.579 | 12.55 |
| 短提示 | 32 | 0.694 | 24.69 |
| 32K | 1 | 0.335 | 5.37 |
| 32K | 32 | 1.192 | 25.05 |
| 121856 | 1 | 0.435 | 5.16 |
| 121856 | 32 | 3.082 | 26.13 |

长上下文的主要代价仍是 TTFT：C32 从 0.694 升到 3.082 秒，稳态吞吐只下降 5.5%。v4 单轮记录的 C32 衰减为 4.5%，与 v6 同量级；该比较不是完整矩阵的受控 A/B。每窗口初始请求约 C 个，尤其 C1/C2 的延迟样本很少，不能外推为稳定的线上分位数。

## 各版本冷 prefill 对比

单并发、唯一前缀避免 prefix-cache 命中，8K/32K 实际输入为 8194/32770 tokens。吞吐按 client 输入 tokens / TTFT 统计，包含首 token 前的服务开销及推测解码收尾，不是纯 GPU prefill 内核速度。

| 版本 / 实验 | 8K（tok/s） | 32K（tok/s） | 统计口径 |
|---|---:|---:|---|
| [v1](performance-20261010.md) | 10221 | 10812 | 单轮 |
| [v2](performance-tuned-k7-20261010.md) | 7507 | 9603 | 单轮 |
| [v3](performance-adaptive-tuned-20261010.md) | 9929 | 10480 | 单轮 |
| [v4：cost-scale 扫描](performance-adaptive-cost-scale-20261010.md) | 9719 | 9992 | 单轮 |
| [v4：上下文扫描](performance-context-cs05-20261010.md) | 9547 | 10151 | 单轮 |
| [v5](performance-adaptive-cost-scale-20261010.md) | 9812 | 10330 | 单轮 |
| **[v6：完整验证](performance-oneshot-off-tp8-20261013.md)** | **10292** | **10574** | **五轮中位数** |

v6 冷 prefill 的 TTFT 为 0.796 / 3.099 秒。固定 K7 的明显退化在恢复自适应后消失；关闭 oneshot 后没有发现冷 prefill 退化。

## 报告与原始数据索引

一份报告可能包含多个版本的对照，同一版本也可能包含多份报告；按下表定位各实验。所有测试服务地址均为 `100.91.163.25:8000`。

| 版本 | 报告 | 本地原始数据 |
|---|---|---|
| v1 | [原始基线](performance-20261010.md) | 本目录 `decode.json`、`decode-repeat.json`、`prefill.json` |
| v2 | [固定 K7 + autotune](performance-tuned-k7-20261010.md) | [bench-tuned-k7-20261011/](bench-tuned-k7-20261011/) |
| v3 | [自适应 K7 + autotune](performance-adaptive-tuned-20261010.md)、[cost-scale 扫描的 1.0 组](performance-adaptive-cost-scale-20261010.md) | [bench-adaptive-tuned-20261011/](bench-adaptive-tuned-20261011/) |
| v4 | [cost-scale 扫描的 0.5 组](performance-adaptive-cost-scale-20261010.md)、[上下文扫描](performance-context-cs05-20261010.md)、[oneshot A/B 的 on 组](performance-oneshot-ab-20261013.md) | [bench-adaptive-cs05-20261011/](bench-adaptive-cs05-20261011/)、[bench-context-cs05-20261011/](bench-context-cs05-20261011/)、[bench-oneshot-ab-20261013/on/](bench-oneshot-ab-20261013/on/) |
| v5 | [cost-scale 扫描的 0.25 组](performance-adaptive-cost-scale-20261010.md) | [bench-adaptive-cs025-20261011/](bench-adaptive-cs025-20261011/) |
| v6 | [oneshot A/B 的 off 组](performance-oneshot-ab-20261013.md)、[oneshot-off 完整验证](performance-oneshot-off-tp8-20261013.md) | [bench-oneshot-ab-20261013/off/](bench-oneshot-ab-20261013/off/)、[bench-oneshot-off-ctx-20261013/](bench-oneshot-off-ctx-20261013/) |

各报告保留方法、启动日志、异常与远端归档路径。性能宣传卡见 [cards/](cards/)。
「优化前满血版 / 优化后满血版 / 优化后 NVFP4」三方对比图见
[cards/oneshot-three-way/three-way-comparison.png](cards/oneshot-three-way/three-way-comparison.png)，
数值来自本目录 v6 报告与 [NVFP4 oneshot-off 报告](../pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1/reports/performance-oneshot-off-20261013.md)。

## 当前部署信息与运维

| 项目 | 值 |
|---|---|
| 当前配置版本 | v6 |
| 服务器 | `devv@100.91.163.25` |
| 远端 Compose | `/home/devv/ds41-flash-tp8/compose.yaml` |
| 容器 | `ds41-flash-tp8` |
| API base | `http://100.91.163.25:8000/v1` |
| API model | `DeepSeek-V4.1-Flash` |
| 模型只读挂载 | `/data/DeepSeek-V4.1-Flash` → `/models/DeepSeek-V4.1-Flash` |
| runtime 缓存卷 | `ds41-flash-tp8-runtime` |
| 镜像 | `ghcr.io/local-inference-lab/vllm:karmic-kraken-beta` |
| 已安装镜像 ID | `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e` |
| vLLM / PyTorch | `0.1.dev21823+g19f2c20ed` / `2.14.0a0+4fdf77b940.nv26.08` |
| 镜像 CUDA / 主机驱动 | CUDA 13.4 / 595.99.02（nvidia-smi 显示 CUDA 13.2） |

当前启动参数：

```text
--checkpoint original
--engram-table-memory ram
--mode dspark
--draft-tokens 7
--adaptive-verification=true
--adaptive-verification-cost-scale 0.5
```

必须保留 `--checkpoint original`：已安装 beta 镜像的默认 checkpoint 已改为另一种 CSF checkpoint。`HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` 防止下载替代模型；`pull_policy: never` 复用本机镜像。

在服务器上运行：

```bash
cd /home/devv/ds41-flash-tp8
docker compose up -d
docker compose logs -f --tail 100 model
curl -fsS http://127.0.0.1:8000/health
python3 smoke.py
# 需要停止服务时执行
docker compose stop
```

`restart: unless-stopped` 支持主机/Docker 重启后恢复。服务监听 `0.0.0.0:8000`，未设置 API key。镜像内兼容库已通过实际 CUDA 执行、内核准备、图捕获与聊天生成；更换镜像或驱动后需重新验证。

## 测试流程与验证边界

共享执行器和完整指标定义见 [部署基准测试流程](../../benchmark/README.md)。所有版本使用镜像内 `llm_decode_bench.py` v0.7.9、服务器 loopback 客户端、15 秒预热和 30 秒稳态计量窗口；temperature=1、top_p=0.95、respect EOS、max_tokens=8192，以 OpenAI stream continuous usage 计数，Prometheus 交叉验证。上下文 decode 测试可能共享前缀，不能据此推断无共享前缀时的冷 prefill 或 KV 容量。

在服务器部署目录、共享 `../benchmark/` 可用时执行。当前 runner 用本机 Python 运行随附的客户端，直接写入新的本地结果目录。以下 KV 预算 5244362 来自 v6 验证时的启动日志，每次启动后应换成该次日志的实际值。

```bash
cd /home/devv/ds41-flash-tp8
python3 ../benchmark/run.py context-new-run \
  --suite full --rounds 5 --kv-budget 5244362 --dry-run
python3 ../benchmark/run.py context-new-run \
  --suite full --rounds 5 --kv-budget 5244362
```

`bench.sh` 和 `bench-tuned-k7.sh` 也委托给共享执行器，分别保留原始梯度与复测流程。完整矩阵包括 C1–C32、0/4K/32K/121856 上下文及 8K/32K 冷 prefill；默认五轮取中位数，任一轮无效则整格 INVALID，不覆盖历史数据。

模型索引中的 48 个 checkpoint shards 均已确认存在。健康检查与模型列表返回 HTTP 200，包含经 Tailscale 从部署客户端访问的模型列表。`thinking=false` 与 `thinking=true` 的流式 smoke 均正常，算术请求返回 391。

v1 模型加载为每卡 50.14 GiB，KV 可用显存为每卡 12.75 GiB，逻辑共享 KV 预算为 5,232,502 tokens；v3–v5 的自适应测试约为 5,263,024–5,271,047，v6 完整验证为 5,244,362。KV tokens 由请求共享，不是单请求上下文上限，启动间变化不单独构成配置版本。早期调优测试后显存占用约 71,117–71,145 MiB/卡，已验证运行未发生 OOM 或自动重启。

启动时出现过可选 Triton/DeepSelect 导入警告，但选用的 B12X 路径完成了初始化与生成。v6 已验证最长 121856 输入、最多 32 并发的稳态性能；视觉路径、长链路思考质量、超过 32 并发的排队行为及更长输入未验证。oneshot A/B 每组一次启动，完整验证也为单次启动内五轮，尚不能排除启动间执行路径差异。
