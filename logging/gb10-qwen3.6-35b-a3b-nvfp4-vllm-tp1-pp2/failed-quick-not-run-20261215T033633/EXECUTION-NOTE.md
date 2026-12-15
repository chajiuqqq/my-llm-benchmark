# 执行说明

本目录是重新部署后的第一轮完整尝试：**smoke 三项全部通过，quick 未运行**。

## 结果

- `finished` = `1 0 0`，`phase` = `smoke`，`deployment.json` 的 `status` 为 `incomplete`。
- smoke 三项通过（原始返回见 `remote-run/results-smoke/smoke.json`）：
  - text：`finish=stop`，2 tokens，内容 `OK`
  - arithmetic：`finish=length`，256 tokens，回答含 `391`
  - tool：`finish=tool_calls`，121 tokens，返回 1 个 `get_weather` 工具调用
- 服务在脚本结束后仍正常运行（trap 的恢复流程已确认就绪，`restore_exit=0`）。

## 本轮已验证的部署改动

- 清单 `deployment/spark-lws/vllm-lws.yaml` 新增 `--enable-auto-tool-choice --tool-call-parser qwen3_xml`，
  tool 项从 HTTP 400 变为正常返回结构化 `tool_calls`。
- `benchmark/run.py` 的 smoke 算术项预算从 32 提到 256 tokens，arithmetic 从 `finish=length` 且无 `391`
  变为通过。实测依据见 `benchmark/README.md` 的 Smoke 一节。

## quick 未运行的原因（脚本缺陷，非服务问题）

`benchmark/run.py` 对只含 smoke 的目录会因 `summarize.py` 报 `no decode results found` 而返回非零退出码。
本轮脚本在 `set -e` 下直接调用 `run_client smoke ...`，该非零退出码触发 shell 退出，
脚本没有走到 `set_phase quick`，因此 quick 一个请求都没发。

## 本轮记录的口径偏差

- `gpu-memory.log` 只有 `before_test`（腾退后、部署前）与 `after_ready` 两个时点，**缺 `during_test` 与
  `after_cleanup`**：脚本提前退出，没走到采样与清理阶段。
- `maintenance.log` 有腾退、部署、恢复记录，**缺测量后的清理记录**。
- trap 的恢复逻辑用 `cleaned` 标志判断是否需要清理，而该标志在轮前腾退时就已置位，
  所以提前退出时 trap 跳过了「删除本轮 LWS + `after_cleanup` 采样」，直接确认服务就绪。
- 这些偏差在后续轮次（`../smoke-quick-20261215c/bench-smoke-quick.sh`）修正：调用客户端改为
  `|| exit_code=$?` 不触发 `set -e`；腾退与清理拆成两个独立标志；smoke 与 quick 各有一个可被
  `kill` 终止的采样器。

## 保留原样

本目录内所有原始产物未修改。
