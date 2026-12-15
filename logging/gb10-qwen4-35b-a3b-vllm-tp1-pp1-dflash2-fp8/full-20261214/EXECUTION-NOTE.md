# full-20261214 执行说明

本说明补充 `deployment.json` / `deployment.md` 的自动记录，不修改任何原始日志或结果。

## 实际完成范围

- `results/manifest.json` 的 19 个计划任务全部执行：smoke 1、quick 3、baseline 15。
- 19 个任务的客户端退出码均为 0；baseline 的 INVALID 来自容量受限、有效并发不足、预热超时或 KV 预算跳过，不是编排器错误。
- 服务启动、Preston 9 项功能检查、公共 smoke、Quick 和三轮 baseline 均已完成。
- peak 未启动，因此本目录不是完整的全量矩阵；peak 在独立目录 `peak-20261215/` 执行。

## 自动记录中的 smoke 字段

`deployment.json` 的 `readiness.smoke_check=false` 是脚本提前退出的副作用：该字段只在 `set_phase complete`
之后回填，而本轮未到达该阶段。`results/smoke.json` 的三项检查均为 `ok`，Quick 的 10 个 workload × 3 轮也全部 `ok`。

## 功能检查文件

历史脚本曾把文本日志 `feature-check.log` 复制为 `feature-check.json`，该副本不是有效 JSON，已删除；
原始日志保留，结构化结果见 `feature-check-results.json`（9/9 通过）。

## 脚本提前退出的原因

`bench-full.sh` 的 `run_client` 在返回非零客户端退出码前重新启用了 `set -e`。主流程因 baseline 存在 INVALID 而返回 1 时，shell 在记录 `main_exit` 和进入 peak 之前退出。原始 `phase` 因此停在 `main_workflow`，`deployment.json` 中三个 benchmark 退出码为 `null`。

## 第四个显存时点

原脚本在 `docker compose down` 之前写入了标为 `after_cleanup` 的采样。容器随后已成功清理，GPU 空闲。为遵守“只增不改”，原始 `gpu-memory.log` 未修改；清理后的现场补采单独保存在 `gpu-memory-after-cleanup-supplement.log`，机器可读说明见 `deployment-supplement.json`。
