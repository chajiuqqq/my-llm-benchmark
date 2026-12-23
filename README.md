# my-llm-benchmark

LLM 推理性能基准仓库：部署脚本、测试脚本、测试日志与汇总报告。

## 目录结构

| 目录 | 内容 |
|---|---|
| `benchmark/` | 只放公共测试脚本：`run.py` / `summarize.py` / `llm_decode_bench.py` / `test_workflow.py` |
| `deployment/` | 模型部署脚本：compose、deploy.sh、镜像补丁、Bento 迁移材料 |
| `logging/` | 测试日志与原始记录，命名 `显卡-模型-引擎-TP-PP`（显卡前缀如 `pro6000` / `pro5000` / `gb10`） |
| `reports/` | 跨记录对比、知识库实测摘录和历史日志汇总 |
| [`reference/`](reference/) | 同事、社区等提供的外部报告及附件，必须按 `author-model-topic-date/` 建立子目录，日期格式为 `YYYY-MM-DD`，例如 [`Leaf-qwen3.6-eval-2026-12-14/`](reference/Leaf-qwen3.6-eval-2026-12-14/) |
| `tools/site/` | 静态站构建脚本、发布清单与页面素材 |
| `site/` | 子仓库：`git@gitlab.pintechs.com:cgllm/ai-inference-performance-site.git` |

各记录专属的 bench / smoke / 分析脚本跟随记录放在 `logging/<记录>/` 下，
`benchmark/` 只保留跨记录复用的公共流程。

## logging 现有记录

| 记录目录 | 模型 | 引擎 | TP/PP | 主机 | 状态 |
|---|---|---|---|---|---|
| `pro6000-deepseek-v4-flash-vllm-tp2-pp1` | DeepSeek-V4-Flash-0731 | vLLM | TP2/PP1（v1–v10，含 TP3/TP4 对照） | aiserver03 `10.10.80.30` | 归档 2026-10-11，v10 为最后记录配置 |
| `pro6000-deepseek-v4-flash-vllm-tp2-pp1-bento-debug-20261125-26` | DeepSeek-V4-Flash-0731 | vLLM（Bento/LIL） | TP2/PP1 | aiserver03 `10.10.80.30` + `cg-prod/BentoDeployment/d-5` | 排障纪要 |
| `pro6000-deepseek-v4-flash-vision-vllm-tp2-pp1` | DeepSeek-V4-Flash-Vision-Exp | vLLM | TP2/PP1（GPU0/1，8 槽） | aiserver03 `10.10.80.30` | v2，端口 48000 |
| `pro6000-deepseek-v4-flash-vision-vllm-tp2-pp1-v1-gpu45` | DeepSeek-V4-Flash-Vision-Exp | vLLM | TP2/PP1（GPU4/5，4 槽） | aiserver03 `10.10.80.30` | v1，已停止 |
| `pro5000-deepseek-v4.1-flash-vllm-tp8-pp1` | DeepSeek-V4.1-Flash（原始 checkpoint） | vLLM | TP8/PP1 | aiserver-test `100.91.163.25` | v6 为当前配置 |
| `pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1` | DeepSeek-V4.1-Flash-NVFP4 | vLLM | TP8/PP1 | aiserver-test `100.91.163.25` | 与上一条共用 8 卡，已停止 |
| `pro6000-deepseek-v4.1-flash-vllm-tp6-pp1` | DeepSeek-V4.1-Flash | vLLM | TP6/PP1 | aiserver03 `10.10.80.30`（6 卡全占） | 2026-12-04 单轮 legacy 套件 |
| `pro6000-deepseek-v4.1-flash-vllm-tp4-pp1` | DeepSeek-V4.1-Flash | vLLM | TP4/PP1（GPU2/3/4/5，NUMA1） | aiserver03 `10.10.80.30` | 2026-12-05，full + peak |
| `pro6000-deepseek-v4.1-flash-nvfp4-vllm-tp4-pp1` | DeepSeek-V4.1-Flash-NVFP4 | vLLM | TP4/PP1 | aiserver03 `10.10.80.30` | 2026-12-05 可行性验证（含 Engram 变体） |
| `pro5000-deepseek-v4.1-flash-uncensored-fp8-vllm-tp8-pp1` | DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8 | vLLM | TP8/PP1 | aiserver-test02 `100.110.78.23` | 2026-11-11，性能数据来自 131072 上下文旧配置 |
| `pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1` | Qwen3.6-35B-A3B-NVFP4 | vLLM | TP1/PP1（GPU5） | aiserver03 `10.10.80.30` | 2026-12-06 full 矩阵 |
| `gb10-qwen3.6-35b-a3b-vllm-tp1-pp1` | Qwen3.6-35B-A3B（NVFP4-Fast + MTP2） | vLLM（NIM） | TP1/PP1 | aitopatom-ae7f `192.168.39.82` | 2026-11-18，见 `REPORT.md` |
| `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1` | Qwen3.6-35B-A3B-NVFP4（nv-community） | vLLM 0.34.0 | TP1/PP1（MTP3，关闭前缀缓存） | spark-189a `10.10.20.79` | 2026-12-07，full 5 轮 + peak 3 轮 |
| `pro6000-qwen4-35b-a3b-vllm-tp1-pp1` | Qwen4-35B-A3B（BF16 + NVFP4 KV） | vLLM（`vllm-openai:qwen4`） | TP1/PP1 | aiserver03 `10.10.80.30` | 2026-12-06 full（GPU5，MTP-7，前缀缓存开）；2026-12-08 full + peak（GPU1，MTP-3，前缀缓存关，`max_tokens=1024`） |
| `gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8` | Qwen4-35B-A3B-FP8 + DFlash2（Preston） | vLLM（固定 arm64 digest） | TP1/PP1 | spark-189a `10.10.20.79` | 2026-12-14 full（19/19 任务执行）；2026-12-15 peak（8K，C1–C64，3 轮） |

