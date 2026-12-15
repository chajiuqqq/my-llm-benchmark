# Spark 测试时间区间汇总（UTC+8）

整理日期 2026-12-15。汇总 spark-189a（及双机 PP2 中的 spark-b4fd）上全部测试轮次的起止时间，
统一换算为 UTC+8。本表只做整理，未重跑任何测试。

## 汇总

| 项 | 值 |
| --- | --- |
| 轮次 | 13 |
| 测试日 | 3（2026-12-07 / 2026-12-14 / 2026-12-15） |
| 合计时长 | 20h04m27s |

### 按测试日

| 日期（UTC+8） | 轮次 | 合计时长 |
| --- | --- | --- |
| 2026-12-07 | 3 | 13h05m05s |
| 2026-12-14 | 5 | 5h02m17s |
| 2026-12-15 | 5 | 1h57m05s |

## 区间明细

| 起（UTC+8） | 止（UTC+8） | 时长 | 退出码 | 主机 | 记录 | 轮次 |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 00:09:02 | 2026-12-07 05:11:31 | 5h02m29s | 1 | spark-189a | `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1` | `full-20261206` |
| 2026-12-07 05:12:56 | 2026-12-07 07:32:15 | 2h19m19s | 1 | spark-189a | `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1` | `peak-20261207` |
| 2026-12-07 14:42:11 | 2026-12-07 20:25:28 | 5h43m17s | 1 | spark-189a | `gb10-qwen4-35b-a3b-vllm-tp1-pp1` | `full-20261207` |
| 2026-12-14 17:40:12 | 2026-12-14 17:40:12 | 0m00s | 127 | spark-189a | `gb10-qwen4-35b-a3b-vllm-tp1-pp1` | `baseline-nomtp-20261214/failed-start-20261214T174012` |
| 2026-12-14 17:41:41 | 2026-12-14 18:45:46 | 1h04m05s | 130 | spark-189a | `gb10-qwen4-35b-a3b-vllm-tp1-pp1` | `baseline-nomtp-20261214` |
| 2026-12-14 20:52:18 | 2026-12-14 20:54:57 | 2m39s | 1 | spark-189a | `gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8` | `failed-smoke-20261214T205218` |
| 2026-12-14 20:57:25 | 2026-12-14 21:06:15 | 8m50s | 130 | spark-189a | `gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8` | `failed-agent-toolcall-20261214T205725` |
| 2026-12-14 21:06:35 | 2026-12-15 00:53:18 | 3h46m43s | 1 | spark-189a | `gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8` | `full-20261214` |
| 2026-12-15 00:58:27 | 2026-12-15 02:53:10 | 1h54m43s | 6 | spark-189a | `gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8` | `peak-20261215` |
| 2026-12-15 15:32:13 | 2026-12-15 15:32:47 | 0m34s | 1 | spark-b4fd+spark-189a | `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2` | `failed-preflight-20261215T023213` |
| 2026-12-15 15:34:50 | 2026-12-15 15:35:22 | 0m32s | 23 | spark-b4fd+spark-189a | `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2` | `failed-sync-20261215T023514` |
| 2026-12-15 15:35:43 | 2026-12-15 15:36:20 | 0m37s | 1 | spark-b4fd+spark-189a | `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2` | `failed-hashcheck-20261215T023606` |
| 2026-12-15 15:37:05 | 2026-12-15 15:37:44 | 0m39s | 1 | spark-b4fd+spark-189a | `gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2` | `smoke-quick-20261215` |

## 原始时间戳

| 原始 script_start | 原始 test_end | 来源 |
| --- | --- | --- |
| `2026-12-07T00:09:02+08:00` | `2026-12-07T05:11:31+08:00` | `logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/deployment.json` |
| `2026-12-07T05:12:56+08:00` | `2026-12-07T07:32:15+08:00` | `logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261207/deployment.json` |
| `2026-12-07T14:42:11+08:00` | `2026-12-07T20:25:28+08:00` | `logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/full-20261207/deployment.json` |
| `2026-12-14T17:40:12+08:00` | `2026-12-14T17:40:12+08:00` | `logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/failed-start-20261214T174012/deployment.json` |
| `2026-12-14T17:41:41+08:00` | `2026-12-14T18:45:46+08:00` | `logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1/baseline-nomtp-20261214/deployment.json` |
| `2026-12-14T20:52:18+08:00` | `2026-12-14T20:54:57+08:00` | `logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/failed-smoke-20261214T205218/deployment.json` |
| `2026-12-14T20:57:25+08:00` | `2026-12-14T21:06:15+08:00` | `logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/failed-agent-toolcall-20261214T205725/deployment.json` |
| `2026-12-14T21:06:35+08:00` | `2026-12-15T00:53:18+08:00` | `logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/full-20261214/deployment.json` |
| `2026-12-15T00:58:27+08:00` | `2026-12-15T02:53:10+08:00` | `logging/gb10-qwen4-35b-a3b-vllm-tp1-pp1-dflash2-fp8/peak-20261215/deployment.json` |
| `2026-12-15T02:32:13-05:00` | `2026-12-15T02:32:47-05:00` | `logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/failed-preflight-20261215T023213/deployment.json` |
| `2026-12-15T02:34:50-05:00` | `2026-12-15T02:35:22-05:00` | `logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/failed-sync-20261215T023514/deployment.json` |
| `2026-12-15T02:35:43-05:00` | `2026-12-15T02:36:20-05:00` | `logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/failed-hashcheck-20261215T023606/deployment.json` |
| `2026-12-15T02:37:05-05:00` | `2026-12-15T02:37:44-05:00` | `logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/smoke-quick-20261215/deployment.json` |

## 口径

- 时间取自各轮 `deployment.json` 的 `test_window.script_start` / `test_window.test_end`，即脚本起跑时刻与全部轮次跑完时刻，由脚本现场采集。
- 原始时间戳为 `-05:00` 的轮次（PP2 四轮）按 +13 小时换算为 UTC+8；其余轮次原始即为 `+08:00`，未做换算。
- 目录名日期与实际起跑日不一致的轮次（如 `full-20261206` 实际起跑于 12-07 00:09），区间以脚本时间戳为准。
- 退出码非 0 的轮次包含失败、中止与中断：`127` 脚本未启动，`130` 操作者中止，`23` / `6` 客户端异常，`1` 工作流失败。
- PP2（`gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2`）各轮在 preflight / 同步 / 校验阶段退出，区间仅数十秒，不代表实际压测时长。
- `gb10-qwen3.6-35b-a3b-vllm-tp1-pp1`（NIM，`aitopatom-ae7f`）不在 spark 主机上，未纳入本表。
