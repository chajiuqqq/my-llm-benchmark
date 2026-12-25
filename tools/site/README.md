# AI 推理性能实测

中文静态站，收录 NVIDIA GB10 和 RTX PRO 5000 / 6000 上不同 TP、NUMA 和通信配置的模型实测。报告提供短提示吞吐、完整基准表、部署参数、测量数据和性能图。

## 静态编译与发布

站点从 `tools/site/site.sqlite3` 的只读快照编译。库中保存报告、性能读数、硬件与厂商、图表及脱敏后的公开文档和附件。原始测试记录仍保存在主仓库。以下命令均从主仓库根目录运行。

1. **先更新数据库**。核对本轮 `deployment.md` 和 `deployment.json`，按下方「报告入库」准备导入文件，运行 `python3 tools/site/site_db.py 新报告.json`。报告和附件在同一个事务中写入，重复导入同一 ID 更新该条记录。
2. **编译**。使用 Python 3.10 或更新版本。首次配置环境或依赖变更时，执行 `python3 -m pip install -r tools/site/requirements.txt`。每次更新来源或页面后，执行 `python3 tools/site/build.py`。
3. **验证**。打开 `site/public/index.html`，从首页或模型矩阵进入本次更新的报告，核对数据、来源链接及相关附件。运行与 GitLab Pages CI 一致的产物检查：

   ```bash
   test -s site/public/index.html &&
     test -z "$(find site/public -type f ! -name '*.html' -print -quit)"
   ```

4. **发布到 GitLab Pages**。先在 `site/` 子仓库提交生成的 `public/`，将变更推送或合并到子仓库默认分支。`site/.gitlab-ci.yml` 会校验并直接发布这些 HTML。确认 `pages` 作业成功后，在主仓库用 `git add site` 记录新的子模块指针，与本次报告或构建源码改动一起提交并推送。

## Sites

子仓库 `site/.openai/hosting.json` 保存 Sites 项目 ID。在 `site/` 中执行：

```bash
python3 -c "import shutil; shutil.copytree('public', 'dist', dirs_exist_ok=True)"
```

通过 Sites 同步源码、保存版本并部署。站点访问权限在 Sites 中设置为公开。

## 报告入库

导入 JSON 是一次更新的输入。`id` 是稳定的报告标识。`files` 将发布路径映射到主仓库相对路径，`report.source` 指向其中的 Markdown 正文或库内已有正文。下面使用已收录的 GB300 记录示范字段。

```json
{
  "id": "qwen36-gb300-qwen3.6-35b-a3b",
  "report": {
    "family": "gb300", "model": "Qwen3.6-35B-A3B", "precision": "NVFP4",
    "date": "2026-12-08", "tp": 1, "source": "qwen36-gb300/README.md",
    "note": "GB300 · MTP-3 · C1 基础测试五轮，C8 峰值阶梯三轮",
    "values": {"1": 624.94, "8": 3181.49}, "rounds": {"1": 5, "8": 3}
  },
  "files": {"qwen36-gb300/README.md": "logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/README.md"}
}
```

`values` 使用合计输出 tok/s，仅填写有效档位。缺失档位省略。`rounds` 填写各档位实际轮数。新硬件或厂商先更新数据库的 `settings` 表。导入成功后执行 `python3 tools/site/build.py`，核对首页、模型矩阵和报告正文。数据库随主仓库版本管理，公开部署包只包含生成的站点文件。

## 报告与矩阵

`reports` 表按稳定 ID 保存报告。`payload` 中包含报告字段与吞吐数据，`performance` 保存精选报告的硬件详情。`archive_runs` 保存独立对比批次，`images` 保存图集引用，`files` 保存站点路径、来源路径及压缩快照，`redactions` 保存导入时使用的别名。`cards/` 下的三张预览图为截图来源。

各数据表保留原报告的测量口径。`C` 表示请求并发，吞吐卡片展示合计输出 token/s。有多轮独立值时使用 `/` 并列显示。容量受限及未测档位在报告中标注。

首页硬件矩阵按 GPU 型号与数量分组，详情页每组模型配置仅保留短提示下单用户 TPS 最高的有效并发。单请求读数与精度、引擎、32K 冷 Prefill 来源在库中维护。多轮取中位数，缺失精度和缺少实测的硬件组合在页面标明。

导航栏的 `model-matrix.html` 按厂商分组，组内按模型名称排序。每个模型占一行，硬件列为 GB10、Pro5000、Pro6000 和 GB300。每项读数旁以气泡标明权重格式，并注明并发和 TP。不同精度在同一单元格内分别展示。同批多轮先取中位数，再按精度为 C1、C8 分别选择合计 TPS 最高的有效配置。点击数值可查看对应报告。横线表示缺少有效读数。

## 部署 Profile

构建时读取根目录的 `profiles/profiles.json` 生成 `profiles.html`。同名配置按数组顺序分别展示。字段说明见 [profiles.md](../../profiles/profiles.md)。发布前检查环境变量和命令中是否包含敏感信息，页面会替换 `VLLM_HOST_IP` 和 `--master-addr` 的值。