所有记录的 PP 均为 1（启动日志 `pipeline_parallel_size=1`），DCP 均为 1。

## Benchmark 流程

准确率、代码执行和桌面任务见[能力评测运行与接入方案](EVALUATION.md)，其中包含现有 GPQA 和 MMLU-Pro 入口。

以下流程根据已有测试报告与 `benchmark/README.md` 总结，完整口径以
`benchmark/README.md` 为准。

### 1. 部署服务

用 `deployment/` 下对应脚本起服务（compose 或 `docker run`）。启动时注意：

- 权重只读挂载，`--ulimit memlock=-1`，持久 `/cache` 卷复用编译缓存。
- 固定镜像 digest，`HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1` 禁止运行时下载。
- 集群环境 `RLIMIT_MEMLOCK` 默认只有 8 MiB，InstantTensor 加载会
  `io_uring_register_buffers failed`；改用 `LOAD_FORMAT=safetensors` 绕过。
- 启动到就绪可能很久：首次 B12X autotune + CUDA graph 捕获，8 卡 TP8 记录到
  约 43 分钟；DS4 TP2 约 13–28 分钟。

### 2. 记录关键参数

从**当次启动日志**取值，不要沿用历史值：

- `GPU KV cache size: N tokens` → `--kv-budget`（每次启动不同）。
- `/v1/models` 的 `max_model_len` → `--model-context-limit`。

### 3. 冒烟验证

`/health` 返回 200，再跑一条真实生成请求确认输出非空，然后执行
`run.py --mode smoke`：检查精确文本、算术和工具调用；视觉输入由随后的 Quick
Image 场景覆盖。冒烟失败会中止后续模式。

### 4. 跑基准

```bash
# 先预览计划，不发请求、不写文件
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> --dry-run

# 默认完整流程：smoke -> quick -> baseline（3 轮）
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV>

# 只跑 Quick：Prose / Code / Image + Agent，固定 C1
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> --mode quick

# 只跑 baseline（原 full 矩阵）
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> --mode baseline

# 只跑 peak（默认 8K 上下文）
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> --mode peak

# 默认流程末尾追加 peak
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> --include-peak

# 单轮、较少并发的 baseline
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> \
  --mode baseline --rounds 1 --concurrency 1,4,8
```

| 模式 | 用途 | 上下文 | 并发 | 轮次 |
|---|---|---|---|---|
| `smoke` | 服务、文本、算术、工具调用门禁 | 短文本 | C1 | 固定 1 轮 |
| `quick` | Prose / Code / Image 与 Agent 性能 | 短 prompt + 合成图片 | 固定 C1 | 默认 3 |
| `baseline` | 原 full 上下文矩阵 | 0 / 4K / 32K / 128K | `--concurrency`，默认 1,2,4,8,16,32 | 默认 3 |
| `peak` | 峰值并发扩展 | **默认 8K**，可显式覆盖 | `--concurrency` | 默认 3 |

**默认不执行 peak。** 只有显式指定 `--mode peak` 或在默认流程中加
`--include-peak` 才运行 peak。`--mode full` 是 `baseline` 的别名。

Quick 每轮 10 个任务：Prose / Code / Image 各跑 greedy 与 sampled，4 个 Agent
场景各做两轮工具调用对话。Agent 使用固定工具结果回填，不执行文件或 shell 操作；
Code 不运行 pytest，Image 只测视觉路径吞吐。

