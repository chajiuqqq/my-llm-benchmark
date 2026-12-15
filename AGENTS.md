# AGENTS.md

LLM 推理性能基准仓库。目录职责固定，改动前先看这里。

## 目录约定

| 目录 | 放什么 | 不放什么 |
|---|---|---|
| `benchmark/` | 只放公共测试脚本：`run.py` / `summarize.py` / `llm_decode_bench.py` / `test_workflow.py` | 各记录专属脚本、测试产出的原始数据、部署脚本 |
| `deployment/` | 模型部署脚本：compose、deploy.sh、镜像补丁、Bento 迁移材料 | 任何 `.log` / `.csv` / `decode*.json` 等测试数据 |
| `logging/` | 测试日志与原始记录，按 `显卡-模型-引擎-TP-PP` 命名；**该记录专属的 bench/smoke/分析脚本也放在这里** | 部署脚本（应归入 `deployment/`）、跨记录复用的公共脚本（应归入 `benchmark/`） |
| `reports/` | 额外整理的测试报告（跨记录汇总、对比结论） | 原始 benchmark JSON |
| `reference/` | 同事、社区等提供的外部报告及附件 | 本仓库实测记录 |
| `tools/site/` | 站点构建脚本、发布清单和页面素材 | 测试原始记录 |
| `site/` | 子仓库，AI 推理性能实测站点 | 手工编辑生成的 `public/` 产物 |

更新或发布站点时，按[站点静态编译与发布流程](tools/site/README.md#静态编译与发布)操作。
新增或修订报告时，先核对本轮部署记录，将站点数据和公开附件写入 `tools/site/site.sqlite3`，再从数据库构建、验证和发布站点。保留 `logging/` 下的原始记录。

## 命名规则

- 外部报告及附件必须放在 `reference/author-model-topic-date/` 子目录中，禁止直接放在
  `reference/` 根目录。依次填写作者、模型、主题和报告日期（`YYYY-MM-DD`），
  例如 `reference/Leaf-qwen3.6-eval-2026-12-14/`。

- `logging/` 下的目录名格式：`显卡-模型-引擎-TP-PP`，例如
  `pro5000-deepseek-v4.1-flash-vllm-tp8-pp1`、`pro6000-deepseek-v4-flash-vllm-tp2-pp1`、
  `gb10-qwen3.6-35b-a3b-vllm-tp1-pp1`。同一模型同一并行度但不同 checkpoint 或
  硬件时，在末尾追加限定词（如 `-nvfp4`、`-uncensored-fp8`、`-v1-gpu45`、
  `-bento-debug-20261125-26`）。
- 显卡前缀取该记录实测卡型的简写，全小写、无空格：`pro6000`（RTX PRO 6000）、
  `pro5000`（RTX PRO 5000）、`gb10`（NVIDIA GB10）。前缀必须与该记录
  `deployment.md` / `gpu-memory.log` 里的卡型一致，不要凭报告标题推断；同一卡型
  不同容量或功耗版本（如 Max-Q）时追加限定词。
- 目录名里的 TP/PP 必须与该记录启动日志中的 `tensor_parallel_size` /
  `pipeline_parallel_size` 一致，不要凭报告标题推断。

## 每次测试必须落盘的部署记录

每次测试都要在 `logging/<记录>/<本轮目录>/` 下留一份 `deployment.md`（人类可读的
部署说明）和一份 `deployment.json`（机器可读，供后续汇总）。**测试跑完但这两份文件
缺失，视为本轮记录不完整，不得据其出报告或做跨记录对比。**

必须落盘的内容：

| 字段 | 要求 |
|---|---|
| 测试开始时间 | ISO 8601 带时区，脚本起跑时刻（不是服务启动时刻） |
| 测试结束时间 | ISO 8601 带时区，全部轮次跑完时刻；异常退出时也必须写 |
| 部署方式 | `docker run` / compose / k8s；容器名、镜像 digest、端口 |
| 主机与硬件 | 主机名/IP、卡型、卡数、驱动版本、有无 NVLink |
| 权重与离线 | 权重路径、挂载方式、是否 `HF_HUB_OFFLINE=1` |
| 关键启动参数 | TP/PP、上下文上限、槽位、batched tokens、显存利用率、KV dtype、推测解码与 Engram 等本轮实际取值 |
| 服务就绪情况 | 启动到就绪耗时、`/v1/models` 校验结果、冒烟结果、KV cache tokens |
| 显存占用 | **四个时点**各一份 `nvidia-smi` 原始输出：测试前（腾退后/服务启动前）、服务就绪后、测试进行中、测试结束且容器清理后；每份带时间戳 |
| 腾退与恢复 | 停用/缩容了哪些 deployment 或版本，恢复结果与退出码 |

显存采样用完整字段，不要只留合计数：

```bash
# 四次采样都写进同一份 gpu-memory.log，前面各带时间戳
{
  echo "### $(date -Is) <时点说明>"
  nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw \
    --format=csv
} >> gpu-memory.log
```

时间与显存都要由脚本现场采集，不要事后手填或从别的记录复制。`deployment.md` 可以
手写补充背景和判断，但时间、显存、镜像 digest、启动参数必须能在同目录的
`server.log`、`gpu-memory.log`、`maintenance.log` 里找到对应证据。

## 改动原则

- 记录目录是历史证据，只增不改：修脚本不改数据，补说明不改原始日志。
- 移动文件后必须同步修正脚本里的相对路径（记录目录下的 `bench.sh` 通过
  `$script_dir/../../benchmark/run.py` 调用公共流程）。
- `benchmark/` 的公共流程改动后跑一次自检：
  `python3 -m unittest discover -s benchmark -p 'test_*.py'`。
- 新增或修改记录脚本时，必须在脚本里加上时间戳与显存采样（见上一节），并把
  `deployment.md` / `deployment.json` / `gpu-memory.log` 的写入放进 `trap` 的收尾
  流程，保证中断和失败也能落盘。
- 详细 benchmark 流程见 `benchmark/README.md`，服务器连接信息见 `README.md`。
