# 历史辅助文件

本目录保存部署过程中的历史辅助配置与图表；NVFP4 当前配置、调优记录和结果入口见 [部署 README](../README.md)。

- [original-compose.yaml](original-compose.yaml)：部署 NVFP4 前保存的另一 checkpoint 的 Compose 快照，仅作历史参考。启动 NVFP4 使用根目录的 [compose.yaml](../compose.yaml)。
- [original-comparison/](original-comparison/)：首轮历史对比图的 [HTML](original-comparison/original-vs-nvfp4.html)、[PNG](original-comparison/original-vs-nvfp4.png) 和 [数据来源 JSON](original-comparison/original-vs-nvfp4.data.json)。图表保留原始测量值，其来源路径已更新为当前本地布局。

这些存档不作为 NVFP4 oneshot-off 调优结果的入口。NVFP4 自身前后对比见 [README 的短提示性能表](../README.md#nvfp4关闭-oneshot-前后的短提示性能)。
