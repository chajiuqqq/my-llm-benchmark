# NVFP4 验证证据

这里存放启动、健康、功能检查和硬件状态记录；吞吐测试的原始窗口数据存放在 [benchmarks/](../benchmarks/)，结论见 [部署 README](../README.md) 与 [性能报告](../reports/)。

| 目录 | 用途 | 关联记录 |
|---|---|---|
| [checkpoint/](checkpoint/) | 下载文件数量、大小与 safetensors 分片存在性检查 | [checkpoint-validation.json](checkpoint/checkpoint-validation.json) |
| [compatibility/](compatibility/) | 未打补丁的加载失败，以及量化分派检查结果 | [初次失败日志](compatibility/server-initial-attempt.log)、[补丁检查日志](compatibility/check-overlay.log) |
| [oneshot-on/](oneshot-on/) | 首次成功部署：启动与最终日志、smoke、GPU、容器、客户端发现及验证状态 | [首轮验证状态](oneshot-on/validation-status.json)、[首轮报告](../reports/performance-20261013.md) |
| [oneshot-off/](oneshot-off/) | 关闭 oneshot 后的 smoke、GPU、容器及 benchmark runner 日志 | [复测日志](oneshot-off/bench-nvfp4-oneshot-off-ctx-run.log)、[复测报告](../reports/performance-oneshot-off-20261013.md) |

文件名保持原样，JSON、CSV 和日志内容保留测试当时的值。状态和 manifest 中的目录名、远端绝对路径反映历史布局，不代表当前本地归档位置。

[scripts/validate.py](../scripts/validate.py) 今后默认把每次新验证的证据写入 `evidence/runs/<UTC 时间戳>/`，不会覆盖以上历史目录。共享 benchmark runner 的新结果存放在 `benchmarks/` 下的独立批次目录。
