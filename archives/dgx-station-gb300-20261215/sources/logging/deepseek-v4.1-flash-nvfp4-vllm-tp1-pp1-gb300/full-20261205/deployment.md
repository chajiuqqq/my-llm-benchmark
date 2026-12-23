# 部署记录：DeepSeek-V4.1-Flash-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / full-20261205

本轮按 vLLM recipe `dgx_station_gb300` 配置（TP1 + UVA offload）在本机单卡 GB300
上完成 full 套件测试。30 个 job、150 行样本**全部 ok**，无 INVALID、无 KV 预算跳过、无缺失。

## 时间

| 项 | 值 | 证据 |
|---|---|---|
| 测试开始时间 | 2026-12-05T14:19:00+08:00（脚本起跑） | `results/manifest.json` `created_utc=20261205T061900Z` |
| 测试结束时间 | 2026-12-05T16:17:28+08:00（全部轮次跑完） | `deployment.json`、脚本 trap 收尾 |
| 服务启动时刻 | 2026-12-05T14:01+08:00 | `evidence/server.log` |
| 服务就绪时刻 | 2026-12-05T14:17:02+08:00 | `evidence/server.log` |
| 启动到就绪 | 约 16 分钟（399.52 GiB 权重走 UVA 加载；`init engine` 157.15 s） | 同上 |

## 部署方式

| 项 | 值 |
|---|---|
| 方式 | `docker run`，`--network host` |
| 容器名 | `ds41-flash-nvfp4-gb300-tp1` |
| 镜像 | `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram` |
| 基础镜像 | `docker.1ms.run/vllm/vllm-openai:latest`，digest `sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1`（国内源，arm64） |
| 镜像补丁 | vllm-project/vllm#61530（MXFP4 Engram 表），材料见 `deployment/ds41-flash-nvfp4-gb300-tp1-overlays/` |
| 端口 | 8000 |
| 启动脚本 | `deployment/ds41-flash-nvfp4-gb300-tp1-start.sh` |

**为什么需要补丁镜像**：本地 checkpoint 是 NVIDIA 10/14 更新版，Engram 查找表存为
MXFP4（`engram_embed_quant=mxfp4`，每行 128 字节 + UE8M0 scale），而
`vllm/vllm-openai:latest`（vLLM 0.34.0）只支持 FP8 布局（每行 256 字节），加载时报
`AssertionError: engram shard (384006168, 128) does not fit param (384006168, 256)`。
该支持在 PR #61530（2026-11-11 合入 main）加入，尚未进入 0.34.0；国内源的
nightly arm64 镜像拉取不可用，因此按该 PR 制作补丁镜像。补丁只改
`vllm/models/deepseek_v41/common/engram.py` 一个文件。

## 主机与硬件

| 项 | 值 |
|---|---|
| 主机名 | `gb3admin`（aarch64，Ubuntu 24.04.4） |
| 卡型 / 卡数 | 1 × NVIDIA GB300，256703 MiB |
| 驱动 | 595.58.03（CUDA 13.2） |
| NVLink | 无（单卡，`nvidia-smi topo -m` 无 `NV#`） |

## 权重与离线

| 项 | 值 |
|---|---|
| 权重路径 | `/data/DeepSeek-V4.1-Flash-NVFP4`（`nvidia/DeepSeek-V4.1-Flash-NVFP4`） |
| 挂载方式 | bind mount，只读 |
| 权重规模 | 48 个 safetensors 分片，399.52 GiB |
| 离线 | `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` |

## 关键启动参数

全部来自 `evidence/server.log`（本轮实际生效值）：

| 项 | 值 |
|---|---|
| TP / PP / DP | 1 / 1 / 1 |
| 上下文上限 | `max_model_len=1048576` |
| 槽位 | `max_num_seqs=24` |
| batched tokens | `max_num_batched_tokens=8192`，`long_prefill_token_threshold=6144` |
| 显存利用率 | `gpu_memory_utilization=0.97` |
| KV dtype | `fp8_ds_mla` |
| 注意力后端 | `FLASHMLA_MEGA_ATTN_DSV41` |
| 权重 offload | `--offload-backend uva --cpu-offload-gb 140`（`routed_experts.w13_weight`、`routed_experts.w2_weight`） |
| Engram | `{"cpu_offload":true}`，两张表各 48.64 GiB pinned 主机内存 |
| 推测解码 | 无（`speculative_config=None`） |
| 多模态编码器 | `--mm-encoder-tp-mode data` |
| 其他 | `--disable-flashinfer-autotune`、`PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` |

**与 recipe 的两处偏差（必要改动）**：

