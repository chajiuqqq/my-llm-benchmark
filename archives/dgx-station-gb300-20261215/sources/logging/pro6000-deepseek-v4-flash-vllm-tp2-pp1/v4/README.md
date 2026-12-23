# v4：KK TP4 B12X 跨 NUMA

[返回总览](../README.md) · [配置摘要](config.json)

在 v2 上将 TP2/GPU0/1 改为 TP4/GPU0/1/2/3（跨 NUMA），
仍用 B12X 默认档、util=0.975，其余 KK profile 不变。KV=7,381,975 tokens。
两次运行配置一致，统一放入本版本。

| 轮次 | C1 | C2 | C4 | C8 | 32K 冷预填 |
|---|---:|---:|---:|---:|---:|
| run1 | 71.3 | 322.3 | 458.6 | 682.3 | 9,643 |
| run2 | 77.2 | 316.9 | 474.7 | 647.7 | 9,443 |

单位 tok/s。相对 v2，KV 容量与 C2–C8 吞吐增加，但 C1 明显下降；
后续 v5 的通信对照表明，B12X 在 world size 4 上的小消息路径是关键影响因素。
原始数据在 [run1](experiments/run1/) / [run2](experiments/run2/)，
分析见 [TP 扫描报告](../reports/tp-sweep.md)。
