# DeepSeek-V4.1-Flash NVFP4：8 × RTX PRO 5000 72GB 部署与调优记录

2026-10-13 在 `devv@100.91.163.25` 完成 NVFP4 部署，随后关闭 B12X PCIe oneshot 并完成五轮性能复测。本目录采用 **NVFP4 + B12X autotune + 自适应 DSpark K7 + cost-scale 0.5 + oneshot off**。

关闭 oneshot 后，短提示 C1/C2/C8/C32 合计吞吐为 **203.04 / 343.04 / 644.93 / 1260.11 tok/s**；相对 NVFP4 首轮配置，C1/C2/C8 分别提高约 **4.46 / 6.05 / 1.53 倍**，C32 基本持平。本次启动的共享逻辑 KV 容量为 **7,450,435 tokens**。详见 [NVFP4 oneshot-off 原始报告](reports/performance-oneshot-off-20261013.md)。

按本目录最后一次测试记录，NVFP4 在 8000 端口运行，占用全部 8 张 GPU。

## 目录结构

根目录保留部署入口；报告、原始测试数据和运行证据分别存放。文件名中的测试批次与日期保持原样，方便核对历史记录。

```text
.
├── README.md
├── compose.yaml
├── overlays/                 # 镜像兼容补丁及 diff
├── scripts/                  # smoke、完整验证、量化分派检查
├── reports/                  # 三份原始性能报告
├── benchmarks/               # 三批原始 benchmark 数据
├── evidence/
│   ├── checkpoint/           # 下载文件与分片检查
│   ├── compatibility/        # 初次加载失败与补丁检查
│   ├── oneshot-on/           # 首轮启动、smoke、GPU、容器记录
│   └── oneshot-off/          # 优化后复测记录
└── archive/                  # 历史辅助配置与对比图存档
```