Baseline/Peak 的每个 HTTP 请求都会在第一条 user 消息中加入随机 nonce，并跳过共享
前缀 scout；汇总若观察到缓存命中会将 cell 标为无效。`--max-tokens` 默认 **512**，
exact `/tokenize` 校准、关闭硬件监控与 resume。独立冷 prefill 已取消，prefill 指标
从 Quick 和 baseline/peak 的实际请求中采集。

旧 `--suite` 仍兼容但已废弃：`full → baseline`，`legacy / tuned → peak`；指定后只跑
映射模式，不追加 smoke/quick。`--prefill-contexts` 与 `--prefill-duration` 会被忽略。

### 5. 上下文上限与 256K 要求

服务总上下文为 131072 时，原工具会跳过 `context + max_tokens > max_model_len`
的格子。流程默认用 `min(131072, limit - max_tokens - margin)`；默认
`max_tokens=512`、`context_margin=1024` 时，128K 场景实际输入 **129536 tokens**。
要严格 131072 输入需 `--strict-contexts` 并配合
`--model-context-limit`（如 262144），且必须与实际部署一致。

**基础测试的最高上下文要拉到 256K（模型支持时）。** 判定与执行规则：

- 先从 `/v1/models` 读 `max_model_len`。`max_model_len >= 262144` 视为支持 256K，
  基础测试必须包含 `256k` 场景；不足 262144 时不测 256K，并在记录中写明
  「服务上下文上限为 N，未测 256K」。
- `256k` 需要显式传 `--contexts`，默认套件不会自动加：

  ```bash
  python3 benchmark/run.py benchmark/results/<new-run> \
    --kv-budget <KV> --model-context-limit 262144 \
    --contexts 0,4k,32k,128k,256k
  ```

- `--model-context-limit` 必须与实际部署一致，它只描述服务、不修改服务。传错会让
  工具生成超限请求或静默降档。
- **未加 `--strict-contexts` 时超限会被静默压低**：`256k` 在 131072 服务上会被压成
  129536，与 `128k` 场景完全相同，等于白测一轮。核对 `manifest.json` 的 `contexts`
  确认实际输入目标，支持 256K 时应为 **260608 tokens**（262144 − 512 输出 − 1024
  校准余量）。
- 256K 场景受 KV 预算约束，超预算格子会由客户端标记为容量受限并按 INVALID 处理；
  不要为了跑通而降低并发或缩短输出。

### 6. 峰值吞吐与承载并发测试

除基础矩阵外，单独测一组**当前配置下的峰值吞吐量与可承载并发数**：找出吞吐不再
增长的拐点，以及单用户体验仍可接受的并发上限。

**做法**：peak 默认固定 **8K** 上下文（短提示可用 `--contexts 0`；长上下文可用
`--contexts 32k`），并发阶梯向上递增，
直到触发下列任一终止条件：

```bash
# 递增并发，定位拐点
python3 benchmark/run.py benchmark/results/<peak-run> \
  --kv-budget <KV> --model-context-limit <LIMIT> \
  --mode peak --contexts 0 --concurrency 1,2,4,8,16,32,48,64,96,128 \
  --rounds 3
```

**峰值判定**（满足任一条即认为已达到系统峰值）：

- **吞吐不再增加**：合计 TPS（`aggregate_tps`）相对上一个并发档位的增幅低于
  **5%**，即 `TPS(C_n) / TPS(C_{n-1}) - 1 < 5%`。
- **单用户 TPS 不达标**：单请求 TPS（`output_tps_per_user_avg`）**< 20 tok/s**。

**承载并发数**取峰值判定触发**之前**的最后一个有效档位，即同时满足
`TPS 增幅 >= 5%` 且 `单用户 TPS >= 20 tok/s` 的最高并发。

记录要求：

- 峰值档位与承载并发要写进记录 README，并说明触发的具体条件（吞吐停滞 / 单用户
  TPS 低于 20 / 两者同时）。
- 单用户 TPS 用 `output_tps_per_user_avg`，**不能**用 `aggregate_tps / C` 代替。
- 阶梯要覆盖到拐点之后至少一档，用于确认吞吐确实不再增长，而不是恰好停在平台期
  前沿。
- 触发 KV 预算上限、预热超时或并发不足的格子按 INVALID 处理，不能算作峰值档位；
  若因容量受限无法继续加并发，如实记录「受 KV 预算限制，最高实测并发为 N」。
- 建议 `--rounds 3` 取中位数，避免单轮抖动把平台期误判为拐点。

### 7. 产物与判定

每项保留原始 JSON + 完整日志；`manifest.json` 记录模式、计划、命令、退出状态与客户端
SHA-256；`samples.csv` 存 decode 与 Quick 逐格样本；`summary.md` 按输入目标与并发汇总
decode 中位数，并单列 Quick C1 表。Quick 是有限请求，不能与 30 秒稳态合计 TPS 直接横比。

