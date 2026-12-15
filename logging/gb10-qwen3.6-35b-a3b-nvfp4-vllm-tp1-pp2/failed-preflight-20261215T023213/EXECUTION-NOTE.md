# 失败轮次说明

本目录是 `smoke-quick-20261215` 的第一次尝试，**在 preflight 阶段即退出，未发起任何基准请求**。

- 退出码：`1`（`finished` = `1 0`，`phase` = `preflight`）
- 原因：`kubectl` 的 k3s 权限警告（`open /etc/rancher/k3s/config.yaml: permission denied`）
  混进了 stdout，`evidence/k8s-leader-pod.json` 开头带警告行，解析 JSON 时抛
  `json.decoder.JSONDecodeError`，脚本在读取 Pod Ready 时间前退出。
- 影响：`deployment.json` / `deployment.md` 由 trap 收尾生成，但镜像 digest、NCCL 环境变量、
  Pod Ready 时间、KV cache tokens 均为 `None`/未知；`gpu-memory.log` 只有
  `before_test` 与 `after_test` 两个时点（两台节点各一份）。
- 修正：后续轮次见 `../smoke-quick-20261215/bench-smoke-quick.sh`，改为把 `kubectl` 的
  stderr 单独收集、stdout 只保留 JSON，并用 SSH 连接地址作为管理网 IP。
- 保留原样，不修改本目录内的原始产物。
