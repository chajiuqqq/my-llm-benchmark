# v5：KK TP4 PYNCCL

[返回总览](../README.md) · [配置摘要](config.json)

在 v4 的同一组 GPU0/1/2/3 上设置 `ALLREDUCE_MODE=off`，
即 `VLLM_ENABLE_PCIE_ALLREDUCE=0`，TP allreduce 改走 PYNCCL。
util=0.975、调度、DSpark K5 与其他 profile 参数保持一致。
记录的 KV=7,372,544 tokens。

单轮 ctx=0：**C1=211.4、C2=321.0、C8=684.7 tok/s**；C4 未测，
无归属于本配置的冷预填原始结果。C1 相对 v4 的 71.3–77.2 提升约 2.7–3.0 倍。
这里仅一轮，不能当成多轮稳定性结论。

数据在 [experiments/tp-scan/](experiments/tp-scan/)，
分析见 [TP 扫描报告](../reports/tp-sweep.md)。
原放在 `tp4-nccl/prefill-now.json` 的 6,867 tok/s 实际来自端口 48001、
KV 7,167,192 的 NUMA1 配置，已移到 [v7](../v7/README.md)，不归入本版本。
