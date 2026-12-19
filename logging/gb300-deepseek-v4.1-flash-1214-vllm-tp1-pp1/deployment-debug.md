# 部署 Debug 记录：DeepSeek-V4.1-Flash-1214 / vLLM 0.34.0 / GB300 单卡 TP1 PP1

本文记录 `deepseek-ai/DeepSeek-V4.1-Flash-1214`（475.24 GiB）在单张 GB300 上
从首次拉起到稳定跑通 baseline/peak 的完整踩坑过程、根因分析与可复现结论。
时间、显存、镜像 digest、启动参数均取自各轮 `maintenance.log` / `gpu-memory.log` /
`evidence/server.log`，未事后手填。

## 1. 目标与硬件

- 目标：单卡 GB300 拉起 475.24 GiB 的 1214 权重，先做无推测解码（without DSpark）的
  smoke + quick，再做 baseline + peak。
- 主机 `gb3admin`（aarch64，Grace CPU 72× Neoverse-V2），1 × NVIDIA GB300
  `256703 MiB`，驱动 `595.58.03`，无 NVLink。
- 统一内存拓扑：`/proc/meminfo MemTotal = 780086848 kB`，恰等于两个 NUMA 节点之和——
  `node0 = 518467136 kB`（Grace CPU LPDDR5X ≈ 494 GiB）+ `node1 = 261619712 kB`
  （Blackwell GPU HBM ≈ 249.5 GiB，与 `torch.cuda.mem_get_info()` total 逐字节相等）。
  因此 `free -h` 的 743 GiB 是 **CPU 内存 + 显存合计**，GPU HBM 被内核当作 NUMA 节点计入。

## 2. 权重与量化组合（与本仓库既有 NVFP4 记录不同）

- 权重 `/data/DeepSeek-V4.1-Flash-1214`，`deepseek-ai/DeepSeek-V4.1-Flash-1214`，
  **475.24 GiB / 48 分片**。
- Engram 表为 **FP8**（config 未声明 `engram_embed_quant`，走 vLLM 默认 fp8 分支，
  2 × 94.42 GiB）；专家 `expert_dtype=fp4`。
- 与 `nvidia/DeepSeek-V4.1-Flash-NVFP4`（399.52 GiB、Engram 为 MXFP4 2 × 48.64 GiB）
  **不是同一量化组合**，两者吞吐不可直接对比。

权重分类（tensor 级，来自 safetensors index，合计 475.24 GiB / 96085 tensors）：

| 类别 | GiB | tensors |
|---|---:|---:|
| routed_experts.weight | 253.12 | 46080 |
| engram（2×FP8 表） | 189.13 | 12 |
| routed_experts.scale | 15.82 | 46080 |
| mtp_experts.weight | 6.33 | 1152 |
| attn | 4.80 | 603 |
| shared_experts | 1.32 | 240 |
| other | 1.23 | 45 |
| embed/lm_head | 1.23 | 1 |
| vision | 0.90 | 263 |
| mtp.other | 0.66 | 97 |
| mtp_experts.scale | 0.40 | 1152 |
| gate/hc | 0.29 | 360 |
| **合计** | **475.24** | **96085** |

## 3. 部署方式与启动参数

- `docker run`，`--network host`，容器 `ds41-flash-1214-gb300-tp1`，端口 8000。
- 镜像 `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`，
  ID `sha256:359d3a453874e59e10d49767d9ba8a0be59f7cdc53c3204b29c84c71c7b6aaf2`；
  基础镜像 `docker.1ms.run/vllm/vllm-openai:latest`（digest `sha256:20fdb089…`）
  + vllm-project/vllm#61530 补丁（同时保留 fp8 / mxfp4 两条 Engram 分支，故本 checkpoint 可直接复用）。
- 启动脚本 `deployment/ds41-flash-1214-gb300-tp1-start.sh`（无推测解码），
  `deployment/ds41-flash-1214-gb300-tp1-dspark-start.sh`（DSpark，`SPEC_TOKENS` 必填）。
