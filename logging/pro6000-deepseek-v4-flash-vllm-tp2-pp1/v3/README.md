# v3：KK TP3 启动失败

[返回总览](../README.md) · [配置摘要](config.json)

在 v2 的 KK profile 上改为 TP3、GPU0/1/2，其余沿用 util=0.975、
8 槽、batch=4096、1,048,576 上下文。

**启动失败，无性能数据及 KV 容量实测。** 模型注意力头数为 64，不能被 TP=3 整除：
`Total number of attention heads (64) must be divisible by tensor parallel size (3)`。
旧 r27 的 TP3 能启动，不能据此推断 KK 镜像也能启动。
证据来自 [TP 扫描记录](../reports/tp-sweep.md)；本地未保存该次独立启动日志，
因此这里保存配置摘要与报告来源，不补造实验数据。