- smoke 失败会中止后续模式；quick / baseline / peak 的单个任务无效时仍会执行其余计划任务，任一轮无效则整格 **INVALID**，最终返回非零退出码，不会悄悄降低并发。
- 容量跳过、循环、错误、预热超时、并发不足的格子不生成中位数。
- 合计 TPS 用稳态窗口 `aggregate_tps`；单请求 TPS 用 `output_tps_per_user_avg`
  （不等于合计 TPS / C）；TPOT 排除 TTFT。
- 单独汇总已有目录：`python3 benchmark/summarize.py <记录目录>`。

### 8. 收尾

把结果目录归入 `logging/<显卡-模型-引擎-TP-PP>/`，清理 `__pycache__`，必要时在
`reports/` 写跨记录对比。

### 口径注意事项（来自历史报告的教训）

- 测试期间服务必须空闲，配置、时钟、驱动、功率上限保持一致。
- 跨日期、跨驱动、跨显存预算的对照不能归因给单一通信开关。
- 推测解码（DSpark/MTP）会影响输出吞吐，CSV 需同时保留 verifier steps/s、
  accepted length、有效并发与队列数据。
- 三轮中位数无法消除与执行顺序相关的时钟或服务漂移。
- 完整默认矩阵仅 decode 计量约 60 分钟，加预热与长输入 prefill 更久。

## GPU 服务器连接信息

### aiserver03 — 6 × RTX PRO 6000 Blackwell Server Edition 96GB

| 项 | 值 |
|---|---|
| SSH | `ssh pindev@10.10.80.30` |
| 主机名 | `aiserver03`（单节点 k3s，节点 IP `10.10.80.30`） |
| GPU | 6 × NVIDIA RTX PRO 6000 Blackwell Server Edition（96GB，SM120，PCIe 无 NVLink） |
| CPU / 内存 | 64 核，约 1.5 TiB |
| 驱动 | 580.178.04 |
| 磁盘 | `/data` 1.8T（剩 296G）、`/data2` 3.5T（剩 82G，98% 已用）、`/` 2.6T（剩 1.1T） |
| 常用端口 | 48000（ds4-0731 / ds4-vision v2）、48001（NUMA1 TP4 对照）、48010（ds4-vision v1） |
| 备注 | GPU 常被其他服务占用（ComfyUI、bge-m3 嵌入等），压测前先确认目标卡空闲 |

#### 模型权重路径

LLM 推理用权重（`config.json` 存在，可直接起服务）：

| 路径 | 大小 | 来源仓库 |
|---|---|---|
| `/data2/DeepSeek-V4.1-Flash-NVFP4` | 400G | `nv-community/DeepSeek-V4.1-Flash-NVFP4` |
| `/data2/DeepSeek-V4.1-Flash` | 476G | `deepseek-ai/DeepSeek-V4.1-Flash` |
| `/data2/DeepSeek-V4-Flash-0731-NVFP4` | 164G | `nv-community/DeepSeek-V4-Flash-0731-NVFP4` |
| `/data2/DeepSeek-V4-Flash-0731` | 156G | `deepseek-ai/DeepSeek-V4-Flash-0731` |
| `/data2/DeepSeek-V4-Flash-Vision-Exp` | 157G | `deepseek-ai/DeepSeek-V4-Flash-Vision-Exp` |
| `/data2/Qwen3.8-27B` | 52G | `Qwen/Qwen3.8-27B` |
| `/data2/Qwen3.8-27B-NVFP4-QAD` | 19G | `nv-community/Qwen3.8-27B-NVFP4-QAD` |
| `/data2/Qwen3.8-27B-Uncensored-FP8` | 29G | `orcarouter/Qwen3.8-27B-Uncensored-FP8` |
| `/data2/Qwen3.6-35B-A3B-NVFP4` | 22G | `nv-community/Qwen3.6-35B-A3B-NVFP4` |
| `/data2/Qwen3.6-27B-NVFP4` | 21G | `nvidia/Qwen3.6-27B-NVFP4` |
| `/data2/Qwen3.5-397B-A17B-NVFP4` | 234G | `nvidia/Qwen3.5-397B-A17B-NVFP4` |
| `/data2/MiMo-V2.5-0703-NVFP4` | 171G | `mitomtuna/MiMo-V2.5-0703-NVFP4` |
| `/data2/lukealonso-MiMo-V2.5-NVFP4` | 171G | `lukealonso/MiMo-V2.5-NVFP4` |
| `/data2/mimo-dflash` | 2.8G | `XiaomiMiMo/MiMo-V2.5-DFlash` |
| `/data/Qwen4-35B-A3B` | 106G | `Qwen/Qwen4-35B-A3B` |
| `/data/Qwen4-35B-A3B-FP8` | 56G | `Qwen/Qwen4-35B-A3B-FP8` |
| `/data/Qwen3.6-35B-A3B` | 67G | `Qwen/Qwen3.6-35B-A3B` |
| `/data/DeepSeek-V4-Flash` | 149G | `deepseek-ai/DeepSeek-V4-Flash` |
| `/data/MiniMax-M2.7` | 215G | `MiniMaxAI/MiniMax-M2.7` |
| `/data/gemma4-31B` | 59G | 未记录 |
| `/data/Qwen3.5-0.8B` | 1.7G | `Qwen/Qwen3.5-0.8B` |
| `/data2/Qwen3-Embedding-4B` | 7.6G | `Qwen/Qwen3-Embedding-4B` |
| `/data2/Qwen3-Reranker-4B-seq-cls` | 7.6G | `tomaarsen/Qwen3-Reranker-4B-seq-cls` |
| `/data2/bge-m3` | 4.3G | `BAAI/bge-m3` |
| `/data2/bge-reranker-v2-m3` | 2.2G | `BAAI/bge-reranker-v2-m3` |

