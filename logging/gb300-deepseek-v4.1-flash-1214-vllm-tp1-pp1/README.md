# DeepSeek-V4.1-Flash-1214 / vLLM 0.34.0 / GB300 单卡 TP1 PP1

- 主机 `gb3admin`（aarch64），1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，无 NVLink。
- 权重 `/data/DeepSeek-V4.1-Flash-1214`（`deepseek-ai/DeepSeek-V4.1-Flash-1214`，475.24 GiB，
  48 分片）。与本仓库既有 `nvidia/DeepSeek-V4.1-Flash-NVFP4`（399.52 GiB）**不是同一量化组合**：
  本 checkpoint 的 Engram 表为 **FP8**（config 未声明 `engram_embed_quant`，走 vLLM 默认 fp8
  分支，2 × 94.42 GiB），专家 `expert_dtype=fp4`。
- 部署：`docker run`，`--network host`，端口 8000，镜像
  `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（基础镜像
  `docker.1ms.run/vllm/vllm-openai:latest` + vllm-project/vllm#61530 补丁）。
  该补丁同时保留 fp8 / mxfp4 两条 Engram 分支，因此本 checkpoint 可直接复用。
- 启动参数：TP1 / PP1、`max_model_len=1048576`、`max_num_seqs=24`、
  `max_num_batched_tokens=8192`、`gpu_memory_utilization=0.97`、KV `fp8_ds_mla`、
  `FLASHMLA_MEGA_ATTN_DSV41`、UVA offload **160 GB**、Engram CPU offload。

## 轮次

| 目录 | 状态 | 说明 |
|---|---|---|
| `smoke-quick-20261219` | **完整** | 无推测解码。smoke 3 项全 ok；quick 10 格 × 3 轮共 30 行样本全部 `ok`，无 INVALID。 |
| `smoke-quick-dspark-20261219` | **启动失败** | DSpark `num_speculative_tokens=2`。KV cache 分配阶段失败，smoke / quick **均未执行**。 |
| `baseline-peak-20261219-rerun` | **完整（含 INVALID 格）** | 无推测解码，`max_model_len=294912`（288k）。baseline 3 轮 + peak 1 轮跑完；低并发数格因 `underfilled` 被 summarize 标 INVALID（吞吐数值仍有效，见下）。部署踩坑全过程见 `deployment-debug.md`。 |
| `baseline-peak-20261219` | **启动失败** | 首跑 OOM（保留失败证据）。 |
| `dspark-kv-probe-20261219-rerun` | **启动失败（KV 探针）** | DSpark `num_speculative_tokens=2`，288k。实测可用 KV **3.05 GiB**，KV 分配阶段失败，四时点显存完整，以此轮为准。 |
| `dspark-kv-probe-20261219` | **启动失败（KV 探针）** | 同口径首跑，`gpu-memory.log` 有并发串写（两进程同时采样），数值以 `-rerun` 为准。 |
| `dspark-boundary-20261219` | **完整（边界扫描）** | 从高到低试 `max_model_len`。256k 因 KV 规划 0 block 失败；192k 加载期 OOM（重试仍失败）；**128k 就绪**，边界定为 `131072`。 |
| `smoke-quick-dspark-128k-20261219` | **完整** | DSpark `num_speculative_tokens=2`，`max_model_len=131072`。边界值上 smoke 3 项全 ok、quick 10 格单轮全部 `ok`。 |
| `baseline-dspark-128k-20261220` | **完整（含 INVALID 格）** | DSpark `num_speculative_tokens=2`，`max_model_len=131072`。baseline 3 轮跑完；128k C8+ 因 KV 容量受限、若干低/中并发格因 `underfilled` 被 summarize 标 INVALID（吞吐数值仍有效，见下）。 |

## baseline / peak 实测（`baseline-peak-20261219-rerun`，无推测解码，288k）

合计 TPS（baseline 为 3 轮中位数；peak 1 轮）。`underfilled`/`cap_limited` 为 summarize 质量门，
低并发格因请求完成后存在约 0.5–0.75 s 空档，`effective_concurrency` 略低于目标（如 3.8/4、7.6/8），
吞吐数值本身有效。

**baseline**（ctx 0 / 4k / 32k / 128k × C1..24，合计 TPS）：

| ctx | C1 | C2 | C4 | C8 | C16 | C24 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 77.6 | 101.4 | 131.4* | 170.9* | 220.6 | 262.1 |
| 4k | 73.4 | 94.0* | 120.1* | 151.2* | 220.0 | 260.6 |
| 32k | 52.7 | 55.9* | 73.3* | 111.1* | 217.9 | 252.7 |
| 128k | 33.1 | 24.0 | 48.0 | 95.2 | 130.1 | —（容量受限） |

`*` = summarize 标 `underfilled`。128k C24 需 24×(128k+512)≈3.1M > KV 2.54M，`capacity_limited`。

**peak**（ctx 8k × C1..24，合计 TPS）：C1 69.4* / C2 90.3* / C4 116.8* / C8 130.5* /
C12 179.5* / C16 214.7 / C20 236.9 / C24 257.1（`*` 同因 `underfilled`）。

## DSpark 128k baseline 实测（`baseline-dspark-128k-20261220`）

DSpark `num_speculative_tokens=2`，`max_model_len=131072`，可用 KV **21.75 GiB / 835,885 tokens**
（单请求 6.38x）。合计 TPS（3 轮中位数）：

| ctx | C1 | C2 | C4 | C8 | C16 | C24 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 81.2 | 101.9* | 130.6 | 167.3 | 227.1 | 287.9 |
| 4k | 77.9* | 97.6* | 120.6* | 154.2* | 229.2 | 281.5 |
| 32k | 56.7* | 56.8* | 72.5* | 107.0* | 181.8 | 245.5* |
| 128k | 32.5 | 22.9* | 45.6* | — | — | — |

`*` = summarize 标 INVALID（`underfilled` / `capacity_limited`），吞吐数值本身有效。128k C8+
需 8×(128k+512)≈1.06M > KV 835,885，`capacity_limited`；`—` 为缺格。

- DSpark 生效证据：`accepted_length` 各格中位数 **1.9–2.05**（`num_speculative_tokens=2`），
  即每步约接受 1.9 个 token。
- 与无 DSpark 288k（`baseline-peak-20261219-rerun`）的低上下文格相比，短上下文有小幅收益
  （ctx0 C1 +4.6%、C24 +9.8%；ctx4k C24 +8.0%），长上下文（32k C16 −16.6%）反而不及，
  因 DSpark 常驻草稿权重挤压了 KV 预算，128k 下并发上限由 8.6x 降到 6.4x。

## DSpark KV 实测（`dspark-kv-probe-20261219-rerun`，288k）

同一 `max_model_len=294912`、同一 offload 预算下，DSpark 与非 DSpark 的可用 KV cache 对比：

| 项 | 无 DSpark | DSpark（`num_speculative_tokens=2`） |
|---|---:|---:|
| 可用 KV cache | **11.22 GiB** | **3.05 GiB** |
| GPU KV cache tokens | 2,541,449 | —（分配失败，未生成） |
| `Model loading took` | 117.57 GiB | 125.0 GiB |
| 常驻权重 `consumed` | 228.21 GiB | 236.41 GiB |
| 启动结果 | 就绪 | **KV 分配阶段失败** |

- DSpark 并不"压缩" KV，而是把草稿权重 `mtp.0/1/2`（+Eagle3 层）常驻 GPU，占掉约 7.4 GiB，
  使可用 KV 从 **11.22 GiB 降到 3.05 GiB（≈ 0.27×，即少了约 73%）**。
- 即便如此仍起不来：warmup + CUDA graph 之后 `Memory after warmup: 7.07 GiB free`，
  `0 KV cache blocks (0.0 GiB) fit within the requested 242.02 GiB`，报
  `ValueError: No available memory for the cache blocks`。1M 口径更差（可用 1.79 GiB，
  单请求需 2.1 GiB），见 `smoke-quick-dspark-20261219`。
- 结论：**288k / 1M 口径下 DSpark 起不来**（KV 规划不足）；把 `max_model_len` 降到 **128k**
  即可启动，见下节。若要更大上下文，需上调 `gpu_memory_utilization`、降低 `max_num_seqs`，
  或把草稿权重纳入 CPU offload。

## DSpark 可部署边界（`dspark-boundary-20261219`）

同参数（TP1/PP1、`gpu_memory_utilization=0.97`、offload 160 GB、`SPEC_TOKENS=2`）下从高到低
试 `max_model_len`，首个 `/v1/models` 就绪者即边界：

| max_model_len | 结果 | 耗时(s) | 备注 |
|---|---|---:|---|
| `262144`（256k） | 失败 | 639 | `Available KV 3.15 GiB` → warmup 后 `0 KV cache blocks fit`，`ValueError: No available memory for the cache blocks` |
| `196608`（192k） | 失败 | 314 / 311 | 加载期 CUDA OOM（`convert_weight_to_mxfp4_moe_kernel_format` 分配 4.22 GiB，free 4.7–5.5 GiB）；重试仍失败 |
| `131072`（128k） | **就绪** | 629 | `Available KV 17.04 GiB`，`GPU KV cache size 681,337 tokens`，单请求并发 5.20x |

- **边界 = `131072`（128k）**：256k 是 KV 规划硬失败，192k 连加载都过不去，128k 稳定就绪。
- 192k 的 OOM 与 baseline 首跑同源（加载期 MXFP4 重打包峰值 + 驱动残留），属加载临界，
  与 `max_model_len` 的 KV 规划无关；因此不能把 192k 当作"KV 够"。
- 同一 128k 口径复起（`smoke-quick-dspark-128k-20261219`）得到 `Available KV 21.64 GiB` /
  `GPU KV cache size 576,538 tokens`，与首扫的 17.04 GiB / 681,337 tokens 有差异，
  源于驱动残留导致的 torch 预留记账波动（启动日志的 `Memory after warmup` 不同）。

## DSpark 128k smoke + quick（`smoke-quick-dspark-128k-20261219`）

- 启动到就绪 `1032 s`；`/v1/models` 通过（`max_model_len=131072`）；smoke 3 项全 ok；
  `/metrics` 草稿计数确认增长（DSpark 生效）；quick 单轮 10 格全部 `ok`，无 INVALID。
- quick（C1，单轮，`max_tokens=512`）decode tok/s：prose 88.40 / 84.64、code 118.93 / 104.45、
  image 96.90 / 94.33、agent 109.87 / 116.30 / 119.76 / 111.77；TTFT 0.16–1.02 s。
- 完整矩阵与原始 JSON 见该轮 `results/`（smoke）与 `results-quick/`（quick）。

## 关键结论

- **单卡 GB300 能跑起 475.24 GiB 的 1214 权重**，靠 UVA offload 160 GB（实测卸载 162.42 GiB）
  + Engram 主机内存（2 × 94.42 GiB pinned）。但 GPU 常驻权重达 **228.57 GiB**，
  KV cache 只剩 **10.86 GiB / 2,533,811 tokens**（NVFP4 记录为 75.15 GiB / 34,064,260 tokens）。
  `max_model_len=1048576` 下单请求最大并发仅 **2.42x**，因此本轮只适合 smoke / quick 这类
  短上下文 C1 场景，**尚不能据此跑 baseline/peak 长上下文矩阵**。
  （后续把 `max_model_len` 降到 288k，KV 11.22 GiB / 2,541,449 tokens、单请求 8.62x，
  已跑通 baseline + peak，见上一节。）
- 首次启动（`OFFLOAD_GB=160` 与后续同参数）在模型构建期 **CUDA OOM**（构建 MoE 专家权重时
  分配 4.22 GiB 失败）；第二次启动成功。两次的差异见该轮 `maintenance.log` 与
  `evidence/server.log`，属加载期显存峰值临界，**复现时可能需要重试或下调 `OFFLOAD_GB`**。
- DSpark 草稿权重 `mtp.0/1/2`（约 7.4 GiB）不在 `--cpu-offload-params` 覆盖范围内，需常驻 GPU，
  288k 下把可用 KV 从 **11.22 GiB 压到 3.05 GiB**（1M 口径压到 1.79 GiB）。
  **可部署边界是 `max_model_len=131072`（128k）**：256k KV 规划失败、192k 加载 OOM、
  128k 稳定就绪并跑通 smoke + quick（见 `dspark-boundary-20261219`、
  `smoke-quick-dspark-128k-20261219`）。

## 与 NVFP4 记录的口径差异

**不能与 `deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300` 直接对比吞吐**：

| 项 | NVFP4 记录 | 本记录 |
|---|---|---|
| 权重 | `nvidia/DeepSeek-V4.1-Flash-NVFP4`，399.52 GiB | `deepseek-ai/DeepSeek-V4.1-Flash-1214`，475.24 GiB |
| Engram 表 | MXFP4（2 × 48.64 GiB） | FP8（2 × 94.42 GiB） |
| UVA offload | 140 GB | 160 GB |
| KV cache | 75.15 GiB / 34,064,260 tokens | 10.86 GiB / 2,533,811 tokens |
| 测试内容 | baseline / peak 稳态矩阵 | smoke + quick（C1 短上下文） |

## 复现注意

- 启动脚本：`deployment/ds41-flash-1214-gb300-tp1-start.sh`（无推测解码）、
  `deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh`（DSpark，`SPEC_TOKENS` 必填）。
- 启动前确认 GPU 空闲：本轮首次启动即因加载期峰值 OOM 失败。
- 每轮 `bench.sh` 含时间戳、四时点显存采样与 trap 收尾，产出 `deployment.md` /
  `deployment.json` / `gpu-memory.log`。
