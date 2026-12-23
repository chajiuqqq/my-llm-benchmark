# 部署基准测试流程

`run.py` 是公共测试编排入口，结果写入新的本地目录。运行客户端需要 `httpx` 和 `rich`；
可用 `--python` 指定解释器，或用 `--bench` 指定本地客户端。长上下文 exact 校准需要服务提供
`/tokenize`，并发校验依赖客户端识别的 `/metrics` 调度指标。

随附客户端基于上游 v0.7.9（commit `dcdfe05b19e489c4ae27321131aafb6fc5028f50`）增加了一个默认关闭的
`--unique-request-prefix` 开关。默认客户端行为保持不变；公共流程在 baseline/peak 中启用它。

## 四种模式

| 模式 | 用途 | 上下文 | 并发 | 轮次 |
|---|---|---|---|---|
| `smoke` | 服务、文本、算术、工具调用门禁 | 短文本 | C1 | 固定 1 轮 |
| `quick` | Prose / Code / Image 与 Agent 性能 | 短 prompt + 合成图片 | 固定 C1 | 默认 3 |
| `baseline` | 原 full 上下文矩阵 | 0 / 4K / 32K / 128K | `--concurrency`，默认 1,2,4,8,16,32 | 默认 3 |
| `peak` | 峰值并发扩展 | **默认 8K**，可显式覆盖 | `--concurrency` | 默认 3 |

**默认命令执行 `smoke → quick → baseline`，不执行 peak。** 只有显式指定 `--mode peak` 或在默认流程中
加 `--include-peak` 才运行 peak。`--mode full` 是 `baseline` 的别名。

```bash
# 默认完整流程：smoke -> quick -> baseline
python3 benchmark/run.py benchmark/results/new-run --kv-budget 5722954

# 只跑 quick
python3 benchmark/run.py benchmark/results/quick --kv-budget 5722954 --mode quick

# 只跑 baseline
python3 benchmark/run.py benchmark/results/baseline --kv-budget 5722954 --mode baseline

# 额外跑 peak：默认 8K 上下文
python3 benchmark/run.py benchmark/results/peak --kv-budget 5722954 --mode peak

# 默认流程末尾追加 peak
python3 benchmark/run.py benchmark/results/all --kv-budget 5722954 --include-peak

# 预览计划，不发起请求、不创建目录
python3 benchmark/run.py benchmark/results/preview --kv-budget 5722954 --dry-run
```

`--kv-budget` 必须来自本次启动日志中的实际 shared logical KV tokens，不是通用常量。
`--model-context-limit` 只描述已部署服务，不修改服务，必须与实际配置一致。

### 兼容旧命令

`--suite` 仍接受但已废弃：`full → baseline`，`legacy / tuned → peak`。指定 `--suite` 时只运行映射后的
模式，不再追加 smoke/quick。`--prefill-contexts` 与 `--prefill-duration` 仍可传入，但会警告并忽略。

## Smoke

`smoke.json` 保存三项检查的原始回答与指标：

- 精确输出 `OK`。
- `17 * 23` 回答包含 `391`。
- 返回有效的 `get_weather` 工具调用。只有结构化调用、没有正文或推理文本也算非空。

Smoke 和 Quick Agent 按请求中声明的工具校验调用。函数名须匹配，`arguments` 须能解析为
JSON 对象，包含必填字段，且已声明的参数类型须为字符串。无参数工具（如 `git_diff`）可传 `{}`。

精确输出检查关闭 thinking 并使用独立的小输出预算，避免推理模型在输出 `OK` 前因 thinking 占满预算而截断；
算术和工具调用仍开启 thinking。任何一项失败、空回答、缺少 usage 或检测到重复退化都会使 smoke 失败并中止后续模式。

算术项的输出预算是 **256 tokens**，用来覆盖 thinking 段加最终答案。实测依据（Qwen3.6-35B-A3B-NVFP4，
spark-b4fd，vLLM 0.34.0，thinking 开启）：32 与 64 tokens 会停在 thinking 前缀里、
`finish_reason=length` 且不出现 `391`；128 与 192 tokens 能出现 `391` 但仍被截断；
256 tokens 在 248 tokens 处 `finish_reason=stop` 正常结束。
旧的 32 tokens 预算只对不输出 thinking 前缀的模型成立。

任一项失败、空回答、缺少 usage 或检测到重复退化都会使流程非零退出，后续模式不再执行。

## Quick

Quick 只跑 C1，默认 3 轮。每轮依次执行 10 个任务：

| Workload | 设置 | 请求数 |
|---|---|---:|
| Prose | 固定 700 词灯塔故事提示；T=0 / T=1.0 | 2 |
| Code | 固定线程安全 LRU cache + TTL + pytest 提示；T=0 / T=1.0 | 2 |
| Image | 脚本生成的 512×512 左红右蓝 PNG + 固定提示；T=0 / T=1.0 | 2 |
| Agent | 4 个固定场景，每个两轮工具调用对话 | 8 |

