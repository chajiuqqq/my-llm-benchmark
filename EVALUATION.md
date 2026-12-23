# 能力评测运行与接入方案

先在同一个模型端点上跑 GPQA Diamond、MMLU-Pro 1K 和 AIME 2025。模型能看图时再加 MathVision。代码和桌面任务等隔离环境通过验收后单独调度。以下版本是建议固定的首轮口径，文档不包含新实测成绩。

## 现有入口与边界

- [部署配置](reports/profiles.md)用于选模型和硬件。以本轮启动日志、镜像 digest 和 `/v1/models` 的实际模型名为准。vLLM、SGLang 和 llama.cpp 分别验证所需接口，不能仅凭模型名判断图像或工具支持。
- [性能流程](benchmark/README.md)保持不变。`run.py` 默认 smoke → quick → baseline，peak 按需。Quick Code 不跑测试，Agent 回填模拟工具结果，Image 用合成图。不要把非空响应计为答对或任务成功。能力评测和压测错峰，避免排队影响超时与速度。
- [随附客户端](benchmark/llm_decode_bench.py)的 `--test-profile` 可独立调用，自动进入 completion-stats。无须给 `run.py` 添加模式。原有 smoke 强制要求工具调用，纯文本评测可以单独做文本预检，保留原 smoke 的实际结果。
- [Leaf 的外部报告](reference/Leaf-qwen3.6-eval-2026-12-14/evalscope-qwen36-35b-a3b-gb10-eval1-report-2026-12-14.md)可参考 EvalScope 接法。它的 GPQA 选项不打乱，内置客户端按题 ID 洗牌。复现实验要固定同一提示、选项顺序和评分器，外部成绩不并入本仓库实测。

## 先准备哪些机器

| 角色 | 起步配置与依赖 | 验收 |
|---|---|---|
| 推理服务 | 复用现有 GPU 节点和权重，GB10 也可只提供 API。显存按权重、视觉编码器、上下文与并发估算 | 核对模型 ID、上下文、KV、流式 usage、thinking 与最终回答分离。用真实图表检查缩放、读数，按 Agent 协议检查工具或动作解析 |
| 评测客户端 | 建议 Linux、Python 3.11、4 核、8–16 GB RAM。内置客户端用 httpx、rich，EvalScope、各上游工具各自锁环境。远程推理无需本机 CUDA | 能访问模型和授权数据源。预先缓存数据与镜像、校验版本，离线复跑。服务端 HF_HUB_OFFLINE 不负责客户端缓存 |
| 代码执行机 | 独立 x86_64 Linux、Docker 和 Compose，建议 16 核、32–64 GB RAM、至少 250 GB 可用 SSD 起步，先串行。按已拉取镜像实测扩容 | 每题独立环境，限制时间、内存、CPU、进程和出网。控制器可管理 Docker，任务内不挂 Docker socket、宿主目录、SSH 凭据或模型密钥。对不可信代码增加一次性虚机隔离 |
| 桌面执行机 | x86_64 Linux、Docker、QEMU/KVM，建议 8 核、32 GB RAM、100 GB 可用 SSD 起步，先 1 台 guest | 确认 /dev/kvm 可用，云主机检查嵌套虚拟化。验证镜像启动、截图、点击、评分和还原。使用一次性账号和隔离网络，限制访问内网 |
| 裁判服务 | CharXiv 另配固定版本裁判 API 或独立本地模型，单独统计费用和失败 | 先确认数据外发许可，默认不向外部服务发送样本。离线替代裁判单列，保存提示版本和评分响应 |

以上为容量规划，非统一最低要求。不要默认 ARM64 的 Spark 可直接承载 x86 容器和桌面镜像。推理端和沙箱跨机时，控制器使用受限的可达地址，容器里的 localhost 指向容器自身。

## 可以直接使用的客户端命令

以下为一轮已按 [AGENTS.md](AGENTS.md) 采集部署记录时的客户端片段。由外层流程创建新的 `logging/<记录>/<本轮>/`，设置 ROUND 为其绝对路径，HOST 为含协议和端口、不带 /v1 的地址，MODEL 为服务 ID。示例适用于受信网络内免鉴权端点。先核对服务剩余上下文可容纳输入和 8192 个输出 token。

```bash
set -eu
: "${ROUND:?}" "${HOST:?}" "${MODEL:?}"
OUT="$ROUND/quality"
mkdir "$OUT"
curl -fsS "$HOST/v1/models" > "$OUT/models.json"
for profile in gpqa-diamond mmlu-pro; do
  python3 benchmark/llm_decode_bench.py --host "$HOST" --model "$MODEL" \
    --test-profile "$profile" --profile-concurrency 1 --profile-runs 3 \
    --max-tokens 8192 --output "$OUT/$profile-pilot.json" \
    > "$OUT/$profile-pilot.log" 2>&1
done
```

