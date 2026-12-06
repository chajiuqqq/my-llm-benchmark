# 跨硬件对比口径检查表

整理日期 2026-12-06。适用于同一模型在不同硬件/来源间的性能对比。
来源依据：本次三方对比（[`cross-hardware-table.md`](cross-hardware-table.md)）实际踩到的坑，
以及 GPUwerk 归纳的「同硬件数字互相矛盾」七因素与 Millstone 方法论。

## 怎么用

1. 每加一份新硬件数据，照 §1 逐项填表。
2. **§2 是硬门槛**：这些项不一致，两组数字**不能相减**，只能各自披露或改比形状（§4）。
3. **§3 必须披露**：无法统一，但必须写清，否则读者会按自己的假设去比。
4. 引用时连口径一起写；缺失项写 `-` 或「未公布」，**不要补 0，不要估算**。

## 1. 记录卡（每份数据填一遍）

```
来源：<站点/报告名 + URL>
抓取日期：<YYYY-MM-DD>
是否本人实测：<是 / 否，第三方 reported>
硬件：<型号 + 卡数 + 显存/内存类型>
驱动 / CUDA：<版本>
模型 checkpoint：<repo>@<revision/digest>
权重精度：<NVFP4 / FP8 / AWQ / GGUF Q4...>
KV cache dtype：<FP8 / 全精度 / auto / 未公布>
引擎：<vLLM x.y.z / llama.cpp build / SGLang / TRT-LLM>
kernel / 后端：<FlashInfer / CUTLASS / Triton / marlin...>
推测解码：<无 / MTP draft N / EAGLE>  接受长度：<x.xx tok/step>
上下文上限 max_model_len：<N>
并发槽位 max_num_seqs：<N>
前缀缓存：<开 / 关>
输入长度：目标 <N>，实测 <N tokens>
输出长度：max_tokens <N>，EOS <放行 / 关闭>
采样：temperature <x>，是否 ignore_eos
轮数与聚合：<单轮 / N 轮均值 / 跑到吞吐收敛>
统计窗口：<稳态窗口 Ns / 全程 wall time>
吞吐是否计 prompt tokens：<是 / 否>
并发语义：<同时活跃请求 / 槽位>，每槽可服务用户数
客户端位置：<loopback / 局域网 / 远端>
卡上其他负载：<无 / 有>，证据 <持有者请求日志 / nvidia-smi>
测试日期：<YYYY-MM-DD>
```

## 2. 必须一致才能相减（硬门槛）

这几项不一致时，数字之间的差距**不能归因给硬件**。

| # | 项目 | 为什么 | 本次实例 |
|---|---|---|---|
| 2.1 | **MTP draft token 数** | drafting 让每步产出多 token，直接乘在单路速度上 | 我 2 vs GPUwerk 3 → 73.0 / 82.0 / 120.0 三档 |
| 2.2 | **实际输入 tokens**（非目标标签） | 按字符估算可偏差 20% 以上 | 我 256K 档目标 252,928、实测 248,180（-1.88%） |
| 2.3 | **输出长度 + EOS 是否放行** | 输出短则 prefill 占比被放大；关闭 EOS 保证长度固定 | 我 8192+放行 vs GPUwerk 512 vs Millstone 1024+关闭 |
| 2.4 | **统计窗口定义** | 稳态窗口只含纯 decode；全程 wall 含 prefill、ramp-up、收尾 | 我 8 并发 302.4（稳态）vs GPUwerk 235.5（全程），**+28% 是口径不是性能** |
| 2.5 | **吞吐是否计 prompt tokens** | 同一行可差约 3 倍 | GPUwerk 纯生成 1,078 vs 含 prompt 3,235 tok/s |
| 2.6 | **前缀缓存开/关** | 对 TTFT 是数量级差异 | 我 128K 热前缀 2.42 s vs 冷 Prefill 47.955 s（约 20×） |
| 2.7 | **并发档位与语义** | 「同时活跃请求」≠ 槽位数；每槽可服务 4–5 个用户 | 我 1/2/4/8 vs GPUwerk 1/2/4/8/16/32/64 vs Millstone 1/2/3/5 |
| 2.8 | **指标定义本身** | 单路 decode / 合计吞吐 / TTFT / TPOT / ITL / e2e 各有分母 | 我 `per_user_tps` vs GPUwerk `decode_mean` 是最接近的一对 |
| 2.9 | **tokenizer 口径** | 「8K」是否等于精确 8,192 | Millstone 用真实 tokenizer 精确命中；我用 `count_tokens` 接口 |
| 2.10 | **是否同一次运行/同一天** | 同配置并发数字可波动达 30% | NVIDIA forum 作者提示 |
| 2.11 | **单路速度是均值还是中位数** | 「合计 ÷ 并发」是均值；`1 ÷ ITL_p50` 是中位数，高并发下可差 2 倍以上 | onprem.ai 8 并发：合计÷并发 111.2 vs 1/ITL_p50 231.5 |
| 2.12 | **负载形态（workload）** | 固定长度 vs 随机混合；长输入短输出 vs 短输入长输出会测出完全不同的瓶颈 | onprem.ai 三档：max-prefill 8K in/64 out、max-decode 290 in/1024 out、mixed-load 长度随机（stddev 1.5–2.4K） |

## 3. 无法一致但必须披露

硬件本身就是变量，这几项**不要试图统一，但必须写出来**。

