# GLM-5.3-NVFP4 / vLLM 0.34.0 / GB300 单卡 TP1 PP1

- 主机 `gb3admin`（aarch64），1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，无 NVLink；Grace-Blackwell，CPU–GPU 为 NVLink-C2C。
- 权重 `/data/GLM-5.3-NVFP4`（`nvidia/GLM-5.3-NVFP4`，432.3 GiB / 50 分片，架构 `GlmMoeDsaForCausalLM` / `glm_moe_dsa`，753B 总参 / 40B 激活，原生上下文 1,048,576）。ModelOpt 混合量化：FP8 dense（layer 0–2 + `gate_up_proj`）+ NVFP4 路由专家（group_size 16），`exclude_modules: ["model.layers.78*"]`。
- 部署：`docker run`，容器 `glm53-nvfp4-gb300-tp1`，镜像 **`docker.1ms.run/vllm/vllm-openai:latest`（上游未修改，未打任何补丁）**，端口 8000。
- 启动脚本 `deployment/glm53-nvfp4-gb300-tp1-start.sh`。

## 与社区方案的差异

`reference/catid-glm5.3-dgx-station-2026-09-10/` 的全部配方都需要 **2 台 DGX Station**（SGLang TP2+EP2 或 vLLM PP2 42/36，含 DFlash2 草稿模型）。本机只有 1 张 GB300，因此改为 **TP1 / PP1 单卡、不启用推测解码**，并用 vLLM UVA CPU offload 解决 432.3 GiB 权重 vs 250.7 GiB HBM 的容量差。

沿用社区配方的参数：`--quantization modelopt_fp4`、KV `fp8_e4m3`（该 checkpoint 未声明 KV scheme，必须显式指定）、`--moe-backend flashinfer_trtllm`、`--attention-backend FLASHINFER_MLA_SPARSE`、`--block-size 64`、`--no-enable-prefix-caching`、`--reasoning-parser glm45`、`--tool-call-parser glm47`、`--enable-auto-tool-choice`。

## 轮次

| 目录 | 状态 | 说明 |
| --- | --- | --- |
| `quick-20261221/` | **服务就绪，smoke 门禁未过，quick 3 轮已执行** | 正式轮次：四时点显存齐全，见下 |
| `attempts-20261221/smoke-quick-20261221/` | 失败尝试证据 | 三次失败：KV 预算不足、util 启动校验、bench.sh `evidence/` 目录缺失 |

## 部署过程（三次失败后成功）

| 尝试 | 结果 | 根因 |
| --- | --- | --- |
| 1 | 加载 + 调优成功，退出 exit=1 | `gpu_memory_utilization=0.95` 把实例卡在 237.03 GiB；权重+non-torch 223.0 GiB、激活 2.15 GiB、CUDA graph 4.70 GiB、torch 预留 3.23 GiB 后 KV 只剩 5.5 GiB，不足 131072 上下文的 5.82 GiB |
| 2 | 3 分钟内 exit=1 | 设了 `--kv-cache-memory-bytes` 但启动校验仍按 `gpu_memory_utilization` 默认 0.92 要求 229.54 GiB，而失败容器泄漏后只有 222.48 GiB 空闲 |
| 3 | 脚本空转 24 分钟后被手动终止 | `bench.sh` 就绪轮询写 `evidence/models.json`，但 `evidence/` 只在 trap 收尾时创建，重定向静默失败 |
| 4 | **成功** | `--cpu-offload-gb 245`（常驻权重 168.1 GiB）+ `--gpu-memory-utilization 0.88` + `--kv-cache-memory-bytes 8G` |

两次早期失败还留下一个副作用：失败容器退出后约 **27 GiB 显存未被驱动回收**（无进程持有，`nvidia-smi --query-compute-apps` 为空），与 `logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/README.md` 记录的「桌面环境占约 9.7 GiB 拿不回来（驱动泄漏）」同源。后续启动参数都是在这个泄漏之后的可用量上定的。未执行 `nvidia-smi --gpu-reset`。

## 关键结论

- **未修改的上游 vLLM 0.34.0 镜像可直接加载 GLM-5.3**：`GlmMoeDsaForCausalLM` 已注册（`vllm.models.deepseek_v32`），`modelopt_fp4` 量化方法存在，SM10x 上自动选 `fp8_e4m3` KV。
- 权重 432.3 GiB 无法全部常驻，**必须 UVA offload**：245 GB 卸载后常驻 168.1 GiB。
- 启动到就绪 3344 秒（其中权重加载 939.7 秒）。
- KV cache **180,032 tokens**（131072 上下文下单请求最大并发 1.37x）。
- FlashInfer autotune 首次需约 80 分钟（21 个 MoE token 桶 + 42 个 GEMM 配置）；把 winners 落盘到 `/home/gb3admin/.cache/glm53-nvfp4-gb300-tp1/flashinfer/` 后，重启时 `Preloaded 63/63 managed cache entries`，调优降到约 5 秒。

## 实测结果（`quick-20261221`，C1，3 轮中位数）

| Workload | Decode tok/s | TTFT ms | 工具调用 |
| --- | ---: | ---: | --- |
| prose_t0 | 11.78 | 436.8 | — |
| prose_t1 | 11.77 | 407.2 | — |
| code_t0 | 11.79 | 488.3 | — |
| code_t1 | 11.77 | 488.1 | — |
| agent_retry_bug | 12.51 | 2094.2 | true |
| agent_kv_allocator | 12.06 | 2182.3 | true |
| agent_sql_migration | 12.57 | 2097.8 | true |
| agent_cuda_align | 12.14 | 1835.9 | true |
| image_t0 / image_t1 | — | — | 三轮均 HTTP 400 |

Quick 是有限请求的 C1 结果，不是 30 秒稳态窗口，不能与 baseline 合计 TPS 横比。

## 口径限制

- **smoke 门禁未通过**（`results/smoke.json` 的 `status=failed`），两项都源于 checkpoint 语义：
  - `text` 用例的 8-token 预算被推理段占满。GLM-5.3 的 chat template 只接受 `reasoning_effort` 的 `low`/`high`，其余取值回落为 `max`。已单独验证：`reasoning_effort=low` 下同一请求精确返回 `OK`（3 tokens，`finish_reason=stop`）。
  - `tool` 用例模型直接发出 `tool_call`、无正文与推理文本，`nonempty` 判空；但 `expected_tool` 为 true，参数 `{"city": "Atlanta", "unit": "fahrenheit"}` 正确。
  - `arithmetic` 通过（`391`）。
- **image 格子三轮全部失败**：该 checkpoint 无视觉塔，服务端返回 `400 GLM-5.3-NVFP4 is not a multimodal model`。公共流程 `benchmark/run.py` 的 quick 固定包含 image 格子，因此整轮 `status=failed`。
- `benchmark/summarize.py` 按「任一轮无效则整格 INVALID」处理，image 失败使汇总表中所有格子标记为 INVALID；上表取自 `results-quick/quick-*.json` 的原始有效数据。**未修改公共流程去掩盖该状态。**
- 社区报告的吞吐数字基于 2 机 TP2/PP2 + DFlash2，本轮为单卡 TP1 无推测解码，两者不可直接对比。