1. `--cpu-offload-gb` 由 recipe 的 60 提到 **140**。recipe 默认值针对 FP8 (1017)
   checkpoint；本地 NVFP4 的路由专家权重为 292 GiB，60 GB offload 时单卡
   249.5 GiB 放不下，`load_model` 阶段 OOM。
2. 加 `--disable-flashinfer-autotune`。开启时 autotune 超过 60 分钟，Rust 前端报
   `engine input registration timed out after 3600s` 并放弃；关闭后正常就绪。

## 服务就绪情况

| 项 | 值 |
|---|---|
| `/v1/models` | 通过，`id=DeepSeek-V4.1-Flash-NVFP4`，`max_model_len=1048576` |
| 文本冒烟 | 通过，`17*19` → `323`（`evidence/smoke-text.json`） |
| 图像冒烟 | 通过，64×64 PNG 描述正确（`evidence/smoke-image.json`） |
| `/tokenize` | 通过（长上下文 exact 校准依赖） |
| `/metrics` | 通过（并发校验依赖） |
| KV cache tokens | **34,064,260**（`Available KV cache memory: 75.15 GiB`） |

## 显存占用（四时点，原始输出见 `gpu-memory.log`）

| 时点 | 时间 | GPU0 已用 |
|---|---|---|
| 测试前（腾退后/服务启动前） | 2026-12-05T11:38:13+08:00 | 2205 MiB |
| 服务就绪后 | 2026-12-05T14:17:07+08:00 | 250219 MiB |
| 测试进行中（基准结束后） | 2026-12-05T16:17:28+08:00 | 252719 MiB |
| 测试结束且容器清理后 | 2026-12-05T16:23:09+08:00 | 17009 MiB |

清理后仍残留约 17 GiB，是恢复的 `nim-qwen38` 容器占用，非本轮服务残留。

## 腾退与恢复

| 项 | 值 |
|---|---|
| 腾退对象 | `nim-qwen38`（`docker stop`，exit=0），释放 GB300 GPU0 |
| 恢复结果 | `docker start nim-qwen38`，exit=0，`Up (healthy)`，`/v1/health/live` 200 |
| 本轮服务清理 | `docker stop` + `docker rm` `ds41-flash-nvfp4-gb300-tp1`，exit=0 |
| 日志 | `maintenance.log`（含前四次启动失败与原因） |

## 测试口径

- 客户端：`benchmark/llm_decode_bench.py` v0.7.9，SHA-256
  `e8c75b34e5ecbf1f0aca99cb1dfe9660f3838bbc79b81369321db80dbb5e5faa`。
- 编排：`benchmark/run.py`（本仓库版本），本轮专属脚本 `bench.sh`（含 trap 收尾）。
- 参数：`--suite full --rounds 5 --kv-budget 34064260 --model-context-limit 1048576
  --contexts 0,4k,32k,128k,256k --prefill-contexts 8k,32k --concurrency 1,2,4,8,16,24`；
  15 s 预热、30 s 稳态、`max_tokens=8192`、`temperature=1`、respect EOS、exact 校准。
- 并发上限取 24，等于服务 `max_num_seqs`，再高会被调度器排队。
- **256K 场景实际输入 262144 tokens，128K 实际 131072 tokens**，均为完整输入，未被降档。

## 结果摘要（5 轮中位数）

合计输出 TPS（`aggregate_tps`）：

| 输入 | C1 | C2 | C4 | C8 | C16 | C24 |
|---|---:|---:|---:|---:|---:|---:|
| 0（实际 91） | 82.82 | 110.93 | 145.20 | 190.25 | 243.31 | 286.25 |
| 4k | 82.70 | 112.40 | 145.52 | 187.25 | 243.15 | 291.68 |
| 32k | 82.38 | 111.52 | 144.05 | 185.59 | 243.37 | 289.25 |
| 128k | 82.11 | 110.68 | 144.91 | 189.02 | 247.25 | 291.55 |
| 256k | 81.84 | 109.87 | 145.28 | 185.10 | 245.04 | 290.16 |

冷 prefill（客户端口径，5 轮中位数）：8k 8186 tok/s / TTFT 1.001 s；32k 8708 tok/s / TTFT 3.763 s。

长上下文对稳态 decode 吞吐影响很小（256K 相对短提示最大衰减 2.7%，出现在 C8），
主要成本落在首 token 等待时间。完整表格见 `results/summary.md`，逐轮数据见
`results/samples.csv`。

## 数据有效性

`results/samples.csv` 共 150 行，**全部 `ok`**；`manifest.json` 30 个 job 退出码全 0，
`kv_budget_exceeded` 与 `missing` 均为空。本轮记录完整，可用于出报告与跨记录对比。
