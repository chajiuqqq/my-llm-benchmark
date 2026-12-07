# Qwen3.8-27B / NIM 2.1.0（vLLM 0.31.1.dev20） / GB300 单卡 TP1 PP1

- 主机 `gb3admin`（`172.200.9.163`），1 × NVIDIA GB300 256703 MiB，驱动 595.58.03，无 NVLink。
- 部署：`docker compose`，容器 `nim-qwen38`，镜像
  `tgcr-gz.turing-agi.com/public/nim-base-container/vllm-model-free-nim-spark:3.0.4`
  （digest `sha256:19f6eb58…5b1cb`），`network_mode: host`，NIM 前端 8000 / vLLM 后端 8001。
- 启动参数：`tensor_parallel_size=1`、`pipeline_parallel_size=1`、`max_model_len=262144`、
  `max_num_batched_tokens=16384`、`gpu_memory_utilization=0.92`、BF16、无推测解码；
  KV cache 2,775,958 tokens。

## 轮次

| 目录 | 状态 | 说明 |
|---|---|---|
| `full-20261204` | **已执行但记录不完整** | full 套件 5 轮、并发 1–64、上下文 0/4k/32k/128k/255k。缺时间现场采集、四时点显存、`maintenance.log`、专属 `bench.sh`；32k/128k/255k 与 32k prefill 样本无效。**不得据此出报告或做跨记录对比。** |

详情见 `full-20261204/deployment.md` 与 `full-20261204/deployment.json`。

## 相关部署材料

`deployment/nim-qwen38-gb300/`（compose + nginx `client_max_body_size` 注入脚本）。
注意该目录版本与本轮实际运行版本不一致，差异见
`full-20261204/evidence/deployment-diff.txt`。
