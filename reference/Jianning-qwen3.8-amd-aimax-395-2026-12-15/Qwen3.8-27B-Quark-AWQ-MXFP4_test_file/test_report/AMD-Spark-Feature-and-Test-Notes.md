# AMD Spark 推理测试特性与问题记录

更新于 2026-12-15。对象为 AMD Spark（主机 devv-AIImmerse）上的 Qwen3.8-27B 推理部署。本文记录测试现象、复测条件和报告缺项。

## 官方 vLLM 镜像与 Strix 镜像

| 批次 | 检查点与镜像 | 部署条件 | 已记录的结果 |
| --- | --- | --- | --- |
| 早期 AMD Spark | amd/Qwen3.8-27B-Quark-AWQ-MXFP4，官方镜像 vllm/vllm-openai-rocm:latest | ROCm，关闭前缀缓存，启动命令未配置 MTP。使用 AIPerf 0.14.0 发压。 | 短请求 C1 明显偏慢。计划 50、已发 47、成功 46。1 条在途请求连续 600 秒无进展后被取消，另有 3 条未发。该中止轮次的工具统计为 1.92 输出 token/s。 |
| 早期 NVIDIA DGX Spark | Qwen3.8-27B-NVFP4，官方镜像 vllm/vllm-openai:latest | CUDA，按重启后的配置记录，关闭前缀缓存。使用 vLLM Bench Serve 发压。 | 短请求 C1 成功 50/50，整轮耗时 1135.08 秒，工具统计为 11.28 输出 token/s。 |
| 后续 AMD Spark | Qwen3.8-27B-Quark-AWQ-MXFP4，ghcr.io/asf0/strix-vllm:0.2.0 | TP=1，GPU 内存预算比例 0.8，上下文上限 16384，调度序列上限 64，开启前缀缓存，MTP 推测 3 个 token。后续 test_log 对应此配置。 | 短请求 C1 成功 50/50，整轮耗时 1023.94 秒，输出 12.50 token/s。短请求和 1K 长请求共完成 10 档、380 条，完成档的请求错误率均为 0%。 |

早期两端的检查点量化、后端、发压工具和实际完成量均有差异。以上是各套部署各自测试窗口的记录。后续测试中，Strix 部署速度更快，短请求也跑完了整轮。官方 AMD 镜像与 Strix 镜像尚未做同条件 A/B 对照，提速幅度和原因待验证。前缀缓存、MTP、引擎构建和执行内核均可能影响结果。Strix 项目资料可帮助定位优化路径，实际启用的内核应以本批容器启动日志为准。  
[早期 C1 对比 PDF](<../NV$AMD_spark_comparison/Qwen3.8-27B_AMD-NVIDIA_性能对比.pdf>) · [早期对比口径和部署命令](<../NV$AMD_spark_comparison/AMD Quark-AWQ-MXFP4 与 NV NVFP4 压测可比性说明.md>) · [后续部署与测试命令](<../deploy&test_command/Qwen3.8-27B-AMD_部署与测试命令.md>) · [Strix 项目说明](https://github.com/asf0/libstrix)

### Strix 批次的表现

| 负载 | 输入 / 输出上限（token） | 并发与每档请求数 | 实测结果 |
| --- | ---: | --- | --- |
| 短请求 | 77 / 256 | C1、C2、C4、C8、C16、C32，各 50 条 | 300/300。C32 总输出吞吐最高，为 89.35 token/s。相较 C16，端到端 P99 从 67.48 s 升至 105.28 s，平均每用户输出从 5.49 降至 3.77 token/s。 |
| 1K 长请求 | 1024 / 1024 | C1、C2、C4、C8，各 20 条 | 80/80。C8 总输出吞吐为 46.72 token/s，端到端 P99 为 226.15 s。 |

按 UTC+8 记录，这 10 档正式发压覆盖 2026-12-14 23:16:29.884 至 2026-12-15 00:57:24.561。复核时确认镜像为 Strix 0.2.0、vLLM 为 `0.35.0.dev0+strix.g5cb4fb97c6`，PyTorch 为 `2.14.0+rocm10.1.0`。各档输入输出总量和延迟分位见测试报告。  
[后续测试报告](<Qwen3.8-27B-Quark-AWQ-MXFP4测试报告.md>) · [性能图](<Qwen3.8-27B-Quark-AWQ-MXFP4性能图.png>) · [总日志](../test_log/run.log) · [1K C8 日志](../test_log/long/long-c8.log)

## AMD Spark 的统一内存

RDNA 3.5 APU 的 CPU 和集成 GPU 共用物理 RAM。BIOS 固定预留与 Linux 动态映射都来自同一物理内存池，容量统计不能把系统 RAM、VRAM 和 GTT 相加。  
[AMD RDNA 3.5 内存优化文档](https://rocm.docs.amd.com/en/latest/reference/system-optimization/rdna3-5.html#memory-settings)

| 概念 | 在这台 APU 上的含义 |
| --- | --- |
| UMA carve-out / BIOS Dedicated VRAM | 固件为 GPU 固定预留的系统内存，通常会减少 Linux 可管理的内存。确认实际预留值应看 BIOS、固件或可用的 UMA carve-out 查询。 |
| GTT | 用户态 GPU 工作负载可映射的系统内存范围。内存按需分配，实际可用量受 Linux 可管理容量、系统余量及其他进程占用影响。 |
| TTM | Linux 内核的显存管理机制，pages_limit 以页数表示 GPU 可映射的系统内存上限。 |
| GART | 主要服务于驱动的 GPU 地址映射。用户进程的共享内存容量重点看 GTT 及相关限制。 |

2026-12-08 的内存记录显示，用户确认安装了 128 GB，Linux MemTotal 为 61.43 GiB、MemAvailable 约 58 GiB，TTM/GTT 上限为 30.71 GiB。AMD SMI 当时显示 TOTAL_VRAM 65536 MB、TOTAL_GTT 31450 MB。物理安装容量与 Linux 可管理容量的差值原因待查，TOTAL_VRAM 不能单独用来确认 BIOS 预留了 64 GB。以上是 12 月 8 日的历史采样。12 月 15 日在 devv 复核时，Linux MemTotal 已为 122.69 GiB，TTM 上限为 26,214,400 页（4 KiB／页，100 GiB）。BIOS 实际固定预留和测试窗口内的实时内存用量仍待核实。  
[现场内存记录](<../../新建 文本文档.txt>) · [AMD SMI CLI 文档](https://rocm.docs.amd.com/projects/amdsmi/en/latest/how-to/amdsmi-cli-tool.html)

AMD 建议减小固件固定预留，并结合系统内存与工作负载提高 TTM/GTT 上限。0.5 GB 固定预留和 100 GB TTM 是现场记录中的目标配置。AMD 的 100 GB 示例基于工具显示约 125.65 GB 系统内存。应先确认 BIOS/SMBIOS 的识别容量、UMA 预留与 Linux 可管理内存，再依据系统余量评估该目标。  
[AMD 共享内存设置与示例](https://rocm.docs.amd.com/en/latest/reference/system-optimization/rdna3-5.html#configuring-shared-memory-limits-on-linux)
