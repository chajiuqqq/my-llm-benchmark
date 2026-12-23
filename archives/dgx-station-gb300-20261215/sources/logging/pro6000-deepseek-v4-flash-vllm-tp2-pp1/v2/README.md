# v2：KK TP2 B12X 文档配置

[返回总览](../README.md) · [配置摘要](config.json)

将 v1 的旧镜像/TP3 切换到固定 KK 镜像/TP2；GPU0/1，util=0.975，
8 槽，batch=4096，最大上下文 1,048,576，B12X 默认通信路径，KV=1,288,411。
配置解析、镜像契约、启动日志、遥测与原始五轮都保存在同一实验子目录。

| 实验批次 | C1 | C2 | C4 | C8 | 32K 冷预填 | 取数方式 |
|---|---:|---:|---:|---:|---:|---|
| 文档五轮 | 182.3 | — | — | 600.1 | 11,131 | 五轮中位数 |
| TP 扫描 | 192.5 | 259.8 | 387.1 | 604.9 | 11,075 | 单轮 |
| B12X 同批对照复跑 | 196.8 | — | — | 601.7 | 9,366 / 9,228 / 9,224 | C1 五轮，C8 四轮有效样本中位数 |

单位均为 tok/s。B12X 复跑第三轮 C8=602.4 带 `capacity_limited` /
`warmup_timed_out`，保留原始文件但不进入有效中位数；各批次分开比较，
避免把时段漂移误当配置优化。五轮 C1/C8 中位数相对 v1 为 +5.9% / -3.1%，
同时少用一张卡；镜像与调度参数一起变化，不能单独归因于 TP。

- [experiments/document-five-rounds/](experiments/document-five-rounds/)：原 `tp2-kk/`。
- [experiments/tp-scan/](experiments/tp-scan/)：原 `tp-sweep/tp2/`。
- [experiments/b12x-rerun/](experiments/b12x-rerun/)：原 `tp-sweep/tp2-b12x-rerun/`。
- [详细报告](reports/performance-20261011-tp2.md)与[通信后端对照](../reports/performance-20261011-tp2-pynccl.md)。