非 LLM 推理资产（图像/视频/量化中间产物，无 `config.json`，不要当权重挂载）：

| 路径 | 大小 | 来源仓库 |
|---|---|---|
| `/data2/Qwen3.8-27B-Uncensored-GGUF` | 216G | `JonathanColetti/Qwen3.8-27B-Uncensored-GGUF` |
| `/data2/Qwen-Image-2.1` | 114G | `Comfy-Org/Qwen-Image-2.1` |
| `/data2/Minimax-H3` | 44G | `Abiray/Minimax-H3-nvfp4-INT4-INT8-Convrot` |
| `/data2/Wan_2.2_ComfyUI_Repackaged` | 36G | `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` |
| `/data2/frame_interpolation` | 22M | `Comfy-Org/frame_interpolation` |
| `/data2/Qwen3.6-40B-Claude-4.6-Opus-Deckard-Heretic-Uncensored-Thinking-NEO-CODE-Di-IMatrix-MAX-GGUF` | 40G | `DavidAU/Qwen3.6-40B-...` |

`/data2/comfyui-models`（254G）、`/data2/wLiu`（20G）、`/data2/repack-bundle`（46G）、
`/data/bundle`（46G）、`/data/images`（70G）、`/data/models`（619G）不是模型权重目录，
压测前不要误挂。`/data/models` 是 bundle 预置模型叠加层（8 个预置模型，合计约 664.6GB，
均为真实目录而非软链接），其 `README.md` 描述的软链接方案并未在本机采用，详见该目录下的
`README.md` 与 `models.yaml`。

#### 权重来源与校验说明

- 来源仓库取自各目录 `.hfd/repo_metadata.json`；本机新下载的 5 个 NVFP4/Qwen4 目录
  没有 `.hfd`，来源以本仓库记录为准。
- ModelScope 上**没有 `nvidia/` 命名空间**，对应的 NVFP4 权重实际在 `nv-community/` 下。
  已逐文件比对 sha256：权重文件与 NVIDIA 官方仓库（经 hf-mirror）完全一致，仅
  `.gitattributes` / `LICENSE` 等文本文件不同。
- 机器上共 4 块 NVMe，全部已分配给 LVM，**没有空闲盘也没有未分配 extent**；
  `sda`–`sdd` 是 0 字节的 AMI Virtual HDisk 占位。如需扩容要 sudo 查 RAID/BMC。
- `/data2` 已用 98%，再放模型前先确认容量；新的大模型建议放 `/data`。
- `Qwen4-35B-A3B` / `Qwen4-35B-A3B-FP8` 均从 ModelScope `Qwen/` 命名空间下载
  （2026-12-06/07），目录无 `.hfd`，已逐文件比对 ModelScope 清单的文件数与大小。

### aiserver-test — 8 × RTX PRO 5000 72GB

| 项 | 值 |
|---|---|
| SSH | `ssh devv@100.91.163.25`（Tailscale，节点名 `aiserver-test`） |
| GPU | 8 × NVIDIA RTX PRO 5000 72GB（Blackwell，capability 12.0，300 W 上限） |
| CPU / 内存 | 2 × Intel Xeon 6515P，2 NUMA（GPU 0–3 / 4–7），约 1 TiB RAM |
| 驱动 | 595.99.02（`nvidia-smi` 报 CUDA 13.2） |
| 拓扑 | GPU0–3 与 GPU4–7 各自 NODE，跨组 SYS（跨 UPI） |
| 远端目录 | `/home/devv/ds41-flash-tp8`、`/home/devv/ds41-flash-nvfp4-tp8` |
| API | `http://100.91.163.25:8000/v1` |

