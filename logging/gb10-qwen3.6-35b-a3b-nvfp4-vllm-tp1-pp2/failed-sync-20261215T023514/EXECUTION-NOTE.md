# 失败轮次说明

本目录是 `smoke-quick-20261215` 的第二次尝试，**在同步客户端阶段退出，未发起任何基准请求**。

- 退出码：`23`（`finished` = `23 0`，`phase` = `sync_client`）
- 原因：脚本用 `$(cd -- "$run_dir/../.." && pwd)/benchmark` 推导公共流程目录，
  实际少算一层（`run_dir` 是 `logging/<记录>/<本轮目录>`，`../..` 落到 `logging/`），
  rsync 报 `change_dir ".../logging/benchmark" failed`。
- 影响：preflight 已完成，`/v1/models` 校验通过，KV cache tokens 读到 3,515,112，
  `gpu-memory.log` 含 `before_test` 与 `after_ready` 两个时点（两台节点各一份），
  `deployment.json` / `deployment.md` 由 trap 收尾生成。
- 修正：后续轮次见 `../smoke-quick-20261215/bench-smoke-quick.sh`，默认路径改为 `../../..`。
- 保留原样，不修改本目录内的原始产物。
