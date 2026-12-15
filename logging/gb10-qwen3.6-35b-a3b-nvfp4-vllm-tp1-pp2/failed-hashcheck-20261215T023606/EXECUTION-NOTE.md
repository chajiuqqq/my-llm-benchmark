# 失败轮次说明

本目录是 `smoke-quick-20261215` 的第三次尝试，**在同步客户端阶段退出，未发起任何基准请求**。

- 退出码：`1`（`finished` = `1 0`，`phase` = `sync_client`）
- 原因：`source-hashes.log` 里记录的是 `run.py` 等文件名（相对 `benchmark/`），
  远端校验却在 `$remote_root` 下执行 `sha256sum -c -`，找不到文件。
- 影响：preflight 已完成，`/v1/models` 校验通过，KV cache tokens 读到 3,515,112，
  `gpu-memory.log` 含 `before_test` 与 `after_ready` 两个时点（两台节点各一份），
  `deployment.json` / `deployment.md` 由 trap 收尾生成。
- 修正：后续轮次见 `../smoke-quick-20261215/bench-smoke-quick.sh`，远端校验改为在
  `$remote_root/benchmark` 下执行。
- 保留原样，不修改本目录内的原始产物。