### aiserver-test02 — 8 × RTX PRO 5000 72GB

| 项 | 值 |
|---|---|
| SSH | `ssh devv@100.110.78.23`（Tailscale，节点名 `aiserver-test02`） |
| 备用地址 | `10.10.43.130:22`（记录时在 SSH 密钥交换前断开，未完成认证） |
| 硬件 | 8 × RTX PRO 5000 72GB，双路 Xeon 6515P，1 TiB RAM，驱动 595.99.02 |
| 远端目录 | `/home/devv/ds41-uncensored-tp8`，缓存 `/data/ds41-uncensored-tp8/cache` |
| API | `http://100.110.78.23:8000/v1`，模型 `DeepSeek-V4.1-Flash-UNCENSORED` |
| 状态 | Tailscale 显示 offline（最后在线约 18 天前） |

### aiserver01 — 跨机 PP 实验用

| 项 | 值 |
|---|---|
| SSH | `ssh pindev@10.10.80.28` |
| 主机名 | `aiserver01` |
| 用途 | 与 aiserver03 组成 Ray 集群做 TP1/PP2 跨机实验（各用物理 GPU0） |
| 网络 | 两机 1000Mb/s 全双工、MTU 1500、NCCL Socket，单 TCP 流实测约 0.30 Gbps |

### 其他相关主机

| 主机 | SSH | 说明 |
|---|---|---|
| aiserver02 | `ssh pindev@10.10.80.29` | 评测结果同步来源；rsync 需 `-i ~/.ssh/test_server` |
| GB10 测试机 | `ssh pindev@192.168.39.82`（`aitopatom-ae7f`） | GIGABYTE AI TOP ATOM，1 × GB10，128GB 统一内存，驱动 580.178.04 |
| spark189a | `ssh spark189a`（`devv@10.10.20.79`） | NVIDIA DGX Spark（GB10），权重在 `/home/devv/models/`；**必须走 VPN**，mihomo 将 `10.0.0.0/8` 判 DIRECT 会掐断连接 |
| spark-b4fd | `ssh spark-b4fd`（`devv@10.10.20.56`） | NVIDIA DGX Spark（GB10），与 spark-189a 组成双机 k3s 集群；权重在 `/opt/models/`；同样是 `devv@10.10.20.x`，**必须走 VPN** |
| 16 卡 Turin 平台 | `ssh root@10.229.14.14` | 16 × RTX PRO 6000 Blackwell；DS4-Pro TP16、Kimi K2.6 辅助机 |

### 本机 SSH 配置

`~/.ssh/config` 已登记 `test-server`（`10.10.50.29`，用户 `pindev`，
`IdentityFile ~/.ssh/test_server`）。其余 GPU 主机直接用
`ssh <user>@<ip>`，密钥为默认 `~/.ssh/id_ed25519`。结果同步示例：

```bash
rsync -avz -e "ssh -i ~/.ssh/test_server" \
  pindev@10.10.80.29:/home/pindev/Work/genai-perf/results/* \
  <本地目标目录>
```

#### spark189a 权重

权重统一放 `/home/devv/models/`，来源均为 ModelScope：

| 路径 | 大小 | 来源仓库 |
|---|---|---|
| `/home/devv/models/Qwen3.6-35B-A3B-NVFP4` | 22G | `nv-community/Qwen3.6-35B-A3B-NVFP4` |
| `/home/devv/models/Qwen4-35B-A3B` | 106G | `Qwen/Qwen4-35B-A3B` |
| `/home/devv/models/Qwen4-35B-A3B-FP8` | 56G | `Qwen/Qwen4-35B-A3B-FP8` |
| `/home/devv/models/Qwen4-35B-A3B-Dflash2` | 0.8G | `RadixArk/Qwen4-35B-A3B-Dflash2`（经 hf-mirror 拉取固定 revision） |

## 双机 Spark 集群配置（k3s + LWS）

两台 NVIDIA DGX Spark 组成单集群，用于双机分布式推理测试。原始部署材料在
`/home/dev/my/spark-compose/docs/`，本节按本仓库口径维护其中与测试相关的集群配置；
本仓库内的清单副本在 [`deployment/spark-lws/`](deployment/spark-lws/)。

### 节点

