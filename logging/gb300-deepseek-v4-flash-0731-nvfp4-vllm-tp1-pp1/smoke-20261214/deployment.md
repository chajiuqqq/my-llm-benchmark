# 部署记录：DeepSeek-V4-Flash-0731-NVFP4 / vLLM 0.34.0 / GB300 TP1 PP1 / smoke-20261214

**本轮为部署验证轮，不是性能测试轮**：目的是确认未修改的上游镜像可直接加载本 checkpoint。
性能数据见 `baseline-20261214` 及之后各轮。

## 测试时间

- 服务启动：`2026-12-14T16:38:00+08:00`
- 服务就绪：`2026-12-14T16:56:42+08:00`（约 19 分钟，`init engine` 664.69 s，其中 JIT warmup 306.61 s）
- 容器清理：`2026-12-14T16:57:59+08:00`

## 部署方式

- `docker run`，`--network host`，容器 `ds4-0731-nvfp4-gb300-tp1`，端口 8000
- 镜像 `docker.1ms.run/vllm/vllm-openai:latest`（arm64，digest `sha256:20fdb089…`），**上游未修改，未打任何补丁**
- 启动脚本 `deployment/ds4-0731-nvfp4-gb300-tp1-start.sh`

## 主机与硬件

- 主机 `gb3admin`（aarch64），1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，无 NVLink

## 权重与离线

- `/data/DeepSeek-V4-Flash-0731-NVFP4`，bind mount 只读，163.49 GiB
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`

## 关键启动参数（取自 server.log）

| 参数 | 实际值 |
|---|---|
| TP / PP | 1 / 1 |
| `max_model_len` | 1048576 |
| `max_num_seqs` | 24 |
| `max_num_batched_tokens` | 8192 |
| `gpu_memory_utilization` | 0.90 |
| KV dtype | `fp8_ds_mla` |
| attention backend | `FLASHMLA_SPARSE_DSV4`（自动选中） |
| KV block size | 256 |
| 权重 offload | 无（163.49 GiB 全部常驻 GPU） |
| 推测解码 | 无 |

## 服务就绪情况

- `/v1/models`：通过，`id=DeepSeek-V4-Flash-0731-NVFP4`，`max_model_len=1048576`
- 文本冒烟：通过，`17*19` → `323`（带 reasoning，36 tokens），见 `smoke-text.json`
- KV cache tokens：**6,548,103**（`Available KV cache memory: 67.14 GiB`）

## 显存占用

三个时点的完整 `nvidia-smi` 输出见 `gpu-memory.log`
（服务启动前 / 服务就绪后 / 容器清理后）。本轮无测试进行中时点。

| 时点 | GPU0 已用 |
|---|---:|
| 服务启动前 | 9727 MiB |
| 服务就绪后 | 238181 MiB |
| 容器清理后 | 9729 MiB |

## 腾退与恢复

- 本轮开始时无容器运行，未停用或缩容任何 deployment / 版本。
- 容器 `docker stop` + `docker rm`，exit=0；GPU 回到 9729 MiB 基线。
- 详情见 `maintenance.log`。

## 结论

**未修改的上游镜像可直接加载本 checkpoint。** 此前为 DeepSeek-V4.1-Flash 制作的
MXFP4 Engram 补丁（vllm-project/vllm#61530）只针对 V4.1；0731 权重里没有 Engram 表，
不需要补丁。

实测显存账：weights+non-torch 155.09 GiB、peak activation 2.32 GiB、CUDAGraph 3.57 GiB，
固定开销 160.98 GiB（64.5% of 249.5 GiB）。
