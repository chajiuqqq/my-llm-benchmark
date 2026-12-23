# DeepSeek-V4-Flash-0731 部署优化与实测记录

目标主机：`pindev@10.10.80.30`（aiserver03）；主要 API：`http://10.10.80.30:48000`。
实验记录日期为 **2026-10-10 至 2026-10-11**，NUMA1 的 TP4 对照使用端口 **48001**。
本文根据本地配置快照、启动日志、benchmark JSON 和既有报告整理；未重新部署或压测远端服务。

最后记录的服务配置是 **[v10：TP2 / GPU0,1 / B12X 默认 / util=0.965](v10/README.md)**：
KV 1,145,270 tokens，最大上下文 1,048,576，ctx=0 的 C1/C8 有效中位数
182.1 / 598.3 tok/s，并有一条服务端确认输入 999,975 tokens 的真实长上下文成功请求。
这里的“最后记录”指 2026-10-11 的归档状态，不代表已经核验远端当前状态。

## 版本规则

- **同一服务配置归入同一个版本**。重复轮次、复测批次、不同并发、不同输入上下文属于实验维度，
  放在该版本的 `experiments/` 下；不会因重测而递增版本号。
- 镜像、TP、GPU 集合、显存利用率、调度参数或通信后端变化，视为不同配置。
  容器名、缓存卷名和重启策略属于运维信息，不因其单独变化拆分性能版本。
- 本目录的 v1–v10 是本机这次部署优化的配置编号，与 `models/` 下的历史镜像版本编号、
  `cards/` 中图片修订名的 v1/v2/v3 分别独立。
- 启动失败的配置也有版本号，便于记录失败原因；**没有 TPS 或 KV 实测时写“无”，不填推算值**。
  v3/v6/v8 只有既有报告中的错误摘录，本地没有相应独立失败日志。
- 每个版本都有中文 `README.md`、`config.json`。配置摘要的证据路径以本部署目录为根；
  KK 版本共同参考 [v2 的完整参数解析](v2/experiments/document-five-rounds/resolved-profile.json)，
  各版本摘要中的覆盖项优先。失败版本的摘要表示计划启动配置。

## 配置演进

除 v1 外，均使用固定 KK 镜像与 `ds4-flash` / `rtx-pro-6000-pcie` profile。
比较基准列用于说明配置变化，版本号不表示性能排名。

| 版本 | 比较基准 | TP / 物理 GPU | util | TP allreduce | 主要变化与结果 |
|---|---|---|---:|---|---|
| [v1](v1/README.md) | — | TP3 / 0,1,2 | 0.88 | PYNCCL 回退 | 旧 r27 基线，16 槽、batch 8192、上下文 1,000,000 |
| [v2](v2/README.md) | v1 | TP2 / 0,1 | 0.975 | B12X 默认档 + PYNCCL 回退 | 固定 KK 镜像与文档 profile；五轮、TP 扫描及 B12X 对照复跑合并 |
| [v3](v3/README.md) | v2 | TP3 / 0,1,2 | 0.975 | 未进入运行阶段 | **失败**：64 个注意力头不能被 TP3 整除 |
| [v4](v4/README.md) | v2 | TP4 / 0,1,2,3 | 0.975 | B12X 默认档 + PYNCCL 回退 | 跨 NUMA 增加卡数；KV 与中高并发增加，C1 大幅下降；两轮合并 |
| [v5](v5/README.md) | v4 | TP4 / 0,1,2,3 | 0.975 | PYNCCL（`off`） | 关闭 B12X PCIe allreduce，C1 恢复到 211.4 tok/s |
| [v6](v6/README.md) | v4 | TP4 / 3,4,5,6 | 0.975 | 未进入运行阶段 | **失败**：NUMA1 的 GPU6 已有 ComfyUI，空闲显存不足 |
| [v7](v7/README.md) | v6 | TP4 / 3,4,5,6 | 0.96 | B12X 默认档 + PYNCCL 回退 | 降低显存预算后启动成功，端口 48001，C8 单轮 723.7 |
| [v8](v8/README.md) | v2 | TP2 / 0,1 | 0.975 | 旧 custom allreduce 路径 | **失败**：`off` 后触发 `invalid argument`，不可照搬 TP4 做法 |
| [v9](v9/README.md) | v2 | TP2 / 0,1 | 0.975 | PYNCCL（`band0`） | 两条阈值归零完成对照；低并发比同批 B12X 慢 |
| [v10](v10/README.md) | v2 | TP2 / 0,1 | 0.965 | B12X 默认档 + PYNCCL 回退 | 降低显存预算，解码基本持平；标准扫描、上下文复测与 1M 验证合并 |