| 项 | spark-b4fd | spark-189a |
|---|---|---|
| k3s 角色 | control-plane | worker |
| 管理网 IP（SSH / kubelet） | `10.10.20.56` | `10.10.20.79` |
| RoCE 口 0 `enp1s0f0np0` | `10.100.32.1/24` | `10.100.32.2/24` |
| RoCE 口 1 `enP2p1s0f0np0` | `10.100.33.1/24` | `10.100.33.2/24` |
| GPU | 1 × NVIDIA GB10 | 1 × NVIDIA GB10 |
| 驱动 | `580.178.04` | `580.196.07` |
| CPU / 内存 | 20 核 / 121.69 GiB 统一内存 | 20 核 / 121.69 GiB 统一内存 |
| 系统 / 内核 | Ubuntu 24.04.5 LTS / `7.0.0-1025-nvidia` | Ubuntu 24.04.5 LTS / `7.0.0-1025-nvidia` |
| k3s | `v1.37.3+k3s1` | `v1.37.3+k3s1` |

- **两台节点的驱动版本不同**（`580.178.04` vs `580.196.07`）。跨节点的双机数据不能
  归因给单一变量，对比单机记录时必须写明这一点。
- GB10 是统一内存 SoC，`nvidia-smi` 的 `memory.total` / `memory.used` 返回 N/A，
  显存采样要同时记 `free -g`。
- 管理网走 Wi-Fi（`wlP9s9`），**必须走 VPN**：mihomo 将 `10.0.0.0/8` 判 DIRECT 会掐断连接。
  节点间数据面只走两张 RoCE 口。

### 常驻组件

| 组件 | 版本与镜像 | 状态 | 作用 |
|---|---|---|---|
| NVIDIA Device Plugin | `nvcr.io/nvidia/k8s-device-plugin:v0.18.0` | DaemonSet 2/2 | 每节点上报 1 个 `nvidia.com/gpu`，Pod 用 `runtimeClassName: nvidia` |
| RDMA Shared Device Plugin | `ghcr.io/mellanox/k8s-rdma-shared-dev-plugin:v1.5.3` | DaemonSet 2/2 | 每节点各暴露 1 个 `rdma/roce_gdr` 和 `rdma/roce_rail1` |
| LeaderWorkerSet | `registry.k8s.io/lws/lws:v1.1.0` | Deployment 2/2（`lws-system`） | 管理推理 Pod 组，CRD 已注册 |

- 清单副本：[`cluster-nvidia-device-plugin.yaml`](deployment/spark-lws/cluster-nvidia-device-plugin.yaml)、
  [`cluster-rdma-device-plugin.yaml`](deployment/spark-lws/cluster-rdma-device-plugin.yaml)。
- LWS 控制器安装清单（3 MB，上游 `manifests.yaml` 原样归档）**未复制进本仓库**，
  按上游发布地址取用，SHA-256 为
  `653b67cc3f5bf7ba79824cf5b19dbb614bb257cd6363556302767ae1513aa638`。
- RDMA 资源名由 ConfigMap `kube-system/rdma-devices` 定义，两口各 `rdmaHcaMax: 1`：
  `enp1s0f0np0` → `roce_gdr`，`enP2p1s0f0np0` → `roce_rail1`。
- 每节点可调度资源：`nvidia.com/gpu` 1、`rdma/roce_gdr` 1、`rdma/roce_rail1` 1、
  `cpu` 20、内存约 121.7 GiB。
- 推理工作负载的 namespace 是 `spark-inference`。

### 双口 RoCE 与 NCCL

以下取值来自 `spark-compose` 的实测记录（`docs/spark-lws.md`、`docs/tests/RoCE-check.md`），
本仓库的 LWS 清单逐字保留了这组配置。

| 变量 | 值 | 作用 |
|---|---|---|
| `NCCL_NET` / `NCCL_IB_DISABLE` | `IB` / `0` | 数据传输走 IB 后端 |
| `NCCL_IB_HCA` | `=rocep1s0f0:1,roceP2p1s0f0:1` | 前导等号精确匹配两张 HCA 的 1 号端口 |
| `NCCL_IB_GID_INDEX` | `3` | 两口均对应 RoCE v2 |
| `NCCL_CROSS_NIC` | `0` | 两端按对应网口通信 |
| `NCCL_IB_MERGE_NICS` | `1` | 允许自动合并双口，不设 `NCCL_NET_FORCE_MERGE` |
| `NCCL_SOCKET_IFNAME` / `GLOO_SOCKET_IFNAME` | `=enp1s0f0np0` / `enp1s0f0np0` | 引导连接与 Gloo 走口 0，避开管理网 |

- 推理 Pod 必须保留 `IPC_LOCK` capability：去掉后锁页上限只有 8 MiB，
  256 MiB AllReduce 在 `ibv_reg_mr_iova2` 注册内存时失败。加大 `/dev/shm` 不能替代。