| # | 项目 | 披露要求 | 典型影响 |
|---|---|---|---|
| 3.1 | **硬件型号与内存架构** | 独显 vs 统一内存、带宽、卡数 | GB10 128GB LPDDR5X 273 GB/s vs RTX PRO 6000 96GB 独显 |
| 3.2 | **引擎版本与 kernel 后端** | 写具体版本号 | 纯软件变化可达 2×（CUTLASS K=64 案例：约 12 → 约 24 tok/s） |
| 3.3 | **checkpoint revision** | 写 repo@digest | 同精度不同配方，kernel 路径都不同 |
| 3.4 | **权重精度** | NVFP4 / FP8 / AWQ / GGUF | 决定每 token 读取字节数，约随带宽变化 |
| 3.5 | **KV cache dtype** | 独立于权重精度的一个轴 | 全精度 vs FP8 |
| 3.6 | **上下文上限 max_model_len** | 与输入长度是两回事 | 我 262,144 vs GPUwerk 32,768 |
| 3.7 | **并发槽位 max_num_seqs** | 决定能测到哪一档 | 我 16 vs GPUwerk 64 |
| 3.8 | **采样参数** | temperature、ignore_eos | 我 1.0 vs GPUwerk 0 |
| 3.9 | **轮数与聚合方式** | 单轮 / 多轮均值 / 中位数 / 收敛终止 | 我单轮无中位数保护 |
| 3.10 | **驱动 / 固件 / 测试日期** | 写版本与日期 | 固件升级可让算力测试与 LLM decode 反向变化 |
| 3.11 | **卡上其他负载** | 写判断空闲的证据 | GPUwerk 因此公开撤回过一版数据 |
| 3.12 | **客户端位置** | loopback / 局域网 / 远端 | 本次三方都用 loopback，值得保持 |
| 3.13 | **测试是否本人实测** | 本人实测 / 第三方 reported 未复现 | GPUwerk 自己也区分 measured 与 reported |
| 3.14 | **patch / fork** | 是否用了非 stock 安装 | fork 数字未必能在 stock 复现 |
| 3.15 | **推测解码算法** | MTP 与 EAGLE 是不同机制，不能只写「开启推测解码」 | onprem.ai 页面标「MTP」但 compose 实为 `--speculative-algorithm EAGLE` |
| 3.16 | **上下文是原生还是外推** | RoPE/YaRN 外推值不等于模型原生长度 | onprem.ai 1M profile：原生 262,144，YaRN factor 4.0 外推到 1,048,576 |
| 3.17 | **并发槽位上限** | 决定 TTFT 断崖出现在哪一档，是配置差异不是硬件差异 | onprem.ai 1M `--max-running-requests 4`（8 并发即断崖）vs 256K profile 64（64 并发才跳） |
| 3.18 | **终止条件** | 固定窗口 / 跑到收敛 / plateau 判定 | onprem.ai `stop_reason: plateau` + `plateau_concurrency`；Millstone 跑到吞吐收敛；我单轮固定 30 s |

## 4. 统一不了的部分：改比形状

硬件不同则绝对值不可比，改用**相对量**更稳健：

| 可移植的量 | 定义 | 本次实例 |
|---|---|---|
| **长上下文衰减斜率** | 各档相对最短档的降幅 | 我 0K→128K -21.9%；Millstone 1K→256K -40.8% |
| **MTP 增益比** | MTP 开/关的速度比 | GPUwerk 1.46×（单用户）、1.35×（64 并发）；Millstone 1K +11.6% → 256K -15.4% |
| **并发扩展倍数** | N 并发合计 ÷ 1 并发 | 我 1→8 为 4.17×；Millstone 1→5 为 2.9× |
| **扩展效率** | 每请求速度 ÷ 单请求速度 | Millstone 单独给该指标 |
| **能效 tok/J** | 吞吐 ÷ GPU 功耗 | 我 8 并发 10.80；GPUwerk 6.15 / 7.95 |
| **容量阈值点** | 达到体验阈值时的并发数 | Millstone 32K 聊天 41 并发（非 MTP）/ 39（MTP） |

## 5. 常见误读（本次实际发生）

1. **「8 并发我快 28%」** —— 稳态窗口 vs 全程 wall，不是性能优势。
2. **「我的机器比 RTX PRO 6000 慢 2.7 倍」** —— 桌面 SoC 对独显工作站卡，且精度、draft、缓存开关全不同。
3. **「128K 我 2.42 s 首字」** —— 那是热前缀；同类口径的冷 Prefill 是 47.955 s。
4. **「我的 MTP 收益稳定，Millstone 会退化」** —— 精度、KV dtype、缓存、并发档都不同，不能归因单一因素。
5. **把不同基准的 128K 生成速度相减** —— Millstone 根本没公布 128K 生成速度，只有 TTFT/队列/prefill。
6. **用 8 并发吞吐外推容量** —— 未做阈值扫描，不能外推。
7. **用峰值吞吐 ÷ 峰值功耗当能效** —— 两者常不在同一时点，只能作量级参考。

## 6. 引用模板

单条数字引用时至少带上这几项：

> `<硬件>` 上 `<checkpoint@revision>`（`<权重精度>`，KV `<dtype>`），`<引擎版本>`，
> MTP `<无 / draft N>`，输入 `<实测 tokens>`、输出 `<N>`（EOS `<放行/关闭>`），
> 前缀缓存 `<开/关>`，`<并发档>` 并发，`<统计窗口口径>`，`<轮数>`。

例：

> GB10 上 `unsloth/Qwen3.6-35B-A3B-NVFP4-Fast@04147e3a`（NVFP4），vLLM 0.24.0，
> MTP draft 2（接受长度 2.29），输入 77 tokens、输出 max 8192（EOS 放行），
> 前缀缓存开，1 并发，稳态窗口 30 s，单轮 → 单路 73.00 tok/s。
