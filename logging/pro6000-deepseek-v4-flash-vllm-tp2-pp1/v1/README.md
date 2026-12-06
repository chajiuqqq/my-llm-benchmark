# v1：旧 r27 TP3 基线

[返回总览](../README.md) · [配置摘要](config.json)

2026-10-10 基线：旧 r27 镜像，TP3，GPU0/1/2，util=0.88，16 槽，batch=8192，
最大上下文 1,000,000。后续容器快照与日志补确认了 TP3；最初测试报告写“硬件/TP 未确认”
是当时的事实。旧 TP3 因 `unsupported world size 3` 回退 PYNCCL。

单轮 ctx=0：C1/C2/C4/C8/C16 为 **172.1 / 228.0 / 429.1 / 619.4 / 890.9 tok/s**。
C32=940.3 为容量受限窗口（约 16 running + 16 waiting），不能当成满 C32；
8K/32K 冷预填为 7,424 / 10,218 tok/s；KV=1,658,649 tokens。
原始数据与复现脚本在 [experiments/baseline/](experiments/baseline/)，
详细口径见 [基线报告](reports/performance-20261010.md)，
启动日志见 [original-runtime.log](logs/original-runtime.log)。
旧容器与 v2 的混合状态快照在 [deployment-state.json](../v2/experiments/document-five-rounds/deployment-state.json)。
