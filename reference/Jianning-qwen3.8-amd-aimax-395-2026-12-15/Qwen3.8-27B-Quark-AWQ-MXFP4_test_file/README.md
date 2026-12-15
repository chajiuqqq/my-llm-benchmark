# Qwen3.8-27B-Quark-AWQ-MXFP4 测试资料

记录 AMD Spark（`devv-AIImmerse`）上的部署与 AIPerf 压测。主批次于 2026-12-14 23:16 至 2026-12-15 00:57（UTC+8）运行，使用 `strix-vllm:0.2.0`、vLLM `0.35.0.dev0+strix.g5cb4fb97c6` 和 ROCm 10.1.0 构建。短请求与 1K 长请求共 **380/380 条成功，10 档错误率均为 0%**。

| 负载 | 配置输入 / 输出上限（token） | 并发档位 | 最高总输出吞吐 |
| --- | ---: | --- | ---: |
| 短请求 | 77 / 256 | 1、2、4、8、16、32 | 89.35 token/s（C32） |
| 1K 长请求 | 1024 / 1024 | 1、2、4、8 | 46.72 token/s（C8） |

总输出吞吐包含推理 token。早期 NVIDIA/AMD 对比采用两端的官方 vLLM 镜像，两端的量化、发压工具与完成量不同。官方 AMD 镜像与 Strix 的同条件对照尚未进行。

## 文件入口

- **结果**　[测试报告](test_report/Qwen3.8-27B-Quark-AWQ-MXFP4测试报告.md) · [性能图](test_report/Qwen3.8-27B-Quark-AWQ-MXFP4性能图.png) · [AMD Spark 特性记录](test_report/AMD-Spark-Feature-and-Test-Notes.md)
- **复现**　[部署与测试命令](<deploy&test_command/Qwen3.8-27B-AMD_部署与测试命令.md>) · [AIPerf 脚本](<deploy&test_command/amd_aiperf_test.sh>)
- **日志**　[总日志](test_log/run.log) · [短请求](test_log/short/) · [1K 长请求](test_log/long/)。每档各有一份 `.log` 和一份控制台汇总。
- **早期对比**　[NVIDIA/AMD 对比 PDF](<NV$AMD_spark_comparison/Qwen3.8-27B_AMD-NVIDIA_性能对比.pdf>) · [可比性说明](<NV$AMD_spark_comparison/AMD Quark-AWQ-MXFP4 与 NV NVFP4 压测可比性说明.md>)
