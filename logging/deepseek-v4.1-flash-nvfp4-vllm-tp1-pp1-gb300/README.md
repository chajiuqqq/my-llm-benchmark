# DeepSeek-V4.1-Flash-NVFP4 / vLLM 0.34.0 / GB300 单卡 TP1 PP1

- 主机 `gb3admin`（aarch64），1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，无 NVLink。
- 权重 `/data/DeepSeek-V4.1-Flash-NVFP4`（`nvidia/DeepSeek-V4.1-Flash-NVFP4`，399.52 GiB，
  Engram 表为 MXFP4）。
- 部署：`docker run`，容器 `ds41-flash-nvfp4-gb300-tp1`，镜像
  `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（基础镜像
  `docker.1ms.run/vllm/vllm-openai:latest` + vllm-project/vllm#61530 补丁），端口 8000。
- 启动参数：TP1 / PP1、`max_model_len=1048576`、`max_num_seqs=24`、
  `max_num_batched_tokens=8192`、`gpu_memory_utilization=0.97`、KV `fp8_ds_mla`、
  `FLASHMLA_MEGA_ATTN_DSV41`、UVA offload 140 GB、Engram CPU offload、无推测解码。
  KV cache 34,064,260 tokens。

## 轮次

| 目录 | 状态 | 说明 |
|---|---|---|
| `full-20261205` | **完整** | full 套件 5 轮、并发 1–24、上下文 0/4k/32k/128k/256k + 8k/32k 冷 prefill。30 个 job、150 行样本全部 `ok`，无 INVALID、无跳过、无缺失。256K 实际输入 262144 tokens。 |
| `dspark-20261207` | **完整** | DSpark 推测解码补充测试：`num_speculative_tokens` = 2 / 4 / 6，ctx=0、并发 1/8/24、各 5 轮。三组各 15 行样本全部 `ok`。 |
| `dspark3-20261214` | **完整** | DSpark `num_speculative_tokens=3`、**前缀缓存关闭**、`max_tokens=512`、3 轮。含 perf（ctx=0 × C1/C8/C24）与 peak（并发 1–24）两个子轮，样本全部 `ok`。 |

详情见 `full-20261205/deployment.md` 与 `full-20261205/deployment.json`。
`dspark-20261207` 详情见其目录下的 `deployment.md` / `deployment.json`。
`dspark3-20261214` 详情见其目录下的 `README.md` 与 `deployment-perf.*` / `deployment-peak.*`。

## 关键结论

- 单卡 GB300 靠 UVA offload（140 GB）+ Engram 主机内存（2 × 48.64 GiB）可跑起
  399.52 GiB 的 NVFP4 权重，剩余 75.15 GiB 给 KV cache。
- 稳态 decode 吞吐几乎不随上下文长度衰减：256K 相对短提示最大衰减 2.7%（C8）。
- 合计 TPS 从 C1 82.8 tok/s 增至 C24 286.3 tok/s；单请求 TPS 在 C8 已降到 24.4 tok/s，
  C16 16.0、C24 12.7 tok/s。

## 推测解码（DSpark）结论

`dspark-20261207` 对比 ctx=0 合计 TPS（5 轮中位数）：

| 配置 | C1 | C8 | C24 |
|---|---:|---:|---:|
| baseline（无推测） | 82.82 | 190.25 | 286.25 |
| MTP=2 | **93.43**（+12.8%） | 192.74（+1.3%） | **307.38**（+7.4%） |
| MTP=4 | 81.71（−1.3%） | 168.05（−11.7%） | 267.71（−6.5%） |
| MTP=6 | 69.98（−15.5%） | 140.73（−26.0%） | 224.96（−21.4%） |

**只有 MTP=2 有正收益**，4 和 6 比不开推测更慢：草稿变宽后 accepted length
仅从 1.98 升到 2.28 / 2.33，但 steps/s 从 47.1 掉到 35.8 / 30.0（C1），
验证开销吃掉收益。

注意该 checkpoint 的 `dspark_block_size=5` 是默认草稿宽度，本次 2/4/6 是显式覆盖
该默认值；DSpark 草稿权重内置在目标 checkpoint（`mtp.0/1/2`），无需独立草稿模型。

## DSpark=3 + 关闭前缀缓存 + max_tokens=512（`dspark3-20261214`）

`num_speculative_tokens=3`、`--no-enable-prefix-caching`、`max_tokens=512`、3 轮。
**与上面的 `dspark-20261207` 不可同口径对比**：输出上限（8192 → 512）与前缀缓存
（开 → 关）都变了，吞吐差异不能归因给单一开关。

perf（ctx=0，3 轮中位数，合计 TPS / 单请求 TPS）：

| 配置 | C1 | C8 | C24 |
|---|---:|---:|---:|
| MTP=3（512，缓存关） | 88.43 / 96.36 | 184.23 / 24.53 | 294.33 / 13.15 |

peak（ctx=0，3 轮中位数）：**承载并发 12**（C12 合计 214.42、单请求 20.28），
触发条件为 C16 单请求 TPS 17.18 < 20；C24 增幅仍有 +8.6%，**吞吐尚未见顶**。
阶梯受 `max_num_seqs=24` 限制止于 24（更高并发会被客户端判为 `capacity_limited`
并标 INVALID），因此本轮**未测出吞吐拐点**。

## 相关部署材料

- `deployment/ds41-flash-nvfp4-gb300-tp1-start.sh`：启动脚本。
- `deployment/ds41-flash-nvfp4-gb300-tp1-dspark-start.sh`：DSpark 推测解码启动脚本
  （`SPEC_TOKENS` 传 2/4/6/3；`ENABLE_PREFIX_CACHING=0` 关闭前缀缓存）。
- `deployment/ds41-flash-nvfp4-gb300-tp1-overlays/`：MXFP4 Engram 补丁镜像材料
  （`engram-mxfp4.patch`、`engram.py.orig`、`engram.py.patched`、`Dockerfile`）。
- `bench.sh`：本记录专属测试脚本，含时间戳、四时点显存采样与 trap 收尾。

## 复现注意

`vllm/vllm-openai:latest`（0.34.0）**不能直接加载本 checkpoint**，必须使用带
vllm-project/vllm#61530 的镜像；`--cpu-offload-gb` 不能低于约 140，否则
`load_model` 阶段 OOM。
