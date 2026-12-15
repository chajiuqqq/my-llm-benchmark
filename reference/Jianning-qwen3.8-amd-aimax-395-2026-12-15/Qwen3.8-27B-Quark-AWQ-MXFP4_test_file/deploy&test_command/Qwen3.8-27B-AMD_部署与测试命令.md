# Qwen3.8-27B-AMD 部署与 AIPerf 测试命令

## 1. 部署 AMD 服务

在 AMD 主机的 Bash 中执行。容器从主机目录 /home/devv/models/Qwen3.8-27B-AMD 只读加载模型，服务对主机本地开放 127.0.0.1:8000。

```bash
docker run --name Qwen3.8-27B-AMD \
  --device=/dev/kfd \
  --device=/dev/dri \
  --ipc=host \
  --security-opt seccomp=unconfined \
  --mount type=bind,src=/home/devv/models/Qwen3.8-27B-AMD,dst=/model,readonly \
  -p 127.0.0.1:8000:8000 \
  -e SERVED_MODEL_NAME=Qwen3.8-27B-AMD \
  ghcr.io/asf0/strix-vllm:0.2.0 /model \
  --tensor-parallel-size 1 \
  --dtype auto \
  --kv-cache-dtype auto \
  --gpu-memory-utilization 0.8 \
  --max-model-len 16384 \
  --max-num-seqs 64 \
  --enable-prefix-caching \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3}' \
  --reasoning-parser qwen3 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder
```

这条命令前台运行。在同一台主机另开 Bash，等待服务就绪后检查返回的模型 ID 为 `Qwen3.8-27B-AMD`。

```bash
curl --fail --silent --show-error http://127.0.0.1:8000/v1/models
```

## 2. 运行 AIPerf 批量测试

将随附的 `amd_nv_aiperf.sh` 放到 AMD 主机的 `/home/devv/JN_test/`。在可调用 `aiperf` 和 `python3` 的环境中执行以下命令。

```bash
cd /home/devv/JN_test
bash amd_nv_aiperf.sh
```

脚本按表中顺序逐档运行 13 个 AMD 用例。ISL 和 OSL 是脚本设定的 token 长度，实际输入和输出 token 数以服务端计数为准。

| 用例 | ISL | OSL | 并发档位 | 每档请求数 |
|---|---:|---:|---|---:|
| Short（`short-c*`） | 77 | 256 | 1、2、4、8、16、32 | 50 |
| Long 1K（`long-1k-c*`） | 1024 | 1024 | 1、2、4、8 | 20 |
| 长稳（`stable-c*`） | 9216 | 1024 | 8、16、64 | 500 |

每档使用 Chat 流式请求和本地模型目录里的 tokenizer，并启用服务端 token 统计。随机语料风格为 `vllm`，长度随机范围为 0，随机种子为 0。数据集条目数等于该档请求数，按顺序采样。请求设定 `ignore_eos=true` 和 `enable_thinking=true`，单请求超时为 900 秒，等待模型就绪超时为 30 秒。

## 3. 单档复测示例

以下命令按脚本中的 `short-c1` 参数运行一次，并在当前目录创建独立的产物目录。其他档位可按上表替换 `--isl`、`--osl`、`--concurrency`，同时将 `--num-dataset-entries` 和 `--request-count` 设为同一个请求数。

```bash
(
  set -o pipefail
  out=$(mktemp -d 'short-c1-XXXXXX') || exit 1
  aiperf profile \
    --url http://127.0.0.1:8000 \
    --model Qwen3.8-27B-AMD \
    --tokenizer /home/devv/models/Qwen3.8-27B-AMD \
    --endpoint-type chat --streaming --use-server-token-count --ui none \
    --prompt-corpus random --random-corpus-style vllm \
    --random-range-ratio 0 --random-seed 0 \
    --isl 77 --osl 256 \
    --num-dataset-entries 50 --dataset-sampling-strategy sequential \
    --concurrency 1 --request-count 50 \
    --extra-inputs '{"ignore_eos":true,"chat_template_kwargs":{"enable_thinking":true}}' \
    --request-timeout-seconds 900 --wait-for-model-timeout 30 \
    --server-metrics-formats json jsonl --export-level records \
    --artifact-dir "$out/short-c1" </dev/null 2>&1 | tee "$out/short-c1.log"
)
```

## 4. 批量测试产物

脚本会在当前目录下创建 `amd-aiperf-YYYYMMDD-HHMMSS-XXXXXX/`，并在终端打印目录名。

| 文件或路径 | 内容 |
|---|---|
| `run.log` | 整轮运行日志 |
| `cases.txt`、`exit-codes.tsv` | 用例参数和各档退出码 |
| `<用例>.log` | 单档命令输出 |
| `<用例>/profile_export_console.txt` | 单档控制台汇总 |
| `<用例>/profile_export.jsonl`、`<用例>/profile_export_aiperf.json` | 逐请求记录和单档统计汇总 |
| `comparison.csv` | AMD 成功与失败请求数、实际 token 总量、输出吞吐、TTFT P50/P95，以及脚本内置的 NVIDIA 参照数据 |

NVIDIA 数据来自脚本内置的 4 档实测参照。脚本在 AMD 退出码为 0、导出完整、成功数达到计划值，且双方成功数与实际输入、输出 token 总量均一致时，计算输出 token 吞吐差。
