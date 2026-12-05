# AGENTS.md

LLM 推理性能基准仓库。目录职责固定，改动前先看这里。

## 目录约定

| 目录 | 放什么 | 不放什么 |
|---|---|---|
| `benchmark/` | 只放公共测试脚本：`run.py` / `summarize.py` / `llm_decode_bench.py` / `test_workflow.py` | 各记录专属脚本、测试产出的原始数据、部署脚本 |
| `deployment/` | 模型部署脚本：compose、deploy.sh、镜像补丁、Bento 迁移材料 | 任何 `.log` / `.csv` / `decode*.json` 等测试数据 |
| `logging/` | 测试日志与原始记录，按 `模型-引擎-TP-PP` 命名；**该记录专属的 bench/smoke/分析脚本也放在这里** | 部署脚本（应归入 `deployment/`）、跨记录复用的公共脚本（应归入 `benchmark/`） |
| `reports/` | 额外整理的测试报告（跨记录汇总、对比结论） | 原始 benchmark JSON |
| `tools/site/` | 站点构建脚本、发布清单和页面素材 | 测试原始记录 |
| `site/` | 子仓库，AI 推理性能实测站点 | 手工编辑生成的 `public/` 产物 |

更新或发布站点时，按[站点静态编译与发布流程](tools/site/README.md#静态编译与发布)操作。

## 命名规则

- `logging/` 下的目录名格式：`模型-引擎-TP-PP`，例如
  `deepseek-v4.1-flash-vllm-tp8-pp1`。同一模型同一并行度但不同 checkpoint 或
  硬件时，追加限定词（如 `-nvfp4`、`-uncensored-fp8`、`-v1-gpu45`）。
- 目录名里的 TP/PP 必须与该记录启动日志中的 `tensor_parallel_size` /
  `pipeline_parallel_size` 一致，不要凭报告标题推断。

## 改动原则

- 记录目录是历史证据，只增不改：修脚本不改数据，补说明不改原始日志。
- 移动文件后必须同步修正脚本里的相对路径（记录目录下的 `bench.sh` 通过
  `$script_dir/../../benchmark/run.py` 调用公共流程）。
- `benchmark/` 的公共流程改动后跑一次自检：
  `python3 -m unittest discover -s benchmark -p 'test_*.py'`。
- 详细 benchmark 流程见 `benchmark/README.md`，服务器连接信息见 `README.md`。