文件索引见下文 [NVFP4 原始报告与数据索引](#nvfp4-原始报告与数据索引)。[evidence/README.md](evidence/README.md) 说明各批次证据的对应关系；[archive/README.md](archive/README.md) 说明历史辅助文件的用途。

## NVFP4 配置演进

本目录记录两组 NVFP4 服务配置：首次成功部署时的 **oneshot on**，以及关闭小消息 oneshot 后采用的 **oneshot off**。同一配置的短提示复测与上下文扫描归入同一组。

两组配置均使用相同 NVFP4 checkpoint、固定镜像和兼容补丁，共同参数为 TP8 / DCP1、B12X autotune、自适应 DSpark K7、cost-scale 0.5、probabilistic 草稿采样、RAM Engram、131072 总上下文、32 请求槽位、4096 预填充 token 预算及 GPU 前缀缓存。测试期间每卡功率上限为 300 W。

| NVFP4 配置 | 测试阶段 | oneshot 普通阈值 | oneshot fused 阈值 | 调整与结果 | 原始报告 |
|---|---|---:|---:|---|---|
| 首轮·oneshot on | 兼容补丁生效后的首次部署 | 98304（96 KiB） | 98304（96 KiB） | 完成短提示、上下文及功能检查；C1/C2 吞吐较低 | [首轮解码与预填充](reports/performance-20261013.md)、[首轮上下文扫描](reports/performance-context-20261013.md) |
| **优化后·oneshot off（本目录采用）** | 已缓存 runtime 卷重启后的五轮复测 | **0** | **0** | **只关闭两个 oneshot 阈值，小消息改走 PYNCCL；小并发明显提升，高并发基本持平** | **[五轮复测](reports/performance-oneshot-off-20261013.md)** |

两个阈值分别为 `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` 与 `VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE`。本次调优没有改动 checkpoint、量化补丁或自适应验证参数，尚未进行 NVFP4 专用 cost-scale 扫描。

### NVFP4：关闭 oneshot 前后的短提示性能

C1/C2/C4/C8/C16/C32 表示并发请求数。context=0 表示不添加额外填充，实际短提示约为 91 tokens。下表均为**合计输出 tok/s**，不是每请求吞吐。

首轮 on 使用 tuned 套件的两个窗口中位数，优化后 off 使用完整复测的五轮中位数。两组在同一台机器上先后启动测试，轮数和缓存状态不同，属于历史对照；不能据此认定小幅变化具有统计显著性。

| 并发 | NVFP4·oneshot on | NVFP4·oneshot off | off / on |
|---:|---:|---:|---:|
| 1 | 45.48 | **203.04** | ×4.46 |
| 2 | 56.68 | **343.04** | ×6.05 |
| 4 | 325.72 | **471.90** | ×1.45 |
| 8 | 422.88 | **644.93** | ×1.53 |
| 16 | 773.65 | **799.09** | ×1.03 |
| 32 | 1250.15 | **1260.11** | ×1.01 |

来源：[NVFP4 首轮解码报告](reports/performance-20261013.md)、[NVFP4 off 五轮结果](reports/performance-oneshot-off-20261013.md)。off 组 C4 包含一项 `capacity_limited` 测量，按原报告采用包含该测量的中位数，严格有效性规则见下节。

本轮主要收益集中在小并发，C16/C32 的变化较小。off 组 C1 的估算执行步速为 76.90 steps/s，有效接受长度为 2.64，实际自适应草稿深度为 5.57；C8 分别为 292.80 / 2.22 / 2.21。步速与接受长度由 token 计数推导，不是 GPU profiler 直测，详见 [复测执行步速与接受长度分析](reports/performance-oneshot-off-20261013.md)。

### NVFP4·oneshot off：长上下文与延迟

每格为五轮中位数，单位为合计输出 tok/s。4K/32K 对应 4096/32768 输入 tokens；“128K 总上下文场景”实际输入为 **121856 tokens**，为输出与校准预留空间，不是完整 131072-token 输入。

| 并发 | 短提示 | 4K | 32K | 121856 | 121856 相对短提示 |
|---:|---:|---:|---:|---:|---:|
| 1 | 203.04 | 197.73 | 200.32 | 201.41 | -0.8% |
| 2 | 343.04 | 335.40 | 339.84 | 333.67 | -2.7% |
| 4 | 471.90 | 466.32 | 466.54 | 459.30 | -2.7% |
| 8 | 644.93 | 649.25 | 643.01 | 626.51 | -2.9% |
| 16 | 799.09 | 804.27 | 792.88 | 764.41 | -4.3% |
| 32 | 1260.11 | 1253.94 | 1236.05 | 1187.20 | -5.8% |

NVFP4 off 的短提示 TTFT p50 在 C1/C2/C8/C32 分别为 0.287 / 0.305 / 0.564 / 0.698 秒；121856 输入、C32 时为 2.77 秒。NVFP4 首轮 on 的同档 C32 为 1180.90 tok/s、TTFT p50 3.289 秒，相对该套件短提示下降 4.5%；off 的 C32 长上下文吞吐为 1187.20 tok/s，与首轮基本持平。长上下文主要增加首 token 等待时间，高并发稳态吞吐衰减较小。TTFT 数值是各窗口 p50 的中位数，低并发样本少，不代表稳定的线上分位数。

**有效性说明：**NVFP4 复测有 3 个“轮次 × 并发”测量被 runner 标为 `capacity_limited`：`decode-1` 的 C4、`decode-4k-4` 的 C4、`decode-128k-4` 的 C8。标记依据是窗口平均等待队列大于 0。原报告认为是窗口开始时的瞬时排队，并在上表采用包含这些测量的五轮中位数；**按共享 runner 的严格规则，涉及的单元格仍为 INVALID**。仅取 `ok` 轮次时，原报告称相应 C4/C8 数值变化在 1–2% 内。原始标记保留在 [samples.csv](benchmarks/bench-nvfp4-oneshot-off-ctx-20261013/samples.csv)，不能表述为本轮全部有效。

来源：[NVFP4 off 上下文、延迟及无效测量说明](reports/performance-oneshot-off-20261013.md)、[NVFP4 首轮上下文扫描](reports/performance-context-20261013.md)。

### 冷预填充与共享 KV 容量

冷预填充单并发、使用唯一前缀避免缓存命中；实际输入为 8194 / 32770 tokens。吞吐按输入 tokens / TTFT 计算，包含首 token 前的服务开销，不是纯 GPU 内核速度。

| 配置 / 测试 | 8K 冷预填充（tok/s） | 32K 冷预填充（tok/s） | 共享逻辑 KV tokens | 原始报告 |
|---|---:|---:|---:|---|
| NVFP4·on，首轮 tuned | 9611 | 9813 | 7,442,674 | [首轮解码与预填充](reports/performance-20261013.md) |
| NVFP4·off，五轮中位数 | **10447** | **10884** | **7,450,435** | [NVFP4 off 报告](reports/performance-oneshot-off-20261013.md) |

NVFP4 off 的 8K/32K 冷预填充 TTFT 为 0.784 / 3.010 秒。NVFP4 on 的第二次预填充测量为 9706 / 10339 tok/s，两次中位数为 9658.5 / 10076，保留在 [首轮上下文报告](reports/performance-context-20261013.md)。这些预填充差异不归因于关闭小消息 oneshot。

首轮启动日志的显存核算如下。它们是运行时分配量，不是 checkpoint 文件大小，也不是就绪时整卡总占用：

| 首轮 NVFP4 启动核算 | 数值 |
|---|---:|
| 每卡模型加载分配 | 44.87 GiB |
| 每卡可用 KV 显存 | 18.12 GiB |
| 共享逻辑 KV tokens | 7,442,674 |

来源：[首轮显存与启动记录](reports/performance-20261013.md)。NVFP4 off 复测的 KV 显存为 18.13 GiB/卡，容量为 7,450,435 tokens；相比首轮的小幅变化属于启动时核算差异。KV 容量由所有请求共享，不是单请求上下文上限；不同启动的容量略有变化，应使用当次日志值。

## 部署信息与当前参数

| 项目 | 值 |
|---|---|
| 服务器 | `devv@100.91.163.25` |
| 远端目录 | `/home/devv/ds41-flash-nvfp4-tp8` |
| 容器 | `ds41-flash-nvfp4-tp8` |
| API base | `http://100.91.163.25:8000/v1` |
| API model | `DeepSeek-V4.1-Flash-NVFP4` |
| Checkpoint | `/data/DeepSeek-V4.1-Flash-NVFP4`，只读挂载 |
| Checkpoint revision | `3431dde3247c13b5957f682b1e3c6fcae2566079` |
| runtime 缓存卷 | `ds41-flash-nvfp4-tp8-runtime` |
| 镜像 ID | `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e` |
| vLLM / 主机驱动 | `0.1.dev21823+g19f2c20ed` / `595.99.02` |

[compose.yaml](compose.yaml) 按 image ID 固定本机 Karmic Kraken 镜像，`pull_policy: never`；通过 `HF_HUB_OFFLINE=1` 和 `TRANSFORMERS_OFFLINE=1` 禁止运行时下载模型。GPU 显存利用率为 0.95，两个 oneshot 阈值已置 0：

```yaml
B12X_AUTOTUNE: "1"
VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE: "0"
VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE: "0"
```

启动参数：

```text
--checkpoint original
--engram-table-memory ram
--mode dspark
--draft-tokens 7
--adaptive-verification=true
--adaptive-verification-cost-scale 0.5
```

`--checkpoint original` 选择非 CSF 加载设置，实际模型路径仍为显式配置的本地 NVFP4 checkpoint。混合量化配置由模型自动检测，**不要强制设置全局 `modelopt_fp4`**。

下载检查确认 84 个仓库文件均符合下载器元数据记录的大小，索引中的 48 个 safetensors 分片全部存在，未发现下载残片。此检查验证存在性与记录大小，未验证完整分片哈希。证据见 [checkpoint-validation.json](evidence/checkpoint/checkpoint-validation.json)。

<a id="required-compatibility-overlay"></a>

## 必需的 NVFP4 兼容补丁

固定镜像同时包含支持 NVFP4 分派的上游 `deepseek_v41` 实现和原生 B12X `deepseek_v4_1` 实现；在这些 GPU 上选择后者。其原始量化类无条件选择 MXFP4 MoE 专家，未经补丁启动会报：

```text
KeyError: 'layers.0.ffn.experts.routed_experts.w13_input_scale'
```

[overlays/quant_config.py](overlays/quant_config.py) 以只读方式覆盖原生量化模块。它读取 checkpoint 的 `moe_quant_algo` 和 `quantized_layers`，只把列表中的 40 个目标专家层分派到镜像已有的 `ModelOptNvFp4FusedMoE`。3 个 DSpark 层（40–42）保持 MXFP4；原生 MXFP8 线性层、embedding、attention 和 Engram 保持原有分派，不改写 checkpoint 张量。

可审阅差异见 [quant_config.patch](overlays/quant_config.patch)。[check_overlay.py](scripts/check_overlay.py) 使用目标和草稿的实际 checkpoint 配置，在不分配模型权重的情况下检查分派，结果见 [check-overlay.log](evidence/compatibility/check-overlay.log)。最初未打补丁的加载失败保留在 [server-initial-attempt.log](evidence/compatibility/server-initial-attempt.log)。

**补丁与固定镜像绑定。** 更新镜像后需重新审查或移除，避免旧文件覆盖新版实现中的修复。上方保留英文锚点，以兼容已有原始报告中的章节链接。

## 运维

在服务器上运行：

```bash
cd /home/devv/ds41-flash-nvfp4-tp8
docker compose up -d
docker compose logs -f --tail 100 model
curl -fsS http://127.0.0.1:8000/health
python3 scripts/smoke.py --output /tmp/ds41-flash-nvfp4-smoke-new.json
# 需要停止服务时执行
docker compose stop
```

服务监听 8000 端口，未设置 API key；调用时模型名应使用 `DeepSeek-V4.1-Flash-NVFP4`。启动前需确认全部 8 张 GPU 可供本服务使用。

## 验证流程与测试口径

[validate.py](scripts/validate.py) 等待健康检查通过，从启动日志提取实际共享逻辑 KV 容量，再运行 [smoke.py](scripts/smoke.py) 和共享 benchmark runner。它保存启动及最终日志、GPU 状态、容器状态和退出码；服务器上需有 `/home/devv/benchmark/run.py`。完整指标和有效性规则见 [共享测试方法](../../benchmark/README.md)。

整理后的目录同步到服务器后，在部署根目录运行：

```bash
python3 scripts/validate.py
# 或指定一个尚不存在的证据目录
python3 scripts/validate.py --output-dir evidence/runs/manual-new
```

默认将新验证证据写入 `evidence/runs/<UTC 时间戳>/`，benchmark 数据写入 `benchmarks/bench-<suite>-<UTC 时间戳>/`。指定的证据目录必须尚不存在，避免覆盖历史记录。脚本仍执行首轮验证口径的 tuned/full 各一轮；五轮调优复测使用下方共享 runner 命令。

Smoke 覆盖模型发现、非流式算术、开启/关闭思考的流式响应、解析后的工具调用、纯红色图片、4 个同时进行的算术请求，以及测试后的健康状态。它们是功能检查，不是量化精度评测。

首轮测试使用：

- `tuned`：一轮，C1/C2/C4/C8/C16/C32，每个短提示单元格两个窗口，另测 8K/32K 冷预填充。
- `full`：一轮，相同并发梯度，输入为短提示 / 4K / 32K / 121856，另测 8K/32K 冷预填充。
- 初始预热 15 秒，稳态计量窗口 30 秒；temperature=1、top_p=0.95、遵循 EOS，输出上限 8192 tokens。

因此首轮短提示每格共有三个窗口，短提示调优对比使用 tuned 的两个窗口，第三个窗口归入上下文报告；长上下文每格一个窗口。失败、并发未填满或容量受限的测量保留无效标记。

关闭 oneshot 后，用共享 runner 随附的 `llm_decode_bench.py` v0.7.9 执行完整矩阵，**每格五轮取中位数**。在服务器部署目录中复现，指定新的本地结果目录，并将 KV 预算换成当次启动日志值。

```bash
cd /home/devv/ds41-flash-nvfp4-tp8
python3 /home/devv/benchmark/run.py benchmarks/bench-nvfp4-context-new \
  --model DeepSeek-V4.1-Flash-NVFP4 --suite full --rounds 5 --kv-budget 7450435
```

上下文解码测试允许复用前缀，测量的是预热后的稳态 decode，不能据此推断完全不同前缀下的冷预填充或 KV 容量。默认 runner 任一轮无效则整格 INVALID；本页 NVFP4 off 表按原报告包含标记测量的方式列出，例外已在性能表后说明。

## 启动、功能检查与测试记录

首次打补丁的容器于 **2026-10-13 06:18:12 UTC** 启动，**06:54:34 UTC** 观察到健康状态，约 36 分钟；新 runtime 卷需要首次 B12X 调优。模型加载约 157 秒，每卡分配 44.87 GiB。关闭 oneshot 后使用已缓存 runtime 卷再次启动，到就绪约 7 分钟，见 [复测启动记录](reports/performance-oneshot-off-20261013.md)。

首轮 8 组 smoke 全部通过，包括两种流式思考模式、算术结果 `391`、解析后的 `multiply(a=17,b=23)`、红色图片响应和 4 并发算术。证据见 [smoke.json](evidence/oneshot-on/smoke.json) 与 [smoke.log](evidence/oneshot-on/smoke.log)。部署客户端通过 Tailscale 访问健康与模型发现接口也返回 HTTP 200，见 [client-discovery.json](evidence/oneshot-on/client-discovery.json)。

首轮就绪时每卡显存占用 70,131–70,195 MiB，包含已分配 KV 池和 CUDA graphs，不只是模型权重；功率上限 300 W，驱动 595.99.02。证据见 [ready-gpu.csv](evidence/oneshot-on/ready-gpu.csv)、[server-startup.log](evidence/oneshot-on/server-startup.log) 和 [ready-container.json](evidence/oneshot-on/ready-container.json)。

首轮两套测试于 **2026-10-13 07:24:00 UTC** 完成，共 36 个正式 decode 窗口全部通过有效性检查，两个预填充测试均完成。最终健康 HTTP 200，容器运行、重启次数 0、无 OOM。测试后显存为 70,161–70,207 MiB/卡，证据见 [server-final.log](evidence/oneshot-on/server-final.log)、[final-gpu.csv](evidence/oneshot-on/final-gpu.csv)、[final-container.json](evidence/oneshot-on/final-container.json) 和 [validation-status.json](evidence/oneshot-on/validation-status.json)。这些证据属于首轮测试，未打补丁的失败单独记录。

oneshot-off 复测日期为 **2026-10-13（America/New_York）**，正式窗口位于 **2026-10-14 UTC**；这是同一次测试的两种时区记法。复测的 8 组 smoke 也全部通过，见 [smoke-oneshot-off.json](evidence/oneshot-off/smoke-oneshot-off.json)；状态证据见 [ready-gpu-oneshot-off.csv](evidence/oneshot-off/ready-gpu-oneshot-off.csv)、[ready-container-oneshot-off.json](evidence/oneshot-off/ready-container-oneshot-off.json)、[final-gpu-oneshot-off.csv](evidence/oneshot-off/final-gpu-oneshot-off.csv) 和 [final-container-oneshot-off.json](evidence/oneshot-off/final-container-oneshot-off.json)。复测的无效标记按前述说明保留。

## NVFP4 原始报告与数据索引

| 测试 / 配置 | 原始报告 | 本地原始数据 |
|---|---|---|
| oneshot on：短提示与冷预填充 | [首轮解码与预填充报告](reports/performance-20261013.md) | [bench-tuned-20261013T065442Z/](benchmarks/bench-tuned-20261013T065442Z/) |
| oneshot on：上下文扫描 | [首轮上下文报告](reports/performance-context-20261013.md) | [bench-full-20261013T070503Z/](benchmarks/bench-full-20261013T070503Z/) |
| oneshot off：完整复测 | [NVFP4 五轮性能报告](reports/performance-oneshot-off-20261013.md) | [bench-nvfp4-oneshot-off-ctx-20261013/](benchmarks/bench-nvfp4-oneshot-off-ctx-20261013/) |

原始目录保留每轮 JSON、日志、`samples.csv`、`summary.md` 和 `manifest.json`。原始 manifest、状态 JSON 与日志中的远端路径保留测试当时的值，历史服务器副本位置见各报告；本地文件按本页链接查找。

## 验证边界

已验证功能、最多 32 并发、最长 121856 输入的稳态吞吐和 8K/32K 冷预填充。未做量化精度、长上下文回答准确率、长链路思考质量或超过 32 并发的排队评测；视觉仅通过单张红色图片 smoke。未做 NVFP4 专用 cost-scale 扫描，0.5 未被证明是其最优值。

每组配置主要来自一次启动内的多个窗口，未做多启动重复；步速与有效接受长度由 token 计数推导，并非 GPU profiler 直测。oneshot off 在本机验证有效，未与其他传输路径做完整对照，不能认定对所有硬件和负载都最优。详见 [NVFP4 复测局限](reports/performance-oneshot-off-20261013.md) 和 [共享方法](../../benchmark/README.md)。
