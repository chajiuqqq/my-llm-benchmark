# v6：KK TP4 NUMA1 util 0.975 启动失败

[返回总览](../README.md) · [配置摘要](config.json)

以 v4 的 B12X 默认配置为基础，将 TP4 整体移到 NUMA1 的 GPU3/4/5/6，
端口改为 48001，util 保持 0.975。

**启动失败，无 TPS/KV 实测。** GPU6 上已有 ComfyUI 占用约 842 MiB，
日志摘录为 `Free memory on device cuda:3 (92.29/94.97 GiB) ... less than 0.975`。
后续降低 util 到 0.96 后成为独立版本 v7。
证据来自 [TP 扫描记录](../reports/tp-sweep.md)；本地没有该次独立启动日志。
