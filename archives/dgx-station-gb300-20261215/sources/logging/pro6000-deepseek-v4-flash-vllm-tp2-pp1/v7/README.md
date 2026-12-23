# v7：KK TP4 NUMA1 util 0.96

[返回总览](../README.md) · [配置摘要](config.json)

在 v6 的 GPU3/4/5/6、端口 48001、TP4/B12X 配置上，
将 util 从 0.975 降为 0.96，避开 GPU6 上已有工作负载的显存占用。
KV=7,167,192 tokens，其余 KK profile 不变。

单轮 ctx=0：**C1/C2/C4/C8=101.9 / 332.6 / 499.0 / 723.7 tok/s**；
32K 冷预填先测 8,204，随后同配置复测 6,867 tok/s。
相对 v4 的跨 NUMA 配置低并发有所恢复，但 C1 仍低于 v5 的 PYNCCL；
GPU 集合与 util 同时变化，不能把全部差异单独归因于 NUMA。

- [experiments/tp-scan/](experiments/tp-scan/)：原 `tp4-numa1-3456/`。
- [experiments/prefill-rerun/prefill-now.json](experiments/prefill-rerun/prefill-now.json)：
  原误放在 `tp4-nccl/`；依据 JSON 的 `server=:48001`、
  `max_total_tokens=7167192` 与报告中的 NUMA1 复测记录归档。
- [TP 扫描分析](../reports/tp-sweep.md)。
