# v8：KK TP2 allreduce off 启动失败

[返回总览](../README.md) · [配置摘要](config.json)

尝试在 v2 的 TP2/GPU0/1/util=0.975 上设置
`ALLREDUCE_MODE=off`（`VLLM_ENABLE_PCIE_ALLREDUCE=0`）。

**启动失败，无性能数据。** 该开关使 TP2 落入旧 custom allreduce 路径，
报 `custom_all_reduce.cuh:164 'invalid argument'`。因此不能照搬 v5 的 TP4 做法。
v9 改用两条带宽同时设为 0 的方式完成 PYNCCL 对照。
证据来自 [通信对照报告](../reports/performance-20261011-tp2-pynccl.md)；
本地未保存该次独立启动日志。