### 镜像、硬件与共同参数

| 项目 | v1（旧 r27） | v2–v10（KK，含失败尝试） |
|---|---|---|
| 镜像 | `voipmonitor/vllm:gilded-gnosis-v20-vllm966d57c-sibbbdccc-fi801d57a-cu132-20260803-r27` | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` |
| vLLM 自报版本 | `0.11.2.dev280+gilded.gnosis.v20.vllm966d57c.sibbbdccc.fi801d57a.cu132.20260803.r27` | `0.1.dev21691+g622912b9b` |
| 最大上下文 | 1,000,000 | 1,048,576 |
| `max_num_seqs` | 16 | 8 |
| `max_num_batched_tokens` | 8192 | 4096 |
| DCP / 推测解码 | DCP1 / DSpark K5 | DCP1 / DSpark K5；probabilistic draft + standard rejection |
| KV / 前缀缓存 | FP8 / 开 | FP8 / 开，retention interval 4096 |
| block / graph cap | 此处未从旧完整启动参数核验 | 256 / 48 |
| 注意力 / MoE | 详见旧运行日志，不补套 KK 参数 | B12X / b12x |
| 其他 | 旧启动脚本及容器快照 | async scheduling、chunked prefill；temperature=1、top_p=1；thinking=true、reasoning_effort=high |

硬件记录为 RTX PRO 6000 Blackwell Server Edition 96GB，驱动 580.178.04，
每卡功耗上限 600W；GPU0/1 在 NUMA0，GPU3/4/5/6 在 NUMA1。
模型目录 `/data2/DeepSeek-V4-Flash-0731`：v1 挂载到 `/root/models` 下，
KK 版本只读挂载到 `/model`。KK 请求的 `FULL_AND_PIECEWISE` 在运行时降为
`FULL_DECODE_ONLY`，完整启动证据保留在 v2。

镜像 digest 固定不等于权重 revision 已证明一致：配置元数据与文档样本匹配，
下载记录的 repo SHA 与文档 profile revision 不同，未逐字节比较全部权重。
本机硬件也与文档参考测表不同，社区数字保留在对比材料中，不算本机实测。

## 实测总表

下面都是 **ctx=0 的合计输出 tok/s**；冷预填也是 tok/s。
不同批次独立列出，不把所有复测混成一个“最佳值”。`—` 表示未测；
失败版本见配置表，没有有效结果。

| 版本 / 实验批次 | C1 | C2 | C4 | C8 | 32K 冷预填 | 上报 KV tokens | 样本口径 |
|---|---:|---:|---:|---:|---:|---:|---|
| v1 / baseline | 172.1 | 228.0 | 429.1 | 619.4 | 10,218 | 1,658,649 | 各档单轮 |
| v2 / document-five-rounds | 182.3 | — | — | 600.1 | 11,131 | 1,288,411 | C1/C8/预填五轮中位数 |
| v2 / tp-scan | 192.5 | 259.8 | 387.1 | 604.9 | 11,075 | 同上 | 各档单轮 |
| v2 / b12x-rerun | 196.8 | — | — | 601.7 | 9,366 / 9,228 / 9,224 | 同上 | C1 五轮中位数，C8 四个有效窗口中位数 |
| v4 / run1 | 71.3 | 322.3 | 458.6 | 682.3 | 9,643 | 7,381,975 | 各档单轮 |
| v4 / run2 | 77.2 | 316.9 | 474.7 | 647.7 | 9,443 | 同上 | 各档单轮 |
| v5 / tp-scan | 211.4 | 321.0 | — | 684.7 | — | 7,372,544 | 各档单轮 |
| v7 / tp-scan、预填复跑 | 101.9 | 332.6 | 499.0 | 723.7 | 8,204 / 6,867 | 7,167,192 | 解码单轮，预填分时段两轮 |
| v9 / band0 | 174.1 | 233.5 / 271.9 | 389.6 / 392.4 | 586.6 | 9,254 | 1,288,411 | C1/C8 五轮中位数，C2/C4 各两次原始读数 |
| v10 / standard + 独立上下文格 | 182.1 | 270.6 | 396.1 | 598.3 | 9,160 / 7,799 | 1,145,270 | C1/C2/C4/C8 有效样本数 6/5/5/4；预填分批读数 |

v1 还有 C16=890.9；C32=940.3 带容量受限、未满并发与预热超时标记，
实际约 16 running / 16 waiting，不能当成满 C32 成绩。
v2 的 B12X 复跑 C8 有一个无效窗口，v10 的 C8 也有一个容量受限窗口；
这些原始文件都保留，但不进入有效中位数。

### 各次优化得到什么

1. **v1 → v2：换镜像并收敛到文档 TP2 profile。** 少用一张卡，
   首批五轮 C1 比旧基线高约 5.9%，C8 低约 3.1%；镜像和调度同时变化，
   且旧基线只有一轮，因此这是部署整体的观测差异。
2. **v2 → v4：增加到 TP4。** KV 从约 129 万变为 738 万，C2–C8 单轮吞吐提高，
   C1 却降到 71–77。**v4 → v5** 仅改通信开关，C1 回升到 211.4，
   支持 B12X world size 4 小消息路径造成低并发慢化的解释。
3. **v4 → v6 → v7：换同 NUMA 卡组并降低 util。** 0.975 因 GPU6 已有占用起不来，
   0.96 可以启动；C1=101.9、C8=723.7。GPU 集合与预算一起变化，
   无法给出纯 NUMA 收益，C1 也仍未达到 v5。
4. **v2 → v8 → v9：验证 TP2 是否也应该走 PYNCCL。** `off` 会崩溃，
   `band0` 可运行。与同批 v2 B12X 对照，C1 有效中位数约低 11.6%，C8 约低 2.5%，
   32K 冷预填接近；因此本机 TP2 保留 B12X 默认档。
5. **v2 → v10：用 KV 容量换显存余量。** KV 减少约 11.1%，
   C1/C8 与 v2 首批五轮中位数基本持平；没有证据说明 decode 加速。
   v10 补齐 0–512K 上下文测试及真实约 1M 输入验证。

### v10 不同上下文的输出

每格为合计 TPS 的有效中位数，括号为有效样本数。全部使用独立进程单格实验与标准扫描 ctx=0，
未将有已知污染的早期批量上下文扫描混入。

| 上下文 | C1 | C2 | C4 | C8 |
|---|---:|---:|---:|---:|
| 0 | 182.1 (6) | 270.6 (5) | 396.1 (5) | 598.3 (4) |
| 8K | 191.4 (2) | 269.4 (2) | 408.4 (2) | 606.9 (3) |
| 32K | 184.5 (2) | 268.3 (2) | 402.2 (2) | 591.4 (1) |
| 128K | 172.4 (2) | 251.0 (2) | 370.9 (2) | — |
| 256K | 159.0 (4) | — | 344.8 (2) | — |
| 512K | 165.0 (3) | — | — | — |

256K C1 的四个样本为 128.2 / 147.0 / 171.0 / 171.8，波动很大；
不能把其中位数低于 512K 当成性能规律。真实长输入验证见
[longctx-1m.log](v10/experiments/context/longctx-1m.log)，
更多 TTFT、接受长度、冷预填和缓存命中结果见 [v10 详细报告](v10/reports/performance-20261011-tp2-u965.md)。

## 测试口径与证据边界

- 使用 `llm_decode_bench.py` v0.7.9，temperature=1、respect EOS、max_tokens=8192；
  就绪后预热 15 秒、通常测 30 秒，窗口结束终止长输出。不是完整请求完成耗时。
- TPS 由 OpenAI continuous usage 的 `completion_tokens` 计数，
  Prometheus 用于调度与计数验证；`合计/并发` 是均摊吞吐，不是请求速度分位数。
- 客户端是工作机到内网服务，TTFT 和冷预填指标含网络、调度及首 token 前处理。
  `context=0` 仍有短提示输入；冷预填用唯一前缀避免重复缓存加速。
- **预填存在时段漂移**：同配置 32K 曾从约 11.1k 降到约 9.3k，
  后续又测到 7.8k。不同批次甚至不同日子的预填不能用于单变量性能归因。
- 单格解码也有运行间波动；同配置复测归并目录，但汇总仍保留批次、有效性和样本数。
  `capacity_limited`、`underfilled`、`warmup_timed_out`、`loop_detected` 或错误窗口不进入有效中位数。
- 原报告中的“0.958 最低 util”“其他 util 的预计 KV”是显存预算估算，
  不属于已部署实测版本；0.88 对 KK TP2 的不可行性也是原报告的预算分析，
  不应与旧 r27 TP3 的 0.88 成功运行混淆。

## 目录结构

```text
.
├── README.md
├── v1/                     # 旧 r27 TP3 基线
├── v2/                     # KK TP2 B12X：所有同配置复测
│   ├── README.md
│   ├── config.json
│   ├── reports/
│   └── experiments/
│       ├── document-five-rounds/  # 五轮、完整配置、契约、日志、遥测
│       ├── tp-scan/
│       └── b12x-rerun/
├── v3/                     # KK TP3 启动失败
├── v4/                     # TP4 B12X：run1、run2
├── v5/                     # TP4 PYNCCL
├── v6/                     # TP4 NUMA1 util .975 启动失败
├── v7/                     # TP4 NUMA1 util .96；含预填复跑
├── v8/                     # TP2 off 启动失败
├── v9/                     # TP2 band0 PYNCCL
├── v10/                    # TP2 B12X util .965
│   ├── README.md
│   ├── config.json
│   ├── reports/
│   └── experiments/
│       ├── standard/       # 标准扫描、reruns/
│       └── context/        # 单格复测、历史批量、1M 日志
├── scripts/                # 通用部署、冒烟、扫描、汇总脚本
├── reports/                # 跨版本分析：TP 扫描、TP2 通信对照
├── comparisons/            # 跨版本对比文档、HTML、cards/
└── archive/k8s-backup/      # 当时暂停 qwen3 的 Deployment 备份
```

所有原始 JSON、日志、CSV、Prometheus 快照、图片和备份均原样搬迁；
历史日志与 JSON 内写入的旧输出路径继续保留，以维护原始记录。
旧报告的文件引用已同步更新，取数范围差异在版本说明中补注。

### 旧目录到版本目录的对应关系

| 原位置 | 新位置 |
|---|---|
| 根目录 `decode.json` / `prefill.json` / `bench.sh` | `v1/experiments/baseline/` |
| `tp2-kk/original-runtime.log` | `v1/logs/original-runtime.log` |
| `tp2-kk/`（其余文件） | `v2/experiments/document-five-rounds/` |
| `tp-sweep/tp2/` | `v2/experiments/tp-scan/` |
| `tp-sweep/tp2-b12x-rerun/` | `v2/experiments/b12x-rerun/` |
| `tp-sweep/tp4-run1/` / `tp-sweep/tp4/` | `v4/experiments/run1/` / `v4/experiments/run2/` |
| `tp-sweep/tp4-nccl/`（decode 与日志） | `v5/experiments/tp-scan/` |
| `tp-sweep/tp4-numa1-3456/` | `v7/experiments/tp-scan/` |
| `tp-sweep/tp4-nccl/prefill-now.json` | `v7/experiments/prefill-rerun/prefill-now.json` |
| `tp-sweep/tp2-band0/` | `v9/experiments/band0/` |
| `tp-sweep/u965/` / `tp-sweep/u965-ctx/` | `v10/experiments/standard/` / `v10/experiments/context/` |
| `tp-sweep/*.sh` / `tp-sweep/*.py` | `scripts/` |
| `tp-sweep/README.md` / TP2 PYNCCL 报告 | `reports/` |
| 原单版本性能报告 | 各版本 `reports/` |
| 根目录 TP3 性能卡与提示词 | `v1/cards/` |
| `cards/`、对比 HTML、`tp2-vs-tp3.md` | `comparisons/` |
| `tp-sweep/k8s-backup/` | `archive/k8s-backup/` |

`prefill-now.json` 的归属依据是原始 JSON 的端点 `:48001`、KV budget 7,167,192，
以及旧报告对 NUMA1 预填复跑的记录。v9 的 `decode-run2.json` 还含 C2/C4，
因此总表列出两次原始读数，修正旧报告“只有一次扫描”的取数范围说明。

## 汇总与复现

在本部署目录运行以下命令，前两项只读取归档数据：

```bash
# 各版本标准扫描的逐轮结果与有效性标志；不是多轮中位数总表
python3 scripts/summarize.py

# v10 独立上下文格 + 标准扫描 ctx=0 的有效中位数
python3 scripts/ctx-table.py

# v2 最初五轮的结果与有效性校验
python3 v2/experiments/document-five-rounds/summarize.py
```

通用脚本入口：

| 脚本 | 用途 |
|---|---|
| [deploy-tp-mode.sh](scripts/deploy-tp-mode.sh) | 在目标机启动固定 KK 镜像，覆盖 TP/GPU/util/端口/通信模式 |
| [smoke.py](scripts/smoke.py) | 法国首都、17×23、水沸点三个用例 |
| [sweep.sh](scripts/sweep.sh) | 冒烟通过后测 C1/2/4/8 + 32K 冷预填 |
| [ctx-cells.sh](scripts/ctx-cells.sh) | 每格独立进程的上下文扫描 |
| [ctx-table.py](scripts/ctx-table.py) | 默认读取 v10 归档并剔除无效窗口 |
| [longctx_check.py](scripts/longctx_check.py) | 校准并发起真实约 1M tokens 的请求 |
| [deploy-tp.sh](scripts/deploy-tp.sh) / [ctx-sweep.sh](scripts/ctx-sweep.sh) | 历史脚本；批量上下文扫描曾产生污染结果 |

例如，复现最后记录配置时在 **目标机**执行通用启动脚本：

```bash
TP=2 GPUS=0,1 PORT=48000 UTIL=0.965 ALLREDUCE_MODE=default \
  RESTART_POLICY=unless-stopped \
  NAME=ds4-0731-kk-tp2-u965-20261011 \
  VOLUME=ds4-0731-kk-tp2-20261010-runtime \
  bash scripts/deploy-tp-mode.sh
```

该脚本会执行 `docker run`，已有同名容器会被改名保留；执行前应确认对应端口与 GPU 可用。
本次整理未执行上述部署命令。工作机复测时指定新的输出目录，保留现有归档：

```bash
KV_BUDGET=1145270 bash scripts/sweep.sh \
  /tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py \
  v10/experiments/new-standard-run

KV_BUDGET=1145270 bash scripts/ctx-cells.sh \
  /tmp/ds-endpoint-bench-client-20261010/llm_decode_bench.py \
  v10/experiments/new-context-run 32k:4

python3 scripts/longctx_check.py \
  --host http://10.10.80.30:48000 --target-tokens 1000000
```

新增上下文实验可通过 `ctx-table.py` 的参数显式纳入，例如
`python3 scripts/ctx-table.py new-context-run`；
相对路径按脚本的数据根目录 `v10/experiments/` 解析，也接受绝对路径。
新增配置则递增版本号，记录与已有版本的参数差异、原始结果、有效样本数及比较基准。
