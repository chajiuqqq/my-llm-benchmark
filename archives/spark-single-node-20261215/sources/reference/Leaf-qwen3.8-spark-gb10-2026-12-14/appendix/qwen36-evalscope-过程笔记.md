# Qwen3.6-35B-A3B NVFP4 在 GB10 Spark 上的 EvalScope 测试过程笔记

记录日期：2026-12-14  
适用范围：复现 2026-12-10 至 12-11 的 C-Eval、GPQA-Diamond、HumanEval 单轮质量评测。模型已在 `leaf-qwen3.6` 容器中由 vLLM 提供 OpenAI 兼容接口；**EvalScope 在 Spark 宿主机的 Python 虚拟环境中运行**，无需进入模型容器。实测版本与参数以 [三份任务配置](#9-本次归档与参考资料)为准。

归档保存了 EvalScope 1.15.1 的生效配置和运行日志，未保存最初创建虚拟环境时输入的命令；第 2 节是按实测版本整理的**复现步骤**，第 5 节与实际评测配置逐项对应。

## 1. 核对模型服务

在 Spark 宿主机以 `leaf` 用户执行：

```bash
docker ps --filter 'name=leaf-qwen3.6'
docker logs --tail 50 leaf-qwen3.6
curl -fsS http://127.0.0.1:48170/v1/models
```

`/v1/models` 应能查到服务名 `Qwen3.6-35B-A3B`。后面 EvalScope 的 `--model` 必须使用这个**服务模型名**，不能用宿主机模型目录或 Docker 容器名代替。若接口不通，先检查容器和端口映射，再启动测试。本次启动日志记录的部署是 NVFP4 模型、vLLM 0.34.0、`gpu_memory_utilization=0.6`、`max_model_len=262144`、`max_num_seqs=64`、`max_num_batched_tokens=8192`、MTP 3 tokens；图示见[部署与评测总览 PNG](<C:/Users/01260094/Documents/ChatGPT/learning/qwen36-gb10-deployment-evalscope-overview-2026-12-14.png>)。

## 2. 建立独立虚拟环境

本机 Debian 的系统 Python 受 PEP 668 管理；将 EvalScope 装入用户目录的虚拟环境。EvalScope 1.15.1 要求 Python **3.11 或更高**。HumanEval 需要 Docker 沙箱依赖，因此直接安装带 `sandbox` extra 的固定版本。[安装说明](https://evalscope.readthedocs.io/en/v1.15.1/get_started/installation.html)、[沙箱说明](https://evalscope.readthedocs.io/en/v1.15.1/user_guides/sandbox.html)。

```bash
python3.11 --version
python3.11 -m venv /home/leaf/evalscope-venv
/home/leaf/evalscope-venv/bin/python -m pip install --upgrade pip
/home/leaf/evalscope-venv/bin/python -m pip install 'evalscope[sandbox]==1.15.1'
/home/leaf/evalscope-venv/bin/python -m pip show evalscope
```

如 `python3.11 -m venv` 提示缺少 venv 组件，先用系统包管理器安装对应的 `python3.11-venv`，再重试。交互操作可用 `source /home/leaf/evalscope-venv/bin/activate`；以下后台命令直接使用虚拟环境内的 `evalscope` 绝对路径，重新登录后仍能找到同一版本。

## 3. HumanEval 前检查 Docker 沙箱

HumanEval 会执行模型生成的 Python 代码。本次配置使用 Docker 引擎，镜像为 `python:3.11-slim`，评测器并发 8 时创建了 8 个沙箱。[EvalScope 沙箱说明](https://evalscope.readthedocs.io/en/v1.15.1/user_guides/sandbox.html)。

```bash
docker info
docker image inspect python:3.11-slim
docker run --rm python:3.11-slim python -V
```

旧轮次曾因 Docker 守护进程访问 `registry-1.docker.io` 超时，无法拉取 `python:3.11-slim`，导致沙箱池为空、HumanEval 的 0% **无效**。如果镜像不存在，先让 Docker 守护进程能获取镜像，再用 `docker pull python:3.11-slim` 和上面的 `docker run` 验证。终端中 `curl` 经代理成功，不等于 Docker 守护进程也会自动使用该代理。`eval1` 新轮次的控制台日志确认 8 个沙箱正常启动。[旧故障日志](<C:/Users/01260094/Desktop/eval/evalscope-eval/humaneval/console-20261211-011016.log>)、[新轮次日志](<C:/Users/01260094/Desktop/eval1/evalscope-eval/humaneval/console-20261211-064145.log>)。

## 4. 本轮共用的评测设置

三轮均通过 ModelScope 获取固定选定的数据集，使用 `--seed 42`、`--eval-batch-size 8`、`temperature=0`、`max_tokens=64000`、请求超时 1,800 秒，且不加 `--limit`、不加 `--use-cache`。C-Eval 默认 5-shot；GPQA-Diamond 与 HumanEval 为 0-shot。保存的配置均记录 `repeats: 1`、`use_cache: null`。EvalScope 在 `openai_api` 模式下的 `--eval-batch-size 8` 表示评测器最多同时发送 8 个 API 请求；它不是 `max_tokens`，也不等于 vLLM 配置的 `max_num_seqs=64`。[EvalScope 1.15.1 参数说明](https://evalscope.readthedocs.io/en/v1.15.1/get_started/parameters.html)。

数据集名称与输出目录对应如下：

| 数据集参数 | 本次归档工作目录 | 范围 |
| --- | --- | --- |
| `ceval` | `/home/leaf/evalscope-eval/ceval` | 52 学科，1,346 题 |
| `gpqa_diamond` | `/home/leaf/evalscope-eval/qpga` | 198 题；`qpga` 是当时目录名的拼写，数据集名仍是 `gpqa_diamond` |
| `humaneval` | `/home/leaf/evalscope-eval/humaneval` | 164 题，Docker 沙箱评分 |

以下三项建议**依次运行**，前一项结束后再启动下一项，以保持与本轮单任务测试条件一致。每段先生成带时间戳的控制台日志，再由 `nohup` 在后台启动；每段最后的 `echo` 打印 PID 与日志路径，建议保存。EvalScope 会在 `--work-dir` 下自动创建时间戳目录，内含配置、预测、逐题评分、报告与内部日志。[输出目录格式](https://evalscope.readthedocs.io/en/v1.15.1/get_started/parameters.html)。

## 5. 三个数据集的后台测试命令

### 5.1 C-Eval

```bash
LOG_DIR=/home/leaf/evalscope-eval/ceval
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/console-$(date +%Y%m%d-%H%M%S).log"
nohup /home/leaf/evalscope-venv/bin/evalscope eval \
  --model Qwen3.6-35B-A3B \
  --eval-type openai_api \
  --api-url http://127.0.0.1:48170/v1 \
  --api-key EMPTY \
  --dataset-hub modelscope \
  --datasets ceval \
  --seed 42 \
  --eval-batch-size 8 \
  --generation-config '{"temperature":0,"max_tokens":64000,"timeout":1800}' \
  --work-dir "$LOG_DIR" \
  > "$LOG" 2>&1 < /dev/null &
echo "PID=$!  LOG=$LOG"
```

本轮记录：1,220/1,346，**90.64%**；约 **2 小时 12 分 15 秒**。不要加 `--limit 5`：该参数会把每个学科限制为 5 题，只适合流程试跑，成绩与本轮 1,346 题不同。

### 5.2 GPQA-Diamond

```bash
LOG_DIR=/home/leaf/evalscope-eval/qpga
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/console-$(date +%Y%m%d-%H%M%S).log"
nohup /home/leaf/evalscope-venv/bin/evalscope eval \
  --model Qwen3.6-35B-A3B \
  --eval-type openai_api \
  --api-url http://127.0.0.1:48170/v1 \
  --api-key EMPTY \
  --dataset-hub modelscope \
  --datasets gpqa_diamond \
  --seed 42 \
  --eval-batch-size 8 \
  --generation-config '{"temperature":0,"max_tokens":64000,"timeout":1800}' \
  --work-dir "$LOG_DIR" \
  > "$LOG" 2>&1 < /dev/null &
echo "PID=$!  LOG=$LOG"
```

本轮记录：164/198，**82.83%**；约 **2 小时 46 分 39 秒**。日志有两次请求超时后重试，最后 198 题均完成。数据集参数应写 `gpqa_diamond`，不能写作目录拼写 `qpga`。

### 5.3 HumanEval

确认第 3 节的 Docker 沙箱检查通过后执行：

```bash
LOG_DIR=/home/leaf/evalscope-eval/humaneval
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/console-$(date +%Y%m%d-%H%M%S).log"
nohup /home/leaf/evalscope-venv/bin/evalscope eval \
  --model Qwen3.6-35B-A3B \
  --eval-type openai_api \
  --api-url http://127.0.0.1:48170/v1 \
  --api-key EMPTY \
  --dataset-hub modelscope \
  --datasets humaneval \
  --seed 42 \
  --eval-batch-size 8 \
  --generation-config '{"temperature":0,"max_tokens":64000,"timeout":1800}' \
  --sandbox '{"enabled":true,"engine":"docker"}' \
  --work-dir "$LOG_DIR" \
  > "$LOG" 2>&1 < /dev/null &
echo "PID=$!  LOG=$LOG"
```

本轮记录：143/164，**Pass@1 87.20%**；约 **26 分 30 秒**。如果出现 `Sandbox pool is empty`，先检查 Docker 沙箱启动及镜像获取，不要直接把报告里的 0% 当成模型代码能力。

## 6. 断线后检查进程与日志

`nohup ... &` 使任务不依赖当前交互终端的挂起信号，重新登录后可按进程和文件查进度。`jobs -l` 只列当前 shell 的后台任务，**新登录的 shell 看不到旧 shell 的 job 列表**。

```bash
pgrep -af 'evalscope eval'
ps -ef | grep '[e]valscope eval'
tail -n 60 /home/leaf/evalscope-eval/qpga/console-*.log
tail -F /home/leaf/evalscope-eval/qpga/console-*.log
docker logs --tail 50 leaf-qwen3.6
```

上面的 `qpga` 可替换为 `ceval` 或 `humaneval`。若目录有多份日志，先用 `ls -lt /home/leaf/evalscope-eval/qpga/console-*.log` 找到对应的最新文件，再对该**单个文件**执行 `tail -F`；按 `Ctrl+C` 只退出日志跟随，不停止后台评测。评测器结束后，`pgrep` 不再显示进程，控制台日志应出现 `Finished evaluation`。仅凭 HTTP 200 或进度条短暂停在 0% 不能判断最终得分。

## 7. 查看输出、核对成绩

每次运行会在工作目录下建立类似 `20261211_072047` 的时间戳子目录。核对顺序：

1. `configs/task_config.yaml`：确认模型、数据集、批次、seed、`max_tokens`、沙箱和 `use_cache`。
2. `logs/eval_log.log`：确认 `Finished evaluation`，查看超时和重试。
3. `reports/Qwen3.6-35B-A3B/<dataset>.json`：读取 `metrics` 的分数与 `execution_summary` 的完成数。
4. `predictions/` 与 `reviews/`：需要排查个别错误时核对逐题预测与评分。HumanEval 要看代码执行状态，不能只看 `succeeded=164`。

从三个工作目录各取最新的结构化报告，快速打印分数与完成数：

```bash
/home/leaf/evalscope-venv/bin/python - <<'PY'
from pathlib import Path
import json

root = Path('/home/leaf/evalscope-eval')
for folder, dataset in [('ceval', 'ceval'), ('qpga', 'gpqa_diamond'), ('humaneval', 'humaneval')]:
    files = sorted((root / folder).glob(f'*/reports/Qwen3.6-35B-A3B/{dataset}.json'))
    if not files:
        print(folder, '没有找到报告')
        continue
    report = json.loads(files[-1].read_text())
    metric = report['metrics'][0]
    done = report['execution_summary']
    print(folder, f"{metric['num_correct']}/{metric['num']}",
          f"{metric['score'] * 100:.2f}%",
          f"完成={done['succeeded']} 错误={done['errored']}")
PY
```

本次报告及完整分析见[测试报告](<C:/Users/01260094/Documents/ChatGPT/learning/evalscope-qwen36-35b-a3b-gb10-eval1-report-2026-12-14.md>)。EvalScope 的 `Avg Thpt` 是报告中的请求级统计，不是服务端总吞吐；本轮非流式 API 归档没有 TTFT/TPOT。官方说明：TTFT 采集需要在生成配置中启用 `stream=true`，但这会改变本轮请求方式，不应与这次数据直接当作同配置比较。[性能参数说明](https://evalscope.readthedocs.io/en/v1.15.1/get_started/parameters.html)。

## 8. 中断续跑与问题定位

- **中断后续跑**：保持模型、数据集、提示模板、生成参数及评分配置不变，在原命令后加 `--use-cache /home/leaf/evalscope-eval/<数据集>/<时间戳目录>`。路径应指向包含 `predictions/`、`reviews/`、`reports/`、`configs/` 的目录，而不是其中某个子目录。EvalScope 按样本 ID 复用已有结果，补跑缺失样本。[官方续跑说明](https://evalscope.readthedocs.io/en/v1.15.1/get_started/basic_usage.html)。
- **旧评分有环境故障**：如果模型预测已经保存、但 HumanEval 旧评分来自失败的沙箱，在 `--use-cache` 之外加 `--rerun-review`，让评测器重新执行代码验证。不能只复用错误的旧评分。[缓存与重评参数](https://evalscope.readthedocs.io/en/v1.15.1/get_started/parameters.html)。
- **GPQA 长尾**：本次两次请求超时后重试成功；P99 请求耗时 4,267.82 秒。`timeout=1800` 是单次请求的设置，含重试的样本记录可能更长；没有服务端同期指标时，不能单独断定 GPU 或网络瓶颈。
- **生成上限**：C-Eval 与 GPQA 各有一题到 `max_tokens=64000` 仍未给最终选项，被计为错误。HumanEval 有一题也到达上限，但提取代码通过。增大 `max_tokens` 可能进一步增加耗时，不能保证提高正确率。
- **数据版本**：三份配置均选择固定数据集与 `seed=42`，但 `dataset_revision` 未固定。要跨日期严格复现，应保存本次数据归档及 `task_config.yaml` 中的评测指纹，不要仅凭同一数据集名称视为完全相同样本版本。

## 9. 本次归档与参考资料

| 项目 | 路径 |
| --- | --- |
| C-Eval 生效配置 | [task_config.yaml](<C:/Users/01260094/Desktop/eval1/evalscope-eval/ceval/20261210_092509/configs/task_config.yaml>) |
| GPQA-Diamond 生效配置 | [task_config.yaml](<C:/Users/01260094/Desktop/eval1/evalscope-eval/qpga/20261211_072047/configs/task_config.yaml>) |
| HumanEval 生效配置 | [task_config.yaml](<C:/Users/01260094/Desktop/eval1/evalscope-eval/humaneval/20261211_064155/configs/task_config.yaml>) |
| EvalScope 官方说明 | [v1.15.1 安装](https://evalscope.readthedocs.io/en/v1.15.1/get_started/installation.html) · [API 评测示例](https://evalscope.readthedocs.io/en/v1.15.1/get_started/basic_usage.html) · [参数](https://evalscope.readthedocs.io/en/v1.15.1/get_started/parameters.html) · [Docker 沙箱](https://evalscope.readthedocs.io/en/v1.15.1/user_guides/sandbox.html) |

本笔记中的完整命令按 `eval1` 归档的生效配置整理，用于**重新执行同设置的新轮次**；它们不修改现有评测归档。