- 双口对照实验（256 MiB FP32 AllReduce，每组 3 轮取中位数）：单口约 9.9 GB/s，
  双口自动选择 **17.876 GB/s**（发送占比约各半），强制合并不带来额外收益。
  该结论只验证了 NCCL RoCE 双口传输，**不能直接推算推理吞吐，也不能判定 PP2 与 TP2 孰优**。

### 推理工作负载（LWS）

[`vllm-lws.yaml`](deployment/spark-lws/vllm-lws.yaml) 是双机推理清单，与
`spark-compose` 的原件相比只改了 vLLM 运行参数，RoCE / NCCL / RDMA / 安全上下文逐字保留。

| 项 | 取值 |
|---|---|
| 模型 | `Qwen3.6-35B-A3B-NVFP4`（`nv-community`，ModelScope） |
| 权重路径 | Leader `/opt/models/Qwen3.6-35B-A3B-NVFP4`；Worker `/home/devv/models/Qwen3.6-35B-A3B-NVFP4`；两端 hostPath 只读挂到 `/model` |
| 镜像 | `vllm/vllm-openai:latest`，`imagePullPolicy: Never`（两端 containerd 已离线导入） |
| 并行 | `PARALLEL_MODE=pp2` → TP1 / PP2；改 `tp2` 两端同时切 TP2 / PP1 |
| 进程模型 | `--distributed-executor-backend mp`，`--nnodes 2`，master `10.100.32.1:29501` |
| API | 仅 Leader：`--host 127.0.0.1 --port 18000`；Worker `--headless` |
| 上下文与槽位 | `--max-model-len 8192`、`--max-num-batched-tokens 8192`、`--max-num-seqs 2` |
| 显存与缓存 | `--gpu-memory-utilization 0.55`、`--no-enable-prefix-caching`、`--enforce-eager` |
| 工具调用 | `--enable-auto-tool-choice --tool-call-parser qwen3_xml` |
| 离线 | `HF_HUB_OFFLINE=1` |

- **API 只监听 Leader 的 `127.0.0.1:18000`**，外部机器无法直连；基准客户端要么在
  Leader 本机跑，要么先做端口转发。记录脚本的做法是把客户端放到 Leader 回环上跑，
  避免 VPN 抖动影响计时。
- Leader 与 Worker 的宿主机权重目录不同，容器内统一挂成 `/model`。
- `qwen3_xml` 解析的 `<tool_call>` / `<function=` / `<parameter=` 标签与该 checkpoint 的
  `chat_template.jinja` 逐字节一致；镜像 vLLM 0.34.0 中 `qwen3_xml` 与 `qwen3_coder`
  是同一实现 `Qwen3EngineToolParser`。**不带这两个开关时，任何带 `tools` 的请求都会返回
  HTTP 400**（`"auto" tool choice requires --enable-auto-tool-choice and --tool-call-parser`）。
- 镜像**未按 digest 固定**：containerd 里的清单摘要与 Docker repo digest 不是同一个值，
  离线环境按 repo digest 引用可能解析不到镜像。实际 imageID 由记录脚本从 Pod status 取证。

### 部署与重建

```bash
# 在能 SSH 到 spark-b4fd 的机器上执行；kubectl 走 Leader 的 kubeconfig
ssh spark-b4fd 'export KUBECONFIG=$HOME/.kube/config; kubectl apply -f -' \
  < deployment/spark-lws/vllm-lws.yaml

# 确认两个 Pod 就绪、零重启
ssh spark-b4fd 'export KUBECONFIG=$HOME/.kube/config;
  kubectl -n spark-inference get pods -o wide'
```

- 改 Pod template 会让 LWS 重建整组（`restartPolicy: RecreateGroupOnPodRestart`），
  Leader 与 Worker 都会重启，**服务会中断数分钟**；重建后 KV 预算与启动参数需重新取证。
- `kubectl` 每次调用都会向 stderr 写 `open /etc/rancher/k3s/config.yaml: permission denied`，
  解析 JSON/YAML 时必须把 stderr 单独丢掉，否则会把警告当成内容。
- 从 Leader 无法免密 SSH 到 Worker（`devv@10.10.20.79`），两台节点的显存采样要分别发起。

## site 子仓库

`site/public/` 保存编译好的 HTML。GitLab Pages 直接发布该目录。
历史测试来源包括 [Kimi 等五模型 NVFP4 横测](reports/knowledge-benchmarks/model-screening.md)、
[四模型归档日志汇总](reports/test-archive/README.md) 和
[Qwen3.6 GB10 实测](logging/gb10-qwen3.6-35b-a3b-vllm-tp1-pp1/REPORT.md)。
在主仓库根目录重建站点：

```bash
python3 -m pip install -r tools/site/requirements.txt
python3 tools/site/build.py
```
