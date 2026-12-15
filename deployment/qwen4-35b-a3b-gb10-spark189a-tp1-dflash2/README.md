# Qwen4-35B-A3B FP8 + DFlash2 on spark189a

部署材料来自 `reports/qwen4-35b-a3b-dgx-spark-community-20261214/sources/preston-fp8/`
的 release/v1.1 快照（commit `a58e86815e862d7aecbb29b45403b79da3627299`）。

| 文件 | 用途 |
|---|---|
| `serve.sh` | Preston 的 vLLM 启动脚本，SHA-256 与来源快照一致 |
| `apply_dflash2_taps.py` | 容器启动时的 DFlash2 运行时补丁，SHA-256 与来源快照一致 |
| `check.py` | Preston 的 9 项功能检查，SHA-256 与来源快照一致 |
| `target-files.json` | target 固定 revision 的文件大小与 LFS SHA-256 |
| `drafter-files.json` | drafter 固定 revision 的文件大小与 LFS SHA-256 |
| `compose.yaml` | 本机固定镜像、权重、缓存与 Preston 环境变量 |
| `deploy.sh` | 容器入口，适配本机离线权重路径后执行原始 `serve.sh` |
| `health.sh` | Compose 健康检查 |
| `source-files.sha256` | 三个来源脚本的固定 SHA-256 |

固定版本：

- 镜像：`vllm/vllm-openai@sha256:d835af2c76ac370346ada7d8e8e61152fbf0a401b03f7732be3039fb49951d67`
- target：`Qwen/Qwen4-35B-A3B-FP8` @ `4d35041fcd017a5608bd83bb65388757919d029c`
- drafter：`RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`

`deploy.sh` 是本仓库的容器入口，只增加本机离线权重路径与路径适配；模型、量化、推测解码、
Engram、KV cache、MoE backend 和在线量化规则均保留 Preston 默认值。
