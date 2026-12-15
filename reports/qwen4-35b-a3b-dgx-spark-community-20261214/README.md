# Qwen4-35B-A3B DGX Spark 社区优化方案整理

整理日期：2026-12-14（America/New_York）。

本目录整理用户指定的四个公开来源，**没有下载模型、拉取镜像或重跑任何测试**。所有性能与质量数字均为原作者自报
（reported / not independently reproduced），保留原始指标口径；「未公布」「未运行」不表示零或失败。

![四套社区方案优化路径与单用户最高吞吐横向梳理](optimization-landscape.png)

暖色精简版：[PNG](optimization-landscape.png) · [可编辑 HTML](optimization-landscape.html) ·
[数据 JSON](optimization-landscape.json) · [完整深色 SVG](optimization-landscape.svg)。
PNG 保留四套方案的峰值吞吐、生成方式、量化范围和质量取舍；详细部署参数见各方案报告。

## 结论速览

- **官方 FP8、功能与质量证据较完整**：选 Preston FP8 方案。默认实测 agent 80.4 tok/s、4 路合计 160.4 tok/s、
  8 路合计 206.1 tok/s；质量 gate 为 35/38，与 stock FP8 对照相同。
- **vLLM、兼容性与低运维成本优先**：选 Preston NVFP4 方案的 standard 模式。agent 106.5 tok/s、
  4 路合计 219.0 tok/s、8 路合计 293.2 tok/s，支持图像、工具调用和完整推理模式。
- **单请求速度优先、愿意维护源码引擎**：选 Tony TensorFold。`head` 是更稳妥的速度/精度折中；
  `fast-plus` 最快，但 400 题无思考算术从 stock 的 237/400 降至 206/400。
- **1M 上下文或双 Spark 扩展优先**：选 cfkydev。唯一明确报告完整 1M（1,048,576）上下文验证的来源，
  同时提供 SM121 kernels、SGLang lossless pack 和 TP=2 RoCEnante；复现复杂度也最高。

## 四套方案

| 方案 | 定位 | Checkpoint / 精度 | 引擎与镜像 | 代表性能（作者自报） | 质量证据 |
|---|---|---|---|---|---|
| [cfkydev NVFP4 DGX Spark](cfkydev-nvfp4.md) | 单机 1M / 双机 TP=2 | `cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark`；NVFP4 + Tier-1 FP8 | SGLang；`lmsysorg/sglang:qwen4` + 随 checkpoint 附带的 SM121/lossless patches | 1×：768-tok decode Code 219.5 tok/s；2×：280.6 tok/s；2× C8 合计 847.9 tok/s | teacher-forced KLD、top-k agreement、PPL；1M needle + port recall 5/5；不是通用 benchmark 分数 |
| [Preston FP8 vLLM](preston-fp8-vllm.md) | 官方权重、FP8-only、质量优先 | `Qwen/Qwen4-35B-A3B-FP8` + RadixArk DFlash2 | vLLM Compose；`vllm/vllm-openai:qwen4-arm64-cu132`，固定 digest | agent 80.4 tok/s；C4 合计 160.4；C8 合计 206.1；100K prompt 92.9 tok/s | gate 35/38，与 stock FP8 相同；9/9 功能检查、8/8 真实工具调用；temperature 0 并非 bit-exact |
| [Preston NVFP4 vLLM](preston-nvfp4-vllm.md) | 通用默认、低维护成本 | RadixArk NVFP4 + DFlash2；standard 在线量化 dense 层 | vLLM Compose；与 FP8 方案相同镜像 digest；可选 Hibana fast 模式 | standard agent 106.5 tok/s、C8 293.2；fast agent 195.8、C8 320.3 | standard 不低于 v1.0.0；fast 长列表复制 28/40，弱于 standard 的 8/10；不同引擎，非严格全功能等价 |
| [Tony FP8/NVFP4 多引擎](tony-dgx-spark.md) | 单请求极限速度、上下文/KV 调优 | 官方 FP8 或 RadixArk NVFP4 + DFlash2；TensorFold MXFP8 衍生 checkpoint | vLLM Docker、SGLang venv、TensorFold 源码构建 | TensorFold `head`：AB 1 路 60.6–61.8、4 路 138.4；`fast-plus`：78.22、166.43；perf 8 路 223.3 | lossless 48/48 byte-identical；MXFP8 `fast-plus` 16/16、128K needle 3/3，但无思考算术 206/400 |

## 不能直接排名

1. **负载不同**：Preston 的 agent 是多轮工具调用；Tony 主要是 thinking-off 的 512-token 输出；cfkydev 混合了
   code/math/JSON/prose。只有明确注明同一 client、同一输出长度和同一并发的数字才能直接比较。
2. **“lossless”含义不同**：Preston FP8 的 gate 对照是 stock FP8，不是 BF16；Tony lossless 只表示与同权重
   TensorFold plain decode byte-identical；cfkydev 的 lossless 指运行期优化，但 checkpoint 本身已经量化。
3. **KV 数字不是同一含义**：有的是 token pool，有的是“按 256K 上下文可容纳的请求数”，有的引擎采用固定
   per-stream 窗口。双 Spark 的 TP=2 pool 更不能直接与单机 pool 对比。
4. **镜像 tag 不等于构建版本**：`qwen4` 是可覆盖 tag。Preston 固定了 digest；cfkydev 和 Tony 的部分来源只写 tag。
   本目录在索引中分别标明，不能把不同 digest 的结果当作严格可复现实验。

## 文件与证据

- [`INDEX.md`](INDEX.md)：固定 revision、镜像 digest、原始 benchmark 文件与链接索引。
- [`sources/`](sources/)：抓取时的来源快照，包含 README、配置、关键启动脚本、原始 A/B JSON、TF 实验结果和许可证。
- [`comparison.csv`](comparison.csv)：机器可读摘要；`quality_status` 区分“有分数量化/行为测试”和“仅功能检查”。

## 后续复测建议

1. 先统一 client、512-token 输出、thinking 开关、采样参数、并发定义、冷/热缓存和统计轮数。
2. 首轮只测四个可维护代表：Preston FP8、Preston NVFP4 standard、Tony TensorFold `head`、cfkydev 1×。
3. `fast-plus` 与 cfkydev 2× 单独测，不混入默认排名；前者需要精度专项，后者需要 RoCE 与双机运维。
4. 本仓库自测必须另建合规的 `logging/` 记录，现场采集 `deployment.md`、`deployment.json` 和四时点
   `gpu-memory.log`，再更新站点数据库；社区数字不能替代本仓库实测记录。
