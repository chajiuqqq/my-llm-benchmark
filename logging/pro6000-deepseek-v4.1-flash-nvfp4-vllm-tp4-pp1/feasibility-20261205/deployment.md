# DeepSeek-V4.1-Flash-NVFP4 / TP4 可行性验证

测试开始：2026-12-05T12:21:18+00:00
测试结束：2026-12-05T12:28:49+00:00
退出码：work_exit=4 restore_exit=0

## 部署

| 项 | 值 |
|---|---|
| 部署方式 | docker run，容器 `ds41-nvfp4-tp4-feas-1205` |
| 镜像 | `sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` |
| 端口 | `127.0.0.1:48165:8000` |
| GPU | `device=2,3,4,5` |
| overlay | quant_config.py -> vllm/models/deepseek_v4_1/quant_config.py (NVFP4 专家层) |

## 主机与硬件

| 项 | 值 |
|---|---|
| 主机 | `aiserver03` / `10.10.80.30` |
| 卡型 | NVIDIA RTX PRO 6000 Blackwell Server Edition × 4（96GB） |
| 驱动 | 580.178.04 |
| NVLink | 无（PCIe） |
| NUMA | GPU 2,3,4,5 同属 NUMA node 1（CPU 16-31,48-63） |

## 权重与离线

| 项 | 值 |
|---|---|
| 路径 | `/data2/DeepSeek-V4.1-Flash-NVFP4` |
| 挂载 | 只读挂载到 /models/DeepSeek-V4.1-Flash-NVFP4 |
| 磁盘大小 | 399.52 GiB（Engram 97.57 GiB + 其余 301.95 GiB） |
| 量化 | NVFP4（group_size 16，expert_dtype fp4），Engram embed 为 mxfp4 |
| 离线 | HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1 |

## 关键启动参数（取自 server.log）

| 项 | 值 |
|---|---|
| TP / PP | 4 / 1 |
| 上下文上限 | 131072 |
| 槽位 max_num_seqs | 128 |
| max_num_batched_tokens | 4096 |
| 显存利用率 | 0.95 |
| KV dtype | fp8 |
| 推测解码 | dspark --draft-tokens 7 --adaptive-verification=true --adaptive-verification-cost-scale 0.5 |
| Engram | --engram-table-memory ram |
| B12X autotune | 0 |
| oneshot | VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0, ..._FUSED_ADD_RMS_NORM_MAX_SIZE=0 |
| all-reduce 日志 | algorithm=oneshot, one-shot max=0, fused max=0, two-shot bf16 max=off, DMA min=6291456 |

## 服务就绪

| 项 | 值 |
|---|---|
| 启动到就绪 | None 秒 |
| /v1/models 校验 | False |
| 冒烟生成 | False |
| KV cache | None tokens |
| 131072 上下文最大并发 | Nonex |

## 显存占用（每卡）

| 项 | GiB |
|---|---:|
| 权重（Model loading） | None |
| 权重 + non-torch | None |
| 峰值激活 | None |
| CUDA Graph | None |
| KV cache（推算） | None |
| 启动时可用 | None |
| 目标利用率 | None |

## Engram 主机内存

- 映射总量：188.83 GiB（TP4）
- 每 rank 每层：23.6 GiB
- Engram 表走主机 RAM，不占显存

## 显存采样

四个时点的 `nvidia-smi` 原始输出见同目录 `gpu-memory.log`，每份带时间戳。

## 腾退与恢复

- 停用的 singlenodedeployment：d-705400127-v1、d-769001443-v1、d-705400127-v2、d-769001443-v2
- 缩容的 deployment：无
- 未受影响：cg-tenant/d-20（固定 GPU0）

恢复结果：

```
cg-local                  d-705400127                                             1/1     1            1           2m19s
cg-local                  d-769001443                                             1/1     1            1           2m19s
cg-tenant                 d-20                                                    1/1     1            1           18d
```

## 证据文件

| 文件 | 内容 |
|---|---|
| `server.log` | 服务启动日志（显存分解、KV、TP/PP、槽位） |
| `gpu-memory.log` | 四个时点 nvidia-smi 原始输出 |
| `maintenance.log` | 脚本全流程输出 |
| `deployment.json` | 机器可读部署记录 |
| `models.json` / `smoke.json` | /v1/models 与冒烟生成 |
| `quick/` | 快速吞吐验证（C1/C8/C32 单轮） |
