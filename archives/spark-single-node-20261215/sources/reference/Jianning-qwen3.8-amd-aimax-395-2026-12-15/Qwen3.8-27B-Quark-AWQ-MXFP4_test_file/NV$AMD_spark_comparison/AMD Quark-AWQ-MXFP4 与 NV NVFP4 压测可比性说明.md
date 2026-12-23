# AMD Quark-AWQ-MXFP4 与 NV NVFP4 压测可比性说明

本说明对照 **AMD Spark 本次部署的 Qwen3.8-27B-Quark-AWQ-MXFP4** 与 **NV Spark 飞书报告中的 Qwen3.8-27B-NVFP4**。AMD 通过 AIPerf 0.14.0 复用 NV 报告的负载档位，按实际 token 数、并发和计时口径对照吞吐与延迟。实测差值代表两套部署的表现，包含权重量化、运行后端和硬件的共同影响。[跨硬件对比口径检查表](C:/Users/12102/Downloads/comparison-checklist.md) · [NV 原报告](https://ocnbq03by7t7.feishu.cn/wiki/ZsAQwt3oeiJS6pkRNaOcnP0rnBb)

## 1. 部署和压测配置

| 项目 | AMD Spark 本次配置 | NV Spark 历史记录 |
| --- | --- | --- |
| 模型与权重量化 | `amd/Qwen3.8-27B-Quark-AWQ-MXFP4`。宿主机模型目录 `/home/devv/models/Qwen3.8-27B-AMD`，挂载至容器 `/model`。 | `Qwen3.8-27B-NVFP4`。宿主机模型目录 `/opt/models/Qwen3.8-27B`，挂载至容器 `/models/Qwen3`。 |
| 引擎与镜像 | ROCm，`vllm/vllm-openai-rocm:latest`。 | CUDA，`vllm/vllm-openai:latest`。 |
| 启动参数 | TP=1，显存预算比例 0.8，上下文上限 16,384，最多 64 条调度序列，关闭前缀缓存。 | 报告中的重启配置为 TP=1、0.8、16,384、64，关闭前缀缓存。 |
| 模型服务与 tokenizer | 服务 ID 为 `Qwen/Qwen3.8-27B-AMD`，AIPerf 在宿主机用本地模型目录加载 tokenizer。 | 服务 ID 为 `Qwen3`，`vllm bench serve` 在容器内用 `/models/Qwen3` 加载 tokenizer。 |
| 接口与请求选项 | AIPerf 0.14.0 请求 `127.0.0.1:8000` 的流式 Chat 接口，开启 thinking，并传 `ignore_eos=true`。 | `vllm bench serve` 使用 `openai-chat` 后端，请求 `localhost:8000/v1/chat/completions`，开启 thinking。 |

NV 报告的首张启动截图使用上下文上限 8,192 和调度序列上限 8。报告同节的重启说明和容器命令截图确认这两个值改为 **16,384 和 64**，上表按重启配置对照。[NV 启动配置](https://ocnbq03by7t7.feishu.cn/wiki/ZsAQwt3oeiJS6pkRNaOcnP0rnBb#MvxEdLZFKou6WUxlVWvcGiI5nMg)

## 2. 负载分档和 NV 实测参照

NV 使用 `--dataset-name random --seed 0`。AMD 使用 `--prompt-corpus random --random-corpus-style vllm --random-range-ratio 0 --random-seed 0`，采用固定长度的 vLLM 风格合成负载。比较时按实际输入和输出 token 数对齐。[AIPerf 随机语料](https://docs.nvidia.com/aiperf/v0.14.0/reference/prompt-corpus-selection)

| 顺序 | AMD 压测配置 | NV 对应档与已知参照 |
| --- | --- | --- |
| 短请求 | 输入配置 77，输出上限 256，每档 50 条。先跑 C1，再跑 C2／4／8／16／32，最后跑 C50。 | NV C1 是 **50 成功、0 失败、输入合计 6,470、输出合计 12,800、1,135.08 秒、11.28 输出 tok/s**。NV 的 C64 档整轮只有 50 条，最多 50 条在途，AMD 用 C50／N50 对应该批突发请求。 |
| 稳定性 | 输入配置 9,216，输出上限 1,024，C8／16／64 各 500 条。 | NV 标注 `9K/1K`，列出 C8／16／64。C8 截图记录 **500 成功、0 失败、输入合计 4,634,210、输出合计 512,000、60.99 输出 tok/s**。 |
| 长输入扫描 | 输入配置 1,024／2,048／4,096／7,168／15,000，输出上限 1,024，每档 20 条，扫 C1／2／4／8。 | NV 的 1K 首档命令设输入 1,024、输出 1,024，其他输入档按原报告的 2K／4K／7K／15K 标签列示。1K、C1 截图记录 **20 成功、0 失败、输入合计 21,529、输出合计 20,480、11.30 输出 tok/s**。 |

各档的 NV 配置、截图和结果见原报告对应小节。[NV 短请求](https://ocnbq03by7t7.feishu.cn/wiki/ZsAQwt3oeiJS6pkRNaOcnP0rnBb#R3DJdZSLZoQYbvxcolUc7ZZVnbg) · [NV 稳定性](https://ocnbq03by7t7.feishu.cn/wiki/ZsAQwt3oeiJS6pkRNaOcnP0rnBb#L0wAdJ2f9oW21ex8mwtciAzEn9e) · [NV 长输入扫描](https://ocnbq03by7t7.feishu.cn/wiki/ZsAQwt3oeiJS6pkRNaOcnP0rnBb#BgFrdh94Tof05axjwDsc4fG6niK)

## 3. 两套部署的结果引用口径

1. **先对照实际工作量。** AMD 从 `profile_export.jsonl` 读取实际输入和输出 token。短请求 C1 用 NV 的 **50 条成功、平均输入 129.4 tokens、输出合计 12,800 tokens** 作参照。长输入和稳定性用表内的 NV 实测总量对照。AMD 的 2,048／4,096／7,168／15,000／9,216 是对应 NV 档名的配置值。输入长度不同的用例保留各自实测量。最长档用实际输入加 1,024 核对 16,384 的上下文预算。[AIPerf 导出文件](https://docs.nvidia.com/aiperf/v0.14.0/tutorials/metrics-analysis/working-with-profile-export-files)
2. **用相同的请求数和在途并发配对。** NV 短请求使用 `--request-rate inf --max-concurrency C`，AMD 使用 `--concurrency C` 补位。两边分别记录成功数、失败数和实际并发。NV 短请求 C64 与 AMD C50 按各 50 条请求的突发负载比较，稳定性 C64 按各 500 条的档位另行对照。[AIPerf 发压方式](https://docs.nvidia.com/aiperf/v0.14.0/benchmark-modes/load-generator-options-reference)
3. **以整轮纯输出吞吐为主。** 用成功请求的实际生成 token 总数除以该档整轮耗时。同档比较 TTFT P50/P95 时，两端须采用相同类型的首个有效流式输出。AMD 部署显式启用了 `qwen3` reasoning parser，计时要核对是否包含首个 reasoning 分块。原生 ITL 保留各自工具口径。吞吐和延迟差值用来描述 MXFP4／ROCm 与 NVFP4／CUDA 两套部署。[AIPerf 指标定义](https://docs.nvidia.com/aiperf/v0.14.0/reference/ai-perf-metrics-reference)

## 附录 A 部署命令

### AMD Spark

```bash
sudo docker run --name qwen38-amd \
  --device=/dev/kfd --device=/dev/dri --ipc=host \
  --mount type=bind,src=/home/devv/models/Qwen3.8-27B-AMD,dst=/model,readonly \
  -p 127.0.0.1:8000:8000 \
  vllm/vllm-openai-rocm:latest /model \
  --host 0.0.0.0 --port 8000 \
  --served-model-name Qwen/Qwen3.8-27B-AMD \
  --tensor-parallel-size 1 --dtype auto --kv-cache-dtype auto \
  --gpu-memory-utilization 0.8 \
  --max-model-len 16384 --max-num-seqs 64 \
  --disable-prefix-caching \
  --reasoning-parser qwen3 \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder
```

### NV Spark 历史部署

以下按飞书中的启动截图和同节记录的重启参数整理。[NV 启动配置](https://ocnbq03by7t7.feishu.cn/wiki/ZsAQwt3oeiJS6pkRNaOcnP0rnBb#MvxEdLZFKou6WUxlVWvcGiI5nMg)

```bash
docker run -d --name leaf-qwen3.8 --restart unless-stopped \
  --gpus all \
  -v /opt/models/Qwen3.8-27B:/models/Qwen3:ro \
  -v /home/leaf/.cache/huggingface:/root/.cache/huggingface \
  -p 8000:8000 --ipc=host \
  vllm/vllm-openai:latest \
  --model /models/Qwen3 --tokenizer /models/Qwen3 \
  --served-model-name Qwen3 \
  --tensor-parallel-size 1 --gpu-memory-utilization 0.8 \
  --max-model-len 16384 --max-num-seqs 64 \
  --disable-prefix-caching
```

## 附录 B AMD 压测命令

AMD 服务启动后在宿主机执行。脚本按短请求、稳定性、长输入的顺序运行。C1 完成后先核对成功数、实际 token 和 TTFT，再继续其余档位。[AIPerf 0.14.0 参数](https://docs.nvidia.com/aiperf/v0.14.0/reference/command-line-options)

```bash
bash <<'BASH'
set -euo pipefail

BASE_URL='http://127.0.0.1:8000'
MODEL_ID='Qwen/Qwen3.8-27B-AMD'
TOKENIZER='/home/devv/models/Qwen3.8-27B-AMD'
RUN_ROOT="amd-quark-awq-mxfp4-vs-nv-$(date +%Y%m%d-%H%M%S)"

curl -fsS --max-time 10 "$BASE_URL/v1/models" | python3 -c '
import json
import sys

ids = [model["id"] for model in json.load(sys.stdin)["data"]]
if sys.argv[1] not in ids:
    sys.exit(f"服务未发布目标模型 ID。当前 ID：{ids}")
' "$MODEL_ID"

run_case() {
  local isl="$1" osl="$2" concurrency="$3" requests="$4"
  local label="${5:-c${concurrency}}"
  local artifact_dir="$RUN_ROOT/isl${isl}-osl${osl}-${label}-n${requests}"

  aiperf profile \
    --url "$BASE_URL" --model "$MODEL_ID" --tokenizer "$TOKENIZER" \
    --endpoint-type chat --streaming --use-server-token-count --ui none \
    --prompt-corpus random --random-corpus-style vllm \
    --random-range-ratio 0 --random-seed 0 \
    --isl "$isl" --osl "$osl" \
    --num-dataset-entries "$requests" --dataset-sampling-strategy sequential \
    --concurrency "$concurrency" --request-count "$requests" \
    --extra-inputs '{"ignore_eos":true,"chat_template_kwargs":{"enable_thinking":true}}' \
    --request-timeout-seconds 900 \
    --server-metrics-formats json jsonl --export-level records \
    --artifact-dir "$artifact_dir"
}

run_case 77 256 1 50

python3 - "$RUN_ROOT/isl77-osl256-c1-n50/profile_export.jsonl" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as records:
    rows = [json.loads(line) for line in records if line.strip()]

if len(rows) != 50 or any(row.get("error") is not None for row in rows):
    sys.exit("C1 基准未达到 50 条全部成功，请检查逐请求结果。")

def metric(row, name):
    metrics = row.get("metrics") or {}
    return (metrics.get(name) or {}).get("value")

inputs = [metric(row, "input_sequence_length") for row in rows]
outputs = [metric(row, "output_token_count") for row in rows]
ttfts = [metric(row, "time_to_first_token") for row in rows]

if any(n is None or n <= 0 for n in inputs) or any(t is None for t in ttfts):
    sys.exit("C1 基准缺少有效输入 token 计数或 TTFT。")
if any(n != 256 for n in outputs):
    sys.exit("C1 基准存在实际输出未达到 256 tokens 的请求。")

total_input = sum(inputs)
print(f"AMD C1 实测输入 {total_input:g}，输出 {sum(outputs):g} tokens")
print(f"NV C1 参照输入 6470，输出 12800 tokens。输入差值 {total_input - 6470:+g}")
PY

for c in 2 4 8 16 32; do
  run_case 77 256 "$c" 50
done
run_case 77 256 50 50 nv-c64-n50

for c in 8 16 64; do
  run_case 9216 1024 "$c" 500
done

for isl in 1024 2048 4096 7168 15000; do
  for c in 1 2 4 8; do
    run_case "$isl" 1024 "$c" 20
  done
done
BASH
```
