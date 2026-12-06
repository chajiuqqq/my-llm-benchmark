# DeepSeek-V4-Flash-Vision-Exp：TP2 部署（GPU4/5）与冒烟/Benchmark 记录

> **本目录是 v1（GPU4/5、端口 48010、4 个解码槽），已停止。**
> 后续配置见 [v2：GPU0/1、端口 48000、8 槽、输出上限 16k](../ds4-vision-tp2-01-48000/README.md)。
> 目录名里的主机与端口保持不变，便于和实际记录对应。

2026-11-03 在 `pindev@10.10.80.30`（aiserver03）上以仓库 `ds4-vision` profile
（见 [models/deepseek-v4-flash-vision.md](../../models/deepseek-v4-flash-vision.md)）
部署多模态 `DeepSeek-V4-Flash-Vision-Exp`，TP2 / DCP1 / DSpark K3，独占 GPU4/5，
API `http://10.10.80.30:48010`。

## 结论

- **仓库有成熟的 TP2 方案**：`ds4-vision` profile（B12X attention/MoE、FP8 KV、
  prefix caching、chunked prefill、DSpark K3）。本地权重下载 revision
  `6821d6ad3681a4b137b066b76094fa82ebd0a380` 与 profile 固定 revision 一致；
  镜像 `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1…`（本机已有）。
- **部署可行**：GPU4/5 空余显存充足，首次启动（含 B12X JIT 编译 + CUDA graph
  捕获）约 **16 分钟**就绪；GPUK cache 814,460 tokens，max_model_len 自动降为
  **814,336**（1M 上下文太重，KV 预算只有 6.1 GiB）。
- **冒烟通过 4/4**：文本三道 + 视觉图例（胡萝卜照片 → “图片里主要是一堆胡萝卜。”）。
- **Benchmark（快测单轮，1,2,4 并发）全部 12 格有效**：ctx=0 合计
  C1/C2/C4 = **175.2 / 266.1 / 323.3 tok/s**；4K/32K/128K（完整 131072 输入）
  C1 均约 178–182 tok/s；DSpark K3 推测接受长度约 2.2；冷 prefill
  8K/32K = 6,959 / 8,787 tok/s。并发顶格取 C4（profile 只开 4 个解码槽）。

## 配置

Profile/启动参数来自 `ds4-vision` 文档，覆盖项与 `ds4-0731` 部署脚本同构
（`--model /model` 本地权重、显存/GPU/端口覆盖）。与 profile 默认的差异：

- GPU 集 **4,5**（文档示例 0,1；主机 0/1 属于 ds4-0731，测试机上是仅有的
  两张几乎空闲卡；GPU4 上另有 bge-m3 嵌入服务占用约 2.5G）。
- `GPU_MEMORY_UTILIZATION=0.95`（profile 默认 0.975，为同卡 bge-m3 留余量）。
- `PORT=48010`；`MAX_NUM_SEQS=4`（profile 默认，保留）；`MAX_MODEL_LEN=-1`（auto）。
- `--restart no`：测试部署，主机关机后不自动拉起，避免影响其他服务；
  需要常驻时改 `--restart unless-stopped` 和持久卷（见下）。

`config.json` 为机器可读配置摘要；完整启动日志在 `evidence/startup.log`。

## GPU4/5、bge-m3 与其他 GPU 服务

测试全程只使用 GPU4/5。GPU4 原本有 `bge-m3` 嵌入服务（约 2.5G 占用）与
GPU5 完全空闲。部署后 GPU4 空余从 ~95G 降到 ~2G 余量、GPU5 约 3.5G 余量；
bge-m3 保持在线（其内存为启动时预留，不随请求增长）。GPU0/1（ds4-0731）、
GPU2（qwen3-8b，非本部署）、GPU3（qwen3.8-27b）未受干扰。

## 启动要点

- B12X 每个模型 profile 的 JIT 缓存独立（`ds4-vision-c0a4ec…`），首次启动全量
  编译/autotune（数百个 kernel，本次约 1.5–3 分钟），随后 CUDA graph 捕获，
  合计 init 引擎 **864.7s** 就绪。
- `max_model_len=-1`（auto）在显存 profiling 后把 1,048,576 降到 **814,336**：
  KV 只有 6.1 GiB，单请求 814K 上下文时最大并发为 1；这是显存配置的结果，
  不是 profile 缺陷。要更大上下文需提高 util 或减少 KV 占用。
- `FULL_AND_PIECEWISE` 在运行期降级为 `FULL_DECODE_ONLY`（与 ds4-0731 记录一致）。
- 顶层可选 `triton_kernels` / `mxfp4` / `vllm._deepselect_C` 导入告警与
  b12x 编译期的 `shm_broadcast` 提示均为已知噪音，不影响 B12X 路径。

## Smoke（冒烟）