每集先测 3 题，只验链路。检查最终选项、截断、请求错误和有效题数。正式轮使用新目录，去掉 `--profile-runs 3`，文件名去掉 `-pilot`。两项默认温度 0、并发 30、输出上限 131072，建议显式控制并发与预算，先 C1 再试 C2/C4。8192 仅为试跑值。若截断明显，调整预算后整组重跑。相同数据与协议可加 `--compare-baseline` 指向旧 JSON 做逐题配对。

首次需访问上游下载地址，内置缓存为 `~/.cache/llm_decode_bench/datasets/`。离线时预置通过 SHA-256 校验的同版缓存。GPQA 题面、答案、可能复述题目的推理和日志只放受限存储，提交前检查并排除敏感原文。

## 十个测试集怎么跑

### 通用与推理

| 集合 | 建议运行方式 | 指标与注意事项 |
|---|---|---|
| [GPQA](https://huggingface.co/datasets/Idavidrein/gpqa) | 先选 Diamond 198 题，内置 gpqa-diamond 从官方压缩包构建四选一题目 | 最终选项准确率，报告答对数/198。遵守作者防泄漏要求。与 Main、Extended 分开 |
| [AIME 2025](https://evalscope.readthedocs.io/en/v1.14.0/benchmarks/aime25.html) | 固定 I+II 共 30 题，0-shot、无工具。建议用 aime25 取题并保存预测，接本地整数判分 | 只取约定的最终答案字段，允许前导零，校验 0–999，缺失或歧义计错。报告答对数/30。逐年分列。EvalScope 文档描述了模型裁判，直接跑需核验实际配置，不能默认等同本地判分 |
| [MMLU-Pro](https://evalscope.readthedocs.io/en/v1.14.0/benchmarks/mmlu_pro.html) | 快速回归用内置 mmlu-pro 的固定分层 1,000 题。正式全量可用 EvalScope mmlu_pro，test 12,032 题，validation 提供 5-shot 示例 | 按题汇总准确率并列 14 学科结果。禁止用前 1,000 题代替分层子集，1K 与全量分列 |

[EvalScope 接口](https://evalscope.readthedocs.io/en/latest/get_started/basic_usage.html)示例，需另装并固定版本。以下以 1.14.0 文档为参考，仅用于验证全量 MMLU-Pro 的接入。limit 可能按子集生效，以实际题 ID 为准。正式跑先锁定模板、生成参数、数据 revision 与判分方式。

```bash
(cd "$OUT" && evalscope eval --model "$MODEL" --api-url "$HOST/v1" \
  --api-key EMPTY --datasets mmlu_pro --limit 2)
```

### 代码与 Agent

| 集合 | 执行链路 | 判分与环境 |
|---|---|---|
| [LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench) | 首轮固定 codegeneration、release_v6、Python、每题一次。按题 ID 保存生成结果，核对顺序后转 custom_evaluator 输入。生成与执行必须使用同一版本、日期窗口与题序 | Python 3.11，在隔离机运行 lcb_runner.runner.custom_evaluator，按隐藏测试报 pass@1，区分编译错误、超时与错误答案。记录模型训练截止日期，未知时不声称无污染 |
| [SWE-bench Verified](https://www.swebench.com/verified) | 选 500 题 Verified，固定 mini-SWE-agent 版本，在指定 base commit 生成补丁。每行保存 instance_id、model_name_or_path、model_patch，再交 [官方 harness](https://www.swebench.com/SWE-bench/guides/evaluation/) | 先用 gold 补丁验证单题环境，再运行 swebench.harness.run_evaluation。要求失败用例修复且原通过用例不回退，报 resolved/总题。[官方建议](https://github.com/SWE-bench/SWE-bench) x86_64、8 核、16 GB RAM、120 GB 可用盘，ARM64 实验性 |
| [Terminal-Bench](https://github.com/harbor-framework/harbor) | 建议固定 terminal-bench@2.0、Harbor、Terminus-2。先验证本地模型 provider 和动作格式，再用 harbor run 指定数据集、Agent 和模型，保留 job 配置和轨迹 | Docker 内执行终端任务，由 verifier 判分。记录任务成功率、步数和超时。[4.1 路线](https://www.tbench.ai/run)含需 GPU 的任务，若选该版须另备 GPU 沙箱，不能与 2.0 混排 |
| [DeepSWE](https://github.com/datacurve-ai/deep-swe) | 采用 Datacurve 的 113 任务集。固定 v1.1 口径及具体提交，Pier >0.3.0、mini-swe-agent，通过 pier run -p deep-swe/tasks 指向本地任务目录 | Agent 须提交改动，独立干净容器应用提交并验证。保存 reward.json、ctrf.json 和补丁。主指标为二元成功率，部分通过比例另列。预留执行与验证两套环境，按任务授权依赖访问 |

先验证一个已知正确解和一个错误解，排除评分器恒定返回。SWE-bench 与 DeepSWE 可复用 Agent 配置管理，分别保留上游验证器。工具调用、文本命令、补丁提交是不同协议。固定系统提示、最大步数、总 token、每步和整题超时、可用工具、网络与重试策略，结果标注模型和 Agent 的组合。

### 多模态与桌面

| 集合 | 执行链路 | 判分与环境 |
|---|---|---|
| [MathVision / MATH-V](https://github.com/mathllm/MATH-V) | 原版 3,040 题，图片与题干一起发给视觉端点，按官方输出格式落盘，使用 evaluation/evaluate.py。也可另设 [EvalScope math_vision](https://evalscope.readthedocs.io/en/v1.14.0/benchmarks/math_vision.html) 协议 | 总准确率、分学科和难度。固定图像尺寸、压缩、提示和数学答案抽取规则。不能默默用图像描述代替原图 |
| [CharXiv](https://github.com/princeton-nlp/CharXiv) | 本地用 val，test 未公开答案。适配 generate_response，分别跑 descriptive 和 reasoning，再执行 evaluate.py、get_stats.py | 两类分别报准确率。官方流程用 GPT 裁判，固定版本并抽查分歧。未配置裁判时只保留预测，不报分 |
| [OSWorld](https://github.com/xlang-ai/OSWorld) | 单独部署桌面虚机。固定任务清单、guest 镜像、分辨率、观察方式和动作空间。每题还原初始状态，反复截图、请求模型、执行键鼠动作，直到完成或达步数上限 | 用任务 evaluator 检查最终状态，报成功率与步数。记录截图、动作、环境错误和复位结果。需要网站或登录的题预检可用性，不能将不可运行题静默剔除 |

## 接入仓库的最小改动建议

1. **第一轮先不改公共流程。** 在本轮记录目录放专属启动脚本，复用部署与清理逻辑。外层脚本在开始时记录带时区时间，正常、失败及中断均通过 trap 清理、恢复、写结束时间和退出码。按 AGENTS.md 现场采集启动前、就绪后、测试中、清理后四次完整 GPU 快照，多机逐机采集。缺 deployment.md 或 deployment.json 的轮次不得出报告或比较。
2. **第二轮再抽公共功能。** 建议在 benchmark/run.py 增加显式选用的 quality 入口，沿用 --host、--model、result_dir 和 dry-run。保留 --suite 旧含义，另设数据集选择。按所需能力预检，执行上游独立环境中的命令，避免共同安装依赖。性能参数和 KV 门禁只对相关模式生效。benchmark/summarize.py 独立汇总质量，benchmark/test_workflow.py 覆盖旧默认行为、题目去重、超时、部分失败、缺失裁判和断点恢复。上述入口尚未实现。
3. **保留证据。** 部署脚本和沙箱镜像配置归 deployment/。建议一轮目录如下，原始预测和轨迹按授权私存，仓库只保留允许提交的记录、摘要、校验值与受控存储引用。

```text
logging/<实测卡型-模型-引擎-tpN-ppN>/<本轮>/
  deployment.md  deployment.json  gpu-memory.log
  server.log  maintenance.log
  quality/
    manifest.json
    <集合与版本>/
      predictions.jsonl  scores.jsonl  summary.json
      runner.log  artifacts/
```

manifest 记录部署引用、权重与量化、模板、thinking、采样、并发、预算、题单哈希、数据 split/revision、工具版本、镜像、裁判和随机种子。逐题以集合版本、题 ID、attempt 关联预测和评分，保留耗时、usage、finish_reason、分数和失败类型。重试不覆盖原记录，恢复前校验配置与题单一致。

4. **分清失败来源。** 分别统计计划数、已评分数、正确数、解析失败、截断、服务失败、环境及裁判失败。有效执行下的错误答案和超预算按协议计分。基础设施缺失标为未完成，补跑前不排名。多次采样区分平均单次成功率和 pass@k。不同集合不合成总分，同时给每题耗时和 token 成本。
5. **发布前复核。** 先检查本轮部署证据，正式对比写入 reports/。需上站时按 [站点流程](tools/site/README.md#静态编译与发布)将允许公开的汇总与附件写入 tools/site/site.sqlite3，再构建、验证、发布。不要直接改生成页面。
