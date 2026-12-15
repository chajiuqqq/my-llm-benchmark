# 执行说明

本目录是 smoke + quick 的完整尝试：**smoke 已执行并失败，quick 按流程中止（未发起任何 quick 请求）**。

## 结果

- `finished` = `1 0`，`phase` = `smoke`，`deployment.json` 的 `status` 为 `incomplete`。
- smoke 三项：text 通过，arithmetic 与 tool 失败。原始返回见 `remote-run/results-smoke/smoke.json`。
- quick 未运行：`benchmark/run.py` 在 smoke 失败后中止后续模式（README 规定的门禁行为）。

## 两项失败的根因（均为部署侧，非本轮脚本或公共流程问题）

1. **tool：HTTP 400**
   服务端返回 `{"error":{"message":"\"auto\" tool choice requires --enable-auto-tool-choice and --tool-call-parser to be set"}}`。
   当前 LWS 清单的 `vllm serve` 未带 `--enable-auto-tool-choice` 与 `--tool-call-parser`，
   任何带 `tools` + `tool_choice: auto` 的请求都会被拒绝。
   模型 `chat_template.jinja` 要求的输出格式是 `<tool_call>\n<function=NAME>\n<parameter=K>\nV\n</parameter>\n</function>\n</tool_call>`；
   镜像 vLLM 0.34.0 注册的候选 parser 为 `qwen3_xml` / `qwen3_coder`（同一实现 `Qwen3EngineToolParser`）
   与 `qwen3_json`（别名到 hermes）。**具体取哪个未在本轮验证**，需部署后用一条工具调用请求确认。

2. **arithmetic：未答出 391，`finish_reason=length`，输出 32 tokens**
   smoke 的算术项固定 `max_tokens=32` 且开启 thinking（`reasoning_effort=high`）。
   该模型在此预算内只输出了 thinking 前缀就被截断，回答里没有 `391`。
   只读探测（同服务、同 prompt）：
   - `max_tokens=512` + thinking：187 tokens，`finish_reason=stop`，答出 `391`。
   - `max_tokens=32` + `reasoning_effort=none`：4 tokens，答出 `391`。
   - `max_tokens=32` + `chat_template_kwargs.enable_thinking=false`：4 tokens，答出 `391`。
   说明模型本身能算对，失败原因是 **32-token 预算被 thinking 占满**。
   注意 `run.py` 的 `chat()` 同时传 `reasoning_effort` 与 `chat_template_kwargs.reasoning_effort`，
   而该模板只认 `enable_thinking`；`reasoning_effort=none` 在本服务上恰好生效（vLLM 侧处理），
   但公共流程的算术项用的是 `high`。

## 与历史记录的差异

同 checkpoint 的单机记录 `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1` 用的是 `/v1/completions` 文本冒烟，
没有覆盖工具调用；本轮是第一次对该 checkpoint 跑 `run.py --mode smoke`，因此首次暴露工具调用未启用。

## 后续需要什么

必须改部署（`/home/dev/my/spark-compose/docs/inference/vllm-lws.yaml` 的 `vllm serve` 参数）后重跑，
本轮**未修改任何部署配置，也未重启服务**。改部署会改变 KV 预算与启动参数，需重新取证。

## 本轮脚本的两处缺陷（未修改本目录原始产物，仅在此说明）

1. **`during_test` 采样晚于测试结束。**
   `gpu-memory.log` 里 `during_test` 的时间戳是 `02:39:02` / `02:39:05`，而脚本在 `02:37:44` 就已结束。
   原因是后台采样器写成 `( sleep 90; sample_gpu ... ) &`，smoke 失败分支的 `kill` 没能终止已 fork 的子 shell，
   它在脚本退出后仍写入了一份采样。该样本**不代表测试进行中**，只能当作测试结束后的补采。
   后续轮次应把采样器改成可被 `kill` 可靠终止（例如用 `sleep 90 &` + `wait`，或在 trap 里先杀进程组）。
2. **`maintenance.log` 未生成。**
   脚本在 smoke 失败分支直接 `exit 1`，没有走到 `set_phase collect`，因此没有写 `maintenance.log`；
   `deployment.json` 的 `sources` 里列了它，但本目录实际不存在。后续轮次应把 `maintenance.log`
   的写入移进 trap 收尾流程。