- 所有请求开启 thinking，`reasoning_effort=high`；T=0 不表示关闭 thinking。
- T=1.0 使用 `top_p=0.95`、`top_k=20`；每轮使用固定 seed。
- `max_tokens` 默认 512；Agent 两轮也分别使用该上限，不采用外部的 768/1536。
- Agent 提供 6 个工具 schema，但**不会真正读文件、执行命令或修改代码**。脚本把固定工具结果回填到上下文，
  第二轮要求修复代码或输出技术方案。
- Agent 以首轮首个带 ID 的有效调用回填工具结果。没有此类调用时仍执行第二轮并记录
  `tool_called=false`，不单独使 Quick 失败。
- 两轮中任一轮有正文、推理文本或有效工具调用即可通过 Agent 非空检查。仅有工具调用的样本
  也可用于吞吐统计，不能据此认定任务已完成。重复退化仍判为 INVALID。
- Code 不执行 pytest；Image 只测视觉路径吞吐；Quick 不评价回答的正确性。

`quick-<round>.json` 保存每个请求的 TTFT、prefill 估算、decode tok/s、输入/输出/缓存 tokens、
finish reason、工具调用、文本与重复退化标记。Agent 的主速率为两轮合计有效输出 token / 两轮 decode 秒。

## Baseline / Peak

两者继续使用随附客户端的稳态 decode 矩阵：

- 每个上下文单独启动客户端，隐藏 C1 warmup 默认 15 秒，全并发就绪后测量 30 秒。
- 长上下文等待就绪默认最多 600 秒；EOS、循环检测、容量和并发异常照常记录。
- `--max-tokens` 默认 **512**，`--rounds` 默认 **3**。
- Baseline 默认上下文为 0 / 4K / 32K / 128K；Peak 默认为 **8K**。
- 可用 `--contexts 0,4k,32k,128k,256k` 覆盖，但必须满足服务上下文和 KV budget。

### 请求级随机前缀

Baseline/Peak 自动传递 `--unique-request-prefix`：

- 每条 HTTP 请求在第一条 user 消息前加入不同的 `[request_nonce=...]`。
- 跳过共享前缀的 decode scout，避免先填充同一段缓存。
- `request_prefixes` 保存实际 nonce，便于核验逐请求唯一性。
- 汇总若观察到 cached prompt tokens，会将该 cell 标为无效，提示前缀隔离失效。

这解决的是**同一 cell 内重复请求的前缀缓存复用**，不代表全机冷启动：之前的请求、系统 page cache、
KV block 分配和服务内部状态仍可能影响结果。随机 nonce 也会略微增加输入长度，实际输入以 usage 为准。

### 取消独立冷 prefill

公共流程不再生成 `prefill*.json` 或运行 `--prefill-only`。Prefill 相关指标从各模式请求中抓取：

- Quick：逐请求 `ttft_s` 与 `(prompt_tokens - cached_tokens) / ttft_s`。
- Baseline/Peak：沿用客户端请求统计中的 TTFT、输入 tokens 和 prefill 估算。

## 产物与解读

- `manifest.json`：模式、上下文、每项命令、退出状态、客户端 SHA-256。
- `smoke.json`、`quick-*.json`、`baseline*.json`、`peak*.json`：原始结果。
- 每项 `.log`：客户端日志或 smoke/quick 运行日志。
- `samples.csv`：decode 与 quick 逐格样本；quick 明确标记 `quick_finite_requests`。
- `summary.md`：baseline/peak 的 Decode 和 TTFT 分表统计，各指标都要求所有轮次有效。Quick C1 保持原口径。

Decode 使用 `samples.csv` 的 `status`。C1 请求轮转时可能采到空档，因此不应用 95% 门槛，仍要求有效并发为正、无排队且生成指标正常。C2 及以上保留 95% 门槛及原有容量和填充检查。
`ttft_status` 独立检查已生成请求的 TTFT p50。请求错误、预热超时、输入不合规等同时影响两项。仅稳态并发不足时，TTFT 可用于观察，不能代表目标并发下的稳态结果。缺失 TTFT 不影响 Decode 退出码。

重新汇总历史数据时使用 `python3 benchmark/summarize.py <原始结果目录> --output-dir <新目录>`，避免覆盖已有汇总。

Quick 是有限请求的 C1 结果，baseline/peak 是 30 秒稳态窗口，两者不能直接横向排名。
smoke 失败会中止后续模式。quick / baseline / peak 的单个任务失败或产生 INVALID 时，编排器仍会执行
其余计划任务并保留全部原始产物，最终汇总与退出码保持非零；不会通过降低并发或缩短输出来掩盖无效格子。

```bash
python3 benchmark/summarize.py benchmark/results/new-run
python3 -m unittest discover -s benchmark -p 'test_*.py'
```

默认 baseline 仅 decode 计量就有 60 分钟，加上预热、长上下文与等待排空会更久。
本仓库的离线自检不代表已执行新的 GPU 基准。