```bash
python3 smoke.py --host http://10.10.80.30:48010 \
  --model DeepSeek-V4-Flash-Vision-Exp --image assets/carrots.jpeg
```

一次通过：capital=巴黎、arithmetic=391、instruction=100°C、vision=“一堆胡萝卜”。

### 图片输入专项（vision_input_test.py，4/4 通过）

用模型自带的批次示例图（胡萝卜 / 玉米）做命名、细节与计数提问，全部
`finish=stop` 且回答连贯：

| 图片 | 提问 | 关键识别 | 图片 token |
|---|---|---:|---:|
| carrots.jpeg | 主要是什么 | 一堆胡萝卜 | 312 |
| corn.jpeg | 主要是什么 | 玉米（一根剥开露出黄色粒） | 108 |
| carrots.jpeg | 物品/颜色/数量 | 4 根，橙色+绿色茎叶，白色背景 | 312 |
| corn.jpeg | 有几根/颜色 | 3 根，黄色粒+绿色苞叶 | 108 |

注意：该模型默认 `thinking=true / reasoning_effort=high`，细节类提问推理
较长，`max_tokens` 至少要 1024–2048，否则会因截断返回空 `content`（首轮
512 就触发了截断）。原始响应在 `results/vision-input-20261103.json`。

## Benchmark

沿用共享 [deployments/benchmark/](../../deployments/benchmark/README.md) 流程：
镜像内 `llm_decode_bench.py` v0.7.9（本机由 ds41 主机拷贝到
`/home/pindev/bench-client` 并 bind 到容器 `/opt/lil/bench`），15s 预热、30s
测量、temperature=1、respect EOS、max_tokens=8192，KV budget 用本次启动日志的
实际值 **814,460**，模型上下文上限 **814,336**，一轮快测。

并发上限取 **1,2,4**：`ds4-vision` profile 的 `MAX_NUM_SEQS=4` 只有 4 个解码
槽位，跑 C8 时服务端 running_reqs 永远到不了 8，warmup 会空等 600s 后判
INVALID（参考 KK vision 表也以 C4 为聚合顶）。

**结果（单轮，合计输出 tok/s；全部 12 格 + 2 个 prefill 格均有效）：**

| 上下文 | C1 | C2 | C4 |
|---:|---:|---:|---:|
| 0（约 144 tokens） | 175.2 | 266.1 | 323.3 |
| 4K | 181.8 | 264.8 | 310.7 |
| 32K | 180.2 | 258.4 | 328.3 |
| 128K（完整 131072 输入） | 177.9 | 250.0 | 319.6 |

- TPOT（排除 TTFT）：ctx=0 的 C1/C2/C4 = 5.74 / 7.60 / 12.61 ms；各上下文 C1
  都在 5.5–5.7 ms 附近，128K 仅略升到 5.69 ms。
- TTFT（ctx=0）：C1/C2/C4 = 0.36 / 0.46 / 1.14 s。
- DSpark K3 推测接受长度：约 2.18–2.25（三个位置的接受率约 0.66/0.35/0.14）。
- 冷 prefill（client）：8K=6,959 tok/s（TTFT 1.18s），32K=8,787 tok/s（TTFT 3.73s）。
- 与 KK 参考（2×96GB，C1=193.9/TPOT 6.0ms）量级一致；本机为 util 0.95、
  与 bge-m3 同卡共享的 Server Edition，且为单轮快测，不做逐项直接对比。

原始 JSON、manifest、逐 cell 日志与 `summary.md`/`samples.csv` 在
`results/quick-20261103/`。

## 运维

```bash
# 部署（在 30 上）
bash /home/pindev/ds4-vision-tp2-45-48010/deploy.sh
# 状态/日志
docker logs -f ds4-vision-tp2-45-20261103
curl -fsS http://127.0.0.1:48010/health
# 停止（测试完按需）
docker stop ds4-vision-tp2-45-20261103
# 需要常驻时改为除非手动停止，并保留运行时卷:
#   deploy.sh 里 --restart no -> unless-stopped
#   VOLUME=ds4-vision-tp2-45-runtime 已持久，重启不重复编译
```

## 目录结构

```text
.
├── README.md              # 本文
├── config.json            # 机器可读配置摘要
├── deploy.sh              # 部署脚本（GPU4/5、端口 48010）
├── smoke.py               # 文本 + 视觉冒烟
├── vision_input_test.py   # 图片输入专项测试（4/4）
├── bench.sh               # 共享 benchmark 入口包装
├── assets/                # 视觉冒烟样例图（模型自带示例）
├── evidence/startup.log   # 本次启动日志
├── results/               # benchmark 原始 JSON / 汇总 + 图片输入原始响应
└── bench-client/          # 拷贝的 llm_decode_bench.py（不入库，见 .gitignore）
```

脚本已同步到 30 上 `/home/pindev/ds4-vision-tp2-45-48010/`，与仓库一致。
