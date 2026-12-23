# 部署记录：DeepSeek-V4.1-Flash-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / DSpark=3 / dspark3-20261214 / peak

本文件由 `bench.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 测试开始时间：`2026-12-14T11:12:19+08:00`（脚本起跑）
- 测试结束时间：`2026-12-14T11:30:38+08:00`（本子轮跑完）
- 状态：`complete`（exit=`0`，bench 客户端退出码 `0`）

## 部署方式

- `docker run`，`--network host`，容器 `ds41-flash-nvfp4-gb300-tp1-dspark`，端口 8000
- 镜像：`ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（镜像 ID `sha256:359d3a453874e59e10d49767d9ba8a0be59f7cdc53c3204b29c84c71c7b6aaf2`）
- 基础镜像 `docker.1ms.run/vllm/vllm-openai:latest`（国内源，arm64），digest `sha256:20fdb089…`
- 补丁：vllm-project/vllm#61530（MXFP4 Engram 表），材料见 `deployment/ds41-flash-nvfp4-gb300-tp1-overlays/`
- 启动脚本：`deployment/ds41-flash-nvfp4-gb300-tp1-dspark-start.sh`（`SPEC_TOKENS=3 ENABLE_PREFIX_CACHING=0`）

## 主机与硬件

- 主机名 `gb3admin`（`172.200.9.163`），aarch64
- 卡型 / 卡数：1 × `NVIDIA GB300`（`256703 MiB`）
- 驱动 `595.58.03`，无 NVLink

## 权重与离线

- 权重路径 `/data/DeepSeek-V4.1-Flash-NVFP4`，bind mount 只读
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`

## 关键启动参数（取自本轮 evidence/server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `1048576` |
| `max_num_seqs` | `24` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.97` |
| `kv_cache_dtype` | `fp8_ds_mla` |
| `enable_prefix_caching` | `False` |
| `speculative_config` | `{'method': 'dspark', 'num_speculative_tokens': 3}` |
| `cpu_offload_gb` | `140.0` |
| `attention_backend` | `FLASHMLA_MEGA_ATTN_DSV41` |

- 推测解码：`dspark`，`num_speculative_tokens=3`（覆盖 checkpoint 默认草稿宽度 5）
- 前缀缓存：**关闭**（`--no-enable-prefix-caching`），日志确认 `enable_prefix_caching=False`

## 服务就绪情况

- 启动到就绪耗时：`1686` 秒
- `/v1/models` 校验：通过（`max_model_len=1048576`）
- 文本冒烟：通过，原始返回见 `evidence/smoke-text.json`
- 推测解码生效（`/metrics` `spec_decode_num_draft_tokens_total`）：通过
- KV cache tokens：`30042453`

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`
（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。

## 腾退与恢复

- 本轮开始时无容器运行、GPU 空闲（残留约 18 GiB 为其他进程），未停用或缩容任何 deployment / 版本。
- 容器清理由外层流程在两个子轮全部结束后执行，见 `maintenance.log`。

## 测试口径

- 子轮：`peak`；`--rounds 3`；decode 上下文 `0`；并发 `1,2,4,8,12,16,20,24`
- `max_tokens=512`；冷 prefill `8k`；temperature=1；respect EOS；exact `/tokenize` 校准
- `--model-context-limit 1048576`，与实际部署一致；KV budget 取本轮启动日志实际值
- 结果目录：`results-peak/`

## 峰值判定（按根 README 第 6 节）

短提示（context=0）3 轮中位数：

| 并发 | 合计 TPS | 增幅 | 单请求 TPS | 有效并发 |
|---:|---:|---:|---:|---:|
| 1 | 91.78 | — | 96.17 | 1.0 |
| 2 | 110.51 | +20.4% | 57.36 | 2.0 |
| 4 | 144.87 | +31.1% | 37.80 | 3.9 |
| 8 | 184.28 | +27.2% | 24.54 | 7.9 |
| 12 | 214.42 | +16.4% | 20.28 | 11.9 |
| 16 | 236.33 | +10.2% | **17.18** | 15.8 |
| 20 | 268.18 | +13.5% | 14.73 | 19.9 |
| 24 | 291.17 | +8.6% | 13.05 | 24.0 |

- **承载并发 12**：最后一个同时满足「增幅 ≥ 5%」且「单请求 TPS ≥ 20 tok/s」的档位。
- **触发条件为单请求 TPS 不达标**：C16 单请求 TPS 17.18 < 20。
- **未触发吞吐停滞**：直到 C24 增幅仍有 +8.6%，合计 TPS 尚未见顶。
- 单请求 TPS 全部取 `output_tps_per_user_avg`，未用 `aggregate_tps / C` 代替。
- **受 `max_num_seqs=24` 限制，最高实测并发为 24**：服务槽位上限 24，超过该值的并发只会排队，
  客户端会把「有排队 / 有效并发低于目标 95%」判为 `capacity_limited` 并将整格标为 INVALID，
  因此阶梯没有继续向上加档。合计 TPS 在 C24 仍未收敛，**本轮未能测出系统吞吐拐点**，
  如需确认需放宽 `--max-num-seqs`（会改变显存与 cudagraph 配置，属另一口径）。
