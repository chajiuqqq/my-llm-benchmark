# 10.10.80.30:48000 DeepSeek 快速性能测试

日期：2026-10-10。目标模型由 `/v1/models` 返回为 `DeepSeek-V4-Flash-0731`，不是上一台部署的 `DeepSeek-V4.1-Flash`。

归档说明：本报告保留首次远程测速时的口径；后续容器快照确认这是旧 r27 的 TP3 配置，
配置与启动证据见 [v1 说明](../README.md)。

## 口径与环境

使用上一轮同一版本的 `/opt/lil/bench/llm_decode_bench.py` v0.7.9，从镜像复制到当前工作机 `/tmp/ds-endpoint-bench-client-20261010/` 运行。上一轮服务器不能访问该内网地址，本轮客户端使用当前工作机，因此 TTFT 包含工作机到目标接口的网络传输。

- temperature=1，max_tokens=8192，respect EOS，其他采样设置沿用目标服务默认值。
- 预热 15 秒；C1/2/4/8/16 每项全并发就绪后测 30 秒。C32 等待 60 秒未达到目标并发，随后保留其容量受限窗口。
- context=0 表示不追加填充上下文；实际每请求输入约 144 tokens。
- 稳态 TPS 由 OpenAI continuous usage completion_tokens 计数，Prometheus 用于调度与计数验证。到窗口结束终止长输出，未测完整请求完成时间。
- 每个 decode 等级只测一轮；每项 TTFT 样本数较少，C1 只有一个请求。不是五轮中位数或稳定的高分位延迟评估。
- 单并发冷 prefill，每个长度测约 30 秒；通过 `/tokenize` 校准 8192/32768 tokens，usage 额外包含两个特殊 tokens。唯一前缀避免重复前缀缓存加速。
- 未修改目标服务配置、驱动、时钟或部署。未登录目标主机，其 GPU 型号、卡数、TP 和完整启动参数尚未确认。

API 指标报告 vLLM `0.11.2.dev280+gilded.gnosis.v20.vllm966d57c.sibbbdccc.fi801d57a.cu132.20260803.r27`，最大上下文 1000000，共享 KV 1658649 tokens，cache dtype fp8，GPU memory utilization 0.88，prefix caching 开启，并暴露推测解码计数。镜像测试脚本中的本地 NVIDIA/P2P 启动诊断属于客户端，不能用于描述远端服务器硬件。

## 稳态输出

| 请求并发 | 合计 TPS (tok/s) | 合计/并发 (tok/s) | TTFT p50 (s) | TTFT p90 (s) |
|---:|---:|---:|---:|---:|
| 1 | 172.1 | 172.1 | 0.568 | 0.568 |
| 2 | 228.0 | 114.0 | 0.808 | 1.051 |
| 4 | 429.1 | 107.3 | 1.141 | 1.479 |
| 8 | 619.4 | 77.4 | 1.667 | 2.016 |
| 16 | 890.9 | 55.7 | 2.046 | 2.048 |
| 32 | 940.3（容量受限） | 不报告 | 不完整 | 不完整 |

合计/并发是吞吐均摊值，不是每请求速度的分位数，也不包含 TTFT。

32 请求窗口的实际调度状态始终约 16 running / 16 waiting。脚本标记 `capacity_limited=true`、`underfilled=true`、`warmup_timed_out=true`，有效同时运行并发为 16，不能将 940.3 TPS 称作满 C32 的性能。本次观察到的有效运行上限约 16；尚未从启动参数确认具体限制来源。

C32 原始 JSON 的 TTFT p50=1.487 秒，仅统计已出 token 的 16 个请求；另 16 个排队请求没有产生有效 TTFT 样本。因此该数值不代表全部 32 请求的中位数，不用于对比 C16 延迟。

C1–C16 无错误、循环输出、容量受限或预热超时标记，平均等待队列为 0。C2 的 server running 最大值为 3、平均为 2.2，而测试只启动 2 路流，说明存在额外服务器活动或统计边界影响；该窗口保留，不声称是完全隔离的服务器负载。主表 TPS 来自测试客户端自己的 token 计数。

推测解码的有效输出长度约 2.64–2.78 tokens/估算 engine step，输出速度同时受执行成本及草稿接受率影响。这是 benchmark 从计数器推导的统计，不是 profiler 的直接执行步数测量。

## 冷预填充

| 名义输入长度 | 实际输入 tokens | TTFT (s) | 输入 tokens / TTFT (tok/s) | 样本数 |
|---:|---:|---:|---:|---:|
| 8K | 8194 | 1.104 | 7424 | 25 |
| 32K | 32770 | 3.207 | 10218 | 9 |

这是包含网络、服务开销及第一 token 前处理的 client prefill 指标，不是纯 GPU 内核速度；未取得单独的 Prometheus prefill validation 样本。

## 结论与数据

当前接口短提示单请求输出约 172 TPS；C8 合计约 619 TPS，C16 约 891 TPS；更多请求主要形成排队。本轮结束后 `/health` 成功，指标恢复 0 running / 0 waiting。

与上一台 V4.1 的对比应保留模型、服务版本、硬件未知和客户端网络路径差异，不能据此作纯硬件性能判断。

原始文件在 [../experiments/baseline/](../experiments/baseline/)：
`decode.json`、`prefill.json`。其中的 `bench.sh` 保存复现命令，
可用第一个参数指定同版本 benchmark 脚本，第二个参数指定新的结果目录。
