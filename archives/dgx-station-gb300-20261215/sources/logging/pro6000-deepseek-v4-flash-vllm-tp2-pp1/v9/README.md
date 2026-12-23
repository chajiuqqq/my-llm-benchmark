# v9：KK TP2 PYNCCL band0

[返回总览](../README.md) · [配置摘要](config.json)

在 v2 的 TP2/GPU0/1/util=0.975 上使用 `ALLREDUCE_MODE=band0`：
保留 B12X 注册，同时设置普通与 fused 两条阈值为 `0KB`，让 TP allreduce 回落 PYNCCL，
避开 v8 的旧 custom allreduce 崩溃路径。KV 仍为 1,288,411 tokens。

五轮有效中位数：**C1=174.1、C8=586.6 tok/s**。与 v2 同批 B12X 的
196.8 / 601.7 相比为 -11.6% / -2.5%（用未四舍五入的 JSON 计算）。
32K 冷预填=9,254，和同批 B12X 的 9,224–9,366 基本接近；冒烟 3/3 PASS。

C2/C4 原始文件实际上各有两次测量：

| 文件 | C2 | C4 |
|---|---:|---:|
| decode.json | 233.5 | 389.6 |
| decode-run2.json | 271.9 | 392.4 |

旧报告只列第一行并写“只有一次扫描”；本版本记录补齐两行，C1/C8 的五轮统计不变。
原始数据在 [experiments/band0/](experiments/band0/)，
对照分析见 [通信报告](../reports/performance-20261011-tp2-pynccl.md)。
本机 TP2 保持 B12X 默认档的证据更好，PYNCCL 在 TP2 上未带来吞吐收益。
