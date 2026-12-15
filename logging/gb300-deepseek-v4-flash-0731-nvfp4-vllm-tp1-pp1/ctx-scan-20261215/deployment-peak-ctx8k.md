# 部署记录：DeepSeek-V4-Flash-0731-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / DSpark=3 / ctx-scan-20261215 / peak ctx=8k

本文件由 `bench.sh` 的 trap 收尾流程自动生成，时间与显存均由脚本现场采集。

## 测试时间

- 测试开始时间：`2026-12-15T14:29:01+08:00`（脚本起跑）
- 测试结束时间：`2026-12-15T15:02:54+08:00`（本子轮跑完）
- 状态：`incomplete`（exit=`1`，bench 客户端退出码 `1`）

## 部署方式

- `docker run`，`--network host`，容器 `ds4-0731-nvfp4-gb300-tp1-dspark`，端口 8000
- 镜像：`docker.1ms.run/vllm/vllm-openai:latest`（镜像 ID `sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1`）
- **上游未修改镜像**，未打任何补丁（Engram 补丁只针对 DeepSeek-V4.1，本模型无 Engram 表）
- 启动脚本：`deployment/ds4-0731-nvfp4-gb300-tp1-start.sh`（`SPEC_TOKENS=3`）

## 主机与硬件

- 主机名 `gb3admin`（`172.200.9.163`），aarch64
- 卡型 / 卡数：1 × `NVIDIA GB300`（`256703 MiB`）
- 驱动 `595.58.03`，无 NVLink

## 权重与离线

- 权重路径 `/data/DeepSeek-V4-Flash-0731-NVFP4`，bind mount 只读
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`
- 权重 163.49 GiB，全部常驻 GPU（**不需要 UVA CPU offload**）

## 关键启动参数（取自本轮 evidence/server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `1048576` |
| `max_num_seqs` | `256` |
| `max_num_batched_tokens` | `8192` |
| `gpu_memory_utilization` | `0.9` |
| `kv_cache_dtype` | `fp8_ds_mla` |
| `enable_prefix_caching` | `False` |
| `speculative_config` | `{'method': 'dspark', 'num_speculative_tokens': 3}` |
| `kv_cache_block_size` | `256` |
| `attention_backend` | `FLASHMLA_SPARSE_DSV4` |

- 推测解码：`dspark`，`num_speculative_tokens=3`（覆盖 checkpoint 默认草稿宽度 5）
- 推测解码生效（`/metrics` `spec_decode_num_draft_tokens_total`）：通过
- 前缀缓存：**关闭**（`--no-enable-prefix-caching`），日志确认 `enable_prefix_caching=False`

## 服务就绪情况

- 启动到就绪耗时：`5486` 秒
- `/v1/models` 校验：通过（`max_model_len=1048576`）
- 文本冒烟：通过，原始返回见 `evidence/smoke-text.json`
- KV cache tokens：`5191706`

## 显存占用

四个时点的完整 `nvidia-smi` 原始输出见 `gpu-memory.log`
（测试前 / 服务就绪后 / 测试进行中 / 测试结束且容器清理后）。

## 腾退与恢复

- 本轮开始时无容器运行，未停用或缩容任何 deployment / 版本。
- gdm 已由用户手动停止；GPU 仍残留约 9.7 GiB 驱动泄漏（无进程持有），未执行 `nvidia-smi --gpu-reset`。
- 容器清理由外层流程在两个子轮全部结束后执行，见 `maintenance.log`。

## 测试口径

- 子轮：`peak`；`--rounds 1`；decode 上下文 `8k`；并发 `1,2,4,8,12,16,24,32,48,64,96,128,160,192,256`
- `max_tokens=512`；冷 prefill `8k`；temperature=1；respect EOS；exact `/tokenize` 校准
- `--model-context-limit 1048576`，与实际部署一致；KV budget 取本轮启动日志实际值
- 结果目录：`results-peak-3-ctx8k/`

- 备注：五个 ctx 共用同一服务与 `deployment-mtp3.*` 文件名，trap 收尾时后者被最后一轮覆盖；本文件按 `bench-ctx8k.out` 与 `results-peak-3-ctx8k/manifest.json` 重建。
