# baseline-nomtp-20261214 执行说明

本文件补充说明本轮的实际执行情况。`deployment.json` / `deployment.md` 由
`bench-baseline.sh` 的 trap 收尾流程在中断时刻自动写入，记录的是脚本起跑时的
计划（3 轮）；实际只完成 2 轮，第 3 轮由操作者主动中止。原始产物一律未改动，
本说明只做补充。

## 实际执行与计划的差异

| 项 | 计划 | 实际 |
|---|---|---|
| 轮次 | 3 | 2 轮完整，第 3 轮中止 |
| 结束方式 | 正常跑完 | 操作者要求按 2 轮取样，停止测试 |
| `work_exit` | 0 | 130（SIGINT 收尾） |
| `client_exit_code` | 0 | `null`（客户端容器被 stop 终止） |

中止过程：先向脚本本体发 TERM，但 bash 的 trap 需要等前台 `docker run` 返回才
执行，因此改为 `docker stop` 客户端容器让前台命令返回，trap 随即正常收尾并写出
`server.log`、第四个显存时点、`deployment.json` / `deployment.md` 与 `finished`。
服务端容器由 trap 按 label 清理，`teardown_exit=0`，GPU 已恢复空闲。

## 目录说明

- `results/` — 原始产物，含全部已生成文件。`results/manifest.json` 是 3 轮规划，
  其中第 3 轮只有部分格子。
- `results/round3-interrupted/` — 第 3 轮中止时的残留产物（`decode-3`、
  `decode-4k-3`、`decode-32k-3` 与 `decode-128k-3` 的 resume 文件），保留作证据，
  **不参与汇总**。
- `results-2round/` — 按 2 轮取样的汇总输入，仅复制第 1、2 轮完整产物，并附一份
  裁剪到 2 轮的 `manifest.json`（`rounds=2`）。`summary.md` / `samples.csv` 由
  `benchmark/summarize.py` 基于该目录生成。
- `failed-start-20261214T174012/` — 首次启动失败的产物。原因是 `bench-baseline.sh`
  用 `../../deployment/` 解析部署脚本，而远端工作目录比仓库浅一层（实际在
  `../deployment/`），脚本以 127 退出且服务未启动。随后修正为多路径探测并重跑，
  失败产物整体归档保留。

## 汇总口径

`results-2round/summary.md` 为本轮结论依据：2 轮中位数，decode 上下文
`0,4k,32k,128k,256k`，并发 `1,2,4,8,16,32`，`max_tokens=512`。

## INVALID 格子的成因（重要）

本轮 30 格中有 13 格被标记 INVALID，成因与 full-20261207 完全不同，**不是容量或
超时**：

- 全部 30 个已测格 `num_errors=0`，没有任何 `ReadTimeout`。
- INVALID 几乎全部是 `underfilled=True`：`max_tokens=512` 让请求在 30 秒稳态窗口
  内提前结束，有效并发略低于目标（实测 3.90 / 7.60 / 7.80 vs 目标 4 / 8 / 8），
  未达 95% 阈值。原始 TPS 值有效，见 `results-2round/samples.csv`。
- `128k×C16/C32` 与 `256k×C16/C32` 是 KV 预算在规划阶段跳过（`missing cell`），
  判定式为 `concurrency * (context_tokens + max_tokens) > kv_budget`，本轮
  `kv_budget=2102850`、`max_tokens=512`：
  - `128k×C16` 需 2105344，超出 2494 tokens，**恰好卡在线上**；
  - `128k×C32` 需 4210688，`256k×C16` 需 4177920，`256k×C32` 需 8355840。
  这四格在 full-20261207 里同样被跳过，不是本轮新增的容量问题。
- 唯一的 `capacity_limited=True` 是 `decode-4k-2.json / ctx=4096 / C8`。

因此本轮不能与 full-20261207 直接按「有效格数」对比，应逐格看原始 TPS。