- 关键参数（本轮实际取值，取自 `evidence/server.log`）：

| 参数 | 值 |
|---|---|
| `tensor_parallel_size` / `pipeline_parallel_size` | `1` / `1` |
| `max_model_len` | `294912`（288k，本轮） |
| `max_num_seqs` | `24` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.97` |
| `kv_cache_dtype` | `fp8_ds_mla` |
| `attention_backend` | `FLASHMLA_MEGA_ATTN_DSV41` |
| `cpu_offload_gb` / `offload_backend` | `160` / `uva` |
| `cpu_offload_params` | `routed_experts.w13_weight routed_experts.w2_weight` |
| `engram_config` | `{"cpu_offload": true}` |
| `long_prefill_token_threshold` | `6144` |
| `disable_flashinfer_autotune` | 开启 |
| `mm_encoder_tp_mode` | `data` |
| `tokenizer_mode` / parser | `deepseek_v41` |
| env | `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`、`HF_HUB_OFFLINE=1` |

## 4. Debug 时间线

### 4.1 smoke + quick（无 DSpark）— 成功

- 轮次 `smoke-quick-20261219`，`2026-12-19T10:15:12` → `10:18:14`，状态 `complete`。
- 启动到就绪 `2218 s`；`/v1/models` 通过；smoke 3 项全 ok；quick 10 格 × 3 轮共 30 行样本全部 `ok`。
- 该轮 `max_model_len=1048576`，KV `2,533,811 tokens`，但单请求最大并发仅 **2.42x**。

### 4.2 DSpark 子轮 — 启动失败

- 轮次 `smoke-quick-dspark-20261219`，`10:20:40` → `10:31:59`，状态 `failed_startup`。
- 现象：KV cache 分配阶段失败，仅 **1.79 GiB** < 单请求 1M 上下文所需 2.1 GiB，smoke / quick 均未执行。
- 原因：草稿权重 `mtp.0/1/2`（7.39 GiB）不在 `--cpu-offload-params` 覆盖范围内，需常驻 GPU，
  把可用 KV 从 10.86 GiB 压到 1.79 GiB。→ **DSpark 与本 checkpoint 在当前 offload 预算下不兼容**，
  故本轮 baseline/peak 采用 without DSpark。

### 4.3 baseline 首跑（`baseline-peak-20261219`）— OOM

- `2026-12-19T11:24:44` → `11:29:31`，状态 `failed_startup_oom`。
- 模型构建期 CUDA OOM（构建 MoE 专家权重时分配 4.22 GiB 失败），属加载期显存峰值临界。

### 4.4 baseline 重跑（`baseline-peak-20261219-rerun`）— 定位并解决

1. **13:20:50** 启动前快照：GPU 790 MiB，主机内存 32 GiB used / 710 GiB available。
2. **13:35:58 第一次启动失败（OOM）**：失败点 `convert_weight_to_mxfp4_moe_kernel_format`，
   process 118.56 GiB，free 5.57 GiB。原因：GPU 存在约 **13.7 GiB 无主残留**
   （无进程持有 `/dev/nvidia*`，GDM 已 `inactive (dead)`，`gnome-remote-desktop` 仅 12 MB RSS），
   使 `mem_get_info` free 从成功轮的 247.93 GiB 降到 235.11 GiB。无 sudo 无法 reclaim，
   于是尝试用 `OFFLOAD_GB=200` 抵消缺口。
3. **13:39:46 第二次失败（`OFFLOAD_GB=200`）**：process 65.74 GiB，但 “others” 涨到
   178.13 GiB，free 5.63 GiB。→ **UVA offload 的权重在统一池里仍计入占用，加大 offload
   不能省设备内存，反而更糟**。
4. **残留释放**：用优雅 `docker stop -t 30` + `docker rm`（**非 `rm -f`**）后，
   13.7 GiB 无主残留被释放：空载 14055 MiB → 215 MiB，`mem_get_info` free 235.11 → 248.62 GiB。
   → SIGKILL（`rm -f`）会漏，优雅停不会。
5. **13:39:46 第三次启动，`OFFLOAD_GB=160`，池已干净** → 成功，约 13:47 就绪。

### 4.5 DSpark KV 探针（`dspark-kv-probe-20261219-rerun`）— 实测压缩幅度

- 目的：起实例量化"DSpark 下 KV 会压缩到多少"。参数 288k、`SPEC_TOKENS=2`、`OFFLOAD_GB=160`，
  只做启动探测、不跑 benchmark。
- 实测：`Available KV cache memory: 3.05 GiB`（无 DSpark 为 11.22 GiB，≈ **0.27×，少了约 73%**）；
  `Model loading took 125.0 GiB`（无 DSpark 117.57）；`consumed 236.41 GiB`。
- 仍起不来：`Memory after warmup: 7.07 GiB free`、`0 KV cache blocks fit`，
  报 `ValueError: No available memory for the cache blocks`。→ DSpark 并非"压缩 KV"，
  而是草稿权重常驻 GPU 吃掉可用 KV。
- 首跑 `dspark-kv-probe-20261219` 的 `gpu-memory.log` 因两个进程并发采样出现串写，
  以 `-rerun` 为干净记录。
- 探针踩坑：上一轮退出的同名容器未清理时，`docker run --name` 失败，脚本会误读旧容器日志；
  已在 `probe.sh` 中把腾退条件改为"存在即删"（不再只看 `State.Running`），并加容器创建校验。

### 4.6 DSpark 上下文边界扫描（`dspark-boundary-20261219`）— 找到 128k 边界

- 目的：DSpark 起不来时，回答"降到多少 `max_model_len` 才能部署"。
- 方法：`search.sh` 从高到低试候选，首个 `/v1/models` 就绪者即边界；同参数
  （`gpu_memory_utilization=0.97`、offload 160 GB、`SPEC_TOKENS=2`）。
- 实测：
  - `262144`（256k）→ 失败 639 s。`Available KV 3.15 GiB`，warmup 后 `0 KV cache blocks fit`，
    `ValueError: No available memory for the cache blocks`。**KV 规划硬失败**。
  - `196608`（192k）→ 失败 314 s / 311 s（两次）。加载期 CUDA OOM：
    `convert_weight_to_mxfp4_moe_kernel_format` 的 `torch.stack` 分配 4.22 GiB，free 仅 4.7–5.5 GiB。
    与 baseline 首跑同源（加载峰值 + 驱动残留），**连模型都加载不完，不是 KV 不够**。
  - `131072`（128k）→ **就绪 629 s**。`Available KV 17.04 GiB`，
    `GPU KV cache size 681,337 tokens`，单请求并发 5.20x。
- 结论：**DSpark 可部署边界 = `131072`（128k）**。随后在该口径跑通 smoke + quick
  （`smoke-quick-dspark-128k-20261219`，`Available KV 21.64 GiB` / `576,538 tokens`，单轮 10 格全 ok）。
- 边界扫描踩坑：`search.sh` 的 `RETRIES` 重试分支在本环境未按预期续跑（一次候选后脚本即收尾），
  因此 192k 的第二次失败由手工 `docker run` 复现，结论一致。

### 4.7 DSpark 128k baseline（`baseline-dspark-128k-20261220`）— 边界口径稳态矩阵

- 目的：在 DSpark 可部署边界（128k）上跑 baseline 稳态矩阵，回答"DSpark 开启后吞吐如何"。
- 启动：首跑再次踩到加载期 OOM（`convert_weight_to_mxfp4_moe_kernel_format` 分配 4.22 GiB，
  free 4.66 GiB），与 4.4 / 4.6 同源；按边界扫描经验视为残留毛刺，优雅
  `docker stop -t 30` + `docker rm` 后重试第 2 次成功，就绪 **688 s**
  （`/v1/models` 通过，`max_model_len=131072`）。
- 就绪容量：`Available KV cache memory 21.75 GiB` → `GPU KV cache size 835,885 tokens`，
  单请求并发 6.38x（与 `smoke-quick-dspark-128k-20261219` 的 576,538 tokens 同口径波动，
  源于驱动残留记账差异，见 4.6）。
- 结果：baseline 3 轮 × 4 ctx × 6 并发跑完，矩阵见 record `README.md` 的
  "DSpark 128k baseline 实测"一节；`accepted_length` 各格中位数 1.9–2.05，证明 DSpark 生效。
- 质量门：128k C8+ 因 KV 835,885 容量受限标 `capacity_limited`，若干低/中并发格标
  `underfilled`；吞吐数值本身有效（原始值在 `results-baseline/samples.csv`）。
- 收尾：优雅 `docker stop -t 30` + `docker rm`，GPU 253,097 MiB → 1,664 MiB（残留归零）。

## 5. 根因结论

- **OOM 根因不是 offload 不够**：是上一个被 SIGKILL 强杀的容器留下的 ~13.7 GiB 驱动侧残留，
  把初始 free 压到 ~235 GiB，叠加 MXFP4 重打包峰值（`convert_weight_to_mxfp4_moe_kernel_format`
  的 `torch.stack` 4.22 GiB）临界所致。**保持 `OFFLOAD_GB=160`，不要加大**。
- **104 GiB 误差 = 统一内存记账口径**：按“真正常驻卡上的权重”算
  `475.24 − Engram 188.83 − UVA offload 162.42 ≈ 124 GiB`，而 vLLM 报 `consumed 228.57 GiB`，
  差 **≈104.5 GiB**。原因是 UMA 下 `mem_get_info`/`consumed` 把 pinned 主机内存也算进设备池，
  不是泄漏。
- **~13 GiB 空载占用不是 GDM**：是 SIGKILL 残留，优雅 `docker stop` 即可释放。
- **`free -h` 743 GiB 是内存 + 显存合计**（node0 CPU 494 GiB + node1 GPU 249.5 GiB），
  判断占用要用 `nvidia-smi` / `mem_get_info`，`nvitop` 在 GB300 上会显示 GPU 空载。

## 6. 服务就绪实测与 KV 容量

- `Total CPU offloaded parameters: 162.42` GiB；`Model loading took 117.57 GiB memory`。
- `Free memory on device (247.76/249.5 GiB) on startup`；`consumed 228.21 GiB`
  （weights + non-torch，含 CUDAGraph 0.9 GiB）。
- `Available KV cache memory: 11.22 GiB` → **GPU KV cache 2,541,449 tokens**；
  `max_model_len=294912` 下单请求最大并发 **8.62x**。
- DSpark（`SPEC_TOKENS=2`）把可用 KV 压到 **3.05 GiB**，仍不足以启动。
- 主机物理内存 743 GiB，pinned 约 351 GiB（Engram 189 + offload 162），充足；
  真正的天花板是统一池里那 ~11 GiB KV。

## 7. 相关轮次

| 目录 | 状态 | 说明 |
|---|---|---|
| `smoke-quick-20261219` | 完整 | 无推测解码，smoke + quick 全 ok |
| `smoke-quick-dspark-20261219` | 启动失败 | DSpark，KV 分配不足 |
| `smoke-quick-dspark-128k-20261219` | 完整 | DSpark，128k 边界，smoke + quick 单轮全 ok |
| `baseline-dspark-128k-20261220` | 完整（含 INVALID 格） | DSpark，128k 边界，baseline 3 轮跑完 |
| `dspark-boundary-20261219` | 完整 | 边界扫描，确定 DSpark 可部署边界 131072 |
| `baseline-peak-20261219` | 启动失败 | 首跑 OOM（保留失败证据） |
| `baseline-peak-20261219-rerun` | 进行中 | 三次启动定位残留后成功，跑 baseline + peak |
| `dspark-kv-probe-20261219-rerun` | 启动失败（KV 探针） | 288k 下 DSpark 可用 KV 实测 3.05 GiB，四时点显存完整 |
| `dspark-kv-probe-20261219` | 启动失败（KV 探针） | 同口径首跑，显存日志并发串写 |
