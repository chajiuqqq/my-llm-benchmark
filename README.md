# my-llm-benchmark

LLM 推理性能基准仓库：部署脚本、测试脚本、测试日志与汇总报告。

## 目录结构

| 目录 | 内容 |
|---|---|
| `benchmark/` | 只放公共测试脚本：`run.py` / `summarize.py` / `llm_decode_bench.py` / `test_workflow.py` |
| `deployment/` | 模型部署脚本：compose、deploy.sh、镜像补丁、Bento 迁移材料 |
| `logging/` | 测试日志与原始记录，命名 `模型-引擎-TP-PP` |
| `reports/` | 额外整理的测试报告（当前为空） |
| `site/` | 子仓库：`git@gitlab.pintechs.com:cgllm/ai-inference-performance-site.git` |

各记录专属的 bench / smoke / 分析脚本跟随记录放在 `logging/<记录>/` 下，
`benchmark/` 只保留跨记录复用的公共流程。

## logging 现有记录

| 记录目录 | 模型 | 引擎 | TP/PP | 主机 | 状态 |
|---|---|---|---|---|---|
| `deepseek-v4-flash-vllm-tp2-pp1` | DeepSeek-V4-Flash-0731 | vLLM | TP2/PP1（v1–v10，含 TP3/TP4 对照） | aiserver03 `10.10.80.30` | 归档 2026-10-11，v10 为最后记录配置 |
| `deepseek-v4-flash-vllm-tp2-pp1-bento-debug-20261125-26` | DeepSeek-V4-Flash-0731 | vLLM（Bento/LIL） | TP2/PP1 | aiserver03 `10.10.80.30` + `cg-prod/BentoDeployment/d-5` | 排障纪要 |
| `deepseek-v4-flash-vision-vllm-tp2-pp1` | DeepSeek-V4-Flash-Vision-Exp | vLLM | TP2/PP1（GPU0/1，8 槽） | aiserver03 `10.10.80.30` | v2，端口 48000 |
| `deepseek-v4-flash-vision-vllm-tp2-pp1-v1-gpu45` | DeepSeek-V4-Flash-Vision-Exp | vLLM | TP2/PP1（GPU4/5，4 槽） | aiserver03 `10.10.80.30` | v1，已停止 |
| `deepseek-v4.1-flash-vllm-tp8-pp1` | DeepSeek-V4.1-Flash（原始 checkpoint） | vLLM | TP8/PP1 | aiserver-test `100.91.163.25` | v6 为当前配置 |
| `deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1` | DeepSeek-V4.1-Flash-NVFP4 | vLLM | TP8/PP1 | aiserver-test `100.91.163.25` | 与上一条共用 8 卡，已停止 |
| `deepseek-v4.1-flash-vllm-tp6-pp1` | DeepSeek-V4.1-Flash | vLLM | TP6/PP1 | aiserver03 `10.10.80.30`（6 卡全占） | 2026-12-04 单轮 legacy 套件 |
| `deepseek-v4.1-flash-uncensored-fp8-vllm-tp8-pp1` | DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8 | vLLM | TP8/PP1 | aiserver-test02 `100.110.78.23` | 2026-11-11，性能数据来自 131072 上下文旧配置 |

所有记录的 PP 均为 1（启动日志 `pipeline_parallel_size=1`），DCP 均为 1。

## Benchmark 流程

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
`smoke.py`（功能 + 边界样例）。视觉模型另跑 `vision_input_test.py`。

### 4. 跑基准

```bash
# 先预览计划，不发请求、不写文件
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> --dry-run

# 完整矩阵（默认 5 轮）
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV>

# 快测：1 轮、较少并发
python3 benchmark/run.py benchmark/results/<new-run> --kv-budget <KV> \
  --rounds 1 --concurrency 1,4,8
```

测试矩阵（默认 5 轮；每个 decode 上下文单独启动工具，预热 15 秒，
各并发全就绪后测量 30 秒）：

| 项目 | 输入目标 | 并发 |
|---|---|---|
| 短提示 decode 基线 | 0 额外填充（实际约 91 tokens） | 1,2,4,8,16,32 |
| 长上下文 decode | 4K、32K、128K | 1,2,4,8,16,32 |
| 冷 prefill | 8K、32K（ISL/TTFT） | 1 |

固定口径：temperature=1、respect EOS、`max_tokens=8192`、exact `/tokenize`
校准、关闭硬件监控与 resume。

套件：`full`（默认，全部上下文 + prefill）、`legacy`（context=0 梯度 + prefill）、
`tuned`（额外保留 C1/C4/C8 与 C2/C16/C32 复测）。

### 5. 128K 上限

服务总上下文为 131072 时，原工具会跳过 `context + max_tokens > max_model_len`
的格子。流程默认用 `min(131072, limit - max_tokens - margin)`，128K 场景实际输入
**121856 tokens（119K）**。要严格 131072 输入需 `--strict-contexts` 并配合
`--model-context-limit`（如 262144），且必须与实际部署一致。

### 6. 产物与判定

每项保留原始 JSON + 完整日志；`manifest.json` 记录计划、命令、退出状态与客户端
SHA-256；`samples.csv` 存每轮指标；`summary.md` 按输入目标与并发汇总中位数。

- 任一轮无效则整格 **INVALID**，返回非零退出码，不会悄悄降低并发。
- 容量跳过、循环、错误、预热超时、并发不足的格子不生成中位数。
- 合计 TPS 用稳态窗口 `aggregate_tps`；单请求 TPS 用 `output_tps_per_user_avg`
  （不等于合计 TPS / C）；TPOT 排除 TTFT。
- 单独汇总已有目录：`python3 benchmark/summarize.py <记录目录>`。

### 7. 收尾

把结果目录归入 `logging/<模型-引擎-TP-PP>/`，清理 `__pycache__`，必要时在
`reports/` 写跨记录对比。

### 口径注意事项（来自历史报告的教训）

- 测试期间服务必须空闲，配置、时钟、驱动、功率上限保持一致。
- 跨日期、跨驱动、跨显存预算的对照不能归因给单一通信开关。
- 推测解码（DSpark/MTP）会影响输出吞吐，CSV 需同时保留 verifier steps/s、
  accepted length、有效并发与队列数据。
- 五轮中位数无法消除与执行顺序相关的时钟或服务漂移。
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
| 权重路径 | `/data2/DeepSeek-V4-Flash-0731`、`/data2/DeepSeek-V4.1-Flash` |
| 常用端口 | 48000（ds4-0731 / ds4-vision v2）、48001（NUMA1 TP4 对照）、48010（ds4-vision v1） |
| 备注 | GPU 常被其他服务占用（ComfyUI、bge-m3 嵌入等），压测前先确认目标卡空闲 |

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

## site 子仓库

站点源码在 `site/`，已作为 git submodule 接入，指向
`080f565`（`main`）。工作区保留了原有的未提交改动（`hardware.py`、
`model_matrix.py`、`.openai/` 及新增的 `public/evidence/*`）。发布前从
`public/` 复制到 `dist/`，再用 Sites 同步。

更新报告：

```bash
cd site
python3 -m pip install -r requirements.txt
python3 import_archive.py <deployments 归档目录>
python3 build.py
```
