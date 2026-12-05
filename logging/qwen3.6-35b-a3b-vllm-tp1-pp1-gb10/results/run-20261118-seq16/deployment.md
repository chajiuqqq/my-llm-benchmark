# Qwen3.6-35B-A3B · GB10 · seq16 历史部署记录

本轮为 2026-11-18 既有归档。`manifest.json` 记录的生成时间为 `2026-11-18T06:03:35.782596Z`。脚本起跑和全部轮次结束的现场时间缺失。

单卡 NVIDIA GB10，驱动 580.178.04。Docker 容器 `nim-qwen3.6-35b-a3b-spark` 在 8000 端口提供 NIM / vLLM 服务。[本轮启动日志](../../evidence/seq16-startup.log) 记录 TP1、PP1、上下文 262144、16 槽、每批 8192 token、显存利用率 0.6、KV dtype `auto`、MTP 2 和 3,932,160 个 KV cache token。[原报告](../../REPORT.md) 记录了 NVFP4-Fast checkpoint 和配方变更。

`gpu-telemetry.csv` 保留测试期间的连续遥测。四时点 `nvidia-smi`、本轮镜像 digest、腾退恢复记录和独立冒烟结果均缺失。本轮作为历史证据保存，完整性状态见同目录 `deployment.json`。
