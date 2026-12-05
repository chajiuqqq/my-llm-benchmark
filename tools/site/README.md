# AI 推理性能实测

中文静态站，收录 NVIDIA GB10 和 RTX PRO 5000 / 6000 上不同 TP、NUMA 和通信配置的模型实测。报告提供短提示吞吐、完整基准表、部署参数、测量数据和性能图。

## 静态编译与发布

站点由 Python 读取主仓库的本地文件静态编译，无需 Agent、模型 API 或知识库连接。Markdown 源文件留在主仓库，`site/public/` 只保存编译好的 HTML。以下命令均从主仓库根目录运行。

1. **更新来源**。将新收录的报告或附件加入 `tools/site/evidence-files.txt`。引入新的记录目录时，在 `tools/site/import_archive.py` 中维护路径映射。精选条目和矩阵的维护位置见下方「报告与矩阵」。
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

## 报告与矩阵

`evidence-files.txt` 逐项列出公开文档与附件。`import_archive.py` 将其中的归档别名映射到主仓库 `logging/`、`reports/` 和 `benchmark/` 下的来源，在临时目录中脱敏。`catalog.py` 定义精选测试批次、数值及图表引用。`cards/` 下的三张预览图来自 Chromium 对 HTML 性能卡 `#poster` 的截图，视口为 1050 × 720、2× 像素密度。修改相应数据或样式时请重新截图。

各数据表保留原报告的测量口径。`C` 表示请求并发，吞吐卡片展示合计输出 token/s。有多轮独立值时使用 `/` 并列显示。容量受限及未测档位在报告中标注。

首页硬件矩阵按 GPU 型号与数量分组，详情页每组模型配置仅保留短提示下单用户 TPS 最高的有效并发。原始单请求读数与精度、引擎、32K 冷 Prefill 来源在 `hardware.py` 中维护；多轮取中位数，不以总吞吐最大值选档。缺失精度不会使用 KV 精度代填，无实测的硬件组合明确标注缺失。

导航栏的 `model-matrix.html` 为模型性能矩阵，按模型名称（不区分大小写）字典排序，包含 Qwen3.6-35B-A3B、Qwen3.8-27B 和已收录实测的模型。表格列为模型、量化格式、GB10、Pro5000、Pro6000；每个 GPU 单元格同时展示 C1 单用户 TPS 与 C8 合计 TPS，并以小标注标明 C1 / C8 及各自 TP。量化格式单独列出，不同精度分别列行。同批多轮先取中位数，各指标再独立选择总 TPS 最高的配置。无实测或精度未注明时显示 `-`，已有实测的数值及精度均链接对应报告。

矩阵复用 `catalog.py` 与 `hardware.py`，`model_matrix.py` 补充归档中未列为首页摘要的有效批次（TP4 NUMA1 与原始权重独立 oneshot A/B）。新增报告时维护来源、精度、轮数与无效档位，再从主仓库运行 `python3 tools/site/build.py`。
