# 模型运行 Profile 汇总

[逐行注释示例](profile_example.json) 使用 JSONC 语法。程序读取配置时请使用标准 JSON 文件 [profiles.json](profiles.json)。

[模型配置总表](profiles.json) 的顶层数组每项对应一个具体模型，`model_id` 包含量化版本，`vendor` 填写基础模型厂商，部署配置放在该项的 `profiles` 数组中。`image` 为镜像引用，`image_id` 为部署时记录的镜像 ID。`command` 默认为 `vllm serve /model`，`envs` 保存环境变量。

模型和各个 profile 的 `description` 默认为空字符串。每个 profile 用 `hardware_name` 和 `engine_version` 记录硬件名称及推理引擎版本。`gpu_count` 为整组 GPU 卡数，取启动参数中的 TP × PP，存为整数。`total_vram_gb` 表示单卡标称容量（GB），GB10 按每台 128 GB 统一内存填写，双机不累加。`vram_gb` 保留部署占用估值。

`args` 以完整选项名为键，参数值统一用字符串，包含数字和 JSON 文本。无值开关用布尔值 `true`，拼接命令时只追加选项名。例如 `"--no-enable-prefix-caching": true` 表示关闭前缀缓存。

双机配置在同一层记录 leader，在 `worker` 中记录第二台机器的完整命令和环境变量，两端使用相同镜像。复用时需将权重挂载到 `/model`，并按实际网络调整地址和网卡。

Profile 命名规则：`<backend>-<hardware>-<precision>-tp<N>-pp<M>`

- `backend`：推理引擎（`vllm` / `sglang`）。
- `hardware`：适配的硬件平台。
- `precision`：权重精度；声明 `--quantization` 时取其值，否则按原生 BF16 记为 `bf16`。
- `tp<N>` / `pp<M>`：取 `--tensor-parallel-size` / `--pipeline-parallel-size`；未声明时记为 `tp?` / `pp?`。

生成模型的推荐配置均开启前缀缓存。

## 硬件维度

| 硬件代号 | 平台 | 覆盖情况 |
| --- | --- | --- |
| `pro6000` | RTX PRO 6000 Blackwell（PCIe，`sm_120`） | MiniMax-M2.7、Qwen3-8B、Qwen3.6-35B-A3B、DeepSeek-V4-Flash-0731、Qwen3.5-397B-A17B-NVFP4 |
| `gb10` | DGX Spark（GB10，统一内存） | Qwen3.6 NVFP4、Qwen4 FP8 |
| `gb300` | GB300 | Qwen3.6 NVFP4、DeepSeek-V4.1-Flash NVFP4 |

现有 profile 迁到 GB10 / GB300 前需要重调的硬件敏感项：

- 并行度：`--tensor-parallel-size`（显存与互联带宽变化）。
- 通信：`--disable-custom-all-reduce`、`NCCL_P2P_DISABLE`、`--enable-pcie-oneshot-allreduce`、`allreduce_mode` —— 这些都是为 PCIe 拓扑绕过 DMA/P2P 停滞而设，NVLink 平台通常应去掉。
- 内核后端：`--attention-backend flashinfer`、`--fp4-gemm-backend b12x`、`--moe-runner-backend b12x`。
- 显存预算：`--gpu-memory-utilization` / `--mem-fraction-static`（GB10 为统一内存，取值逻辑不同）。
- 量化可用性：`--quantization modelopt_fp4`、`--kv-cache-dtype fp8_e4m3` 是否被目标平台支持。

## 目录

| 模型名称 | Profile | backend | hardware | precision | TP | PP |
| --- | --- | --- | --- | --- | --- | --- |
| [DeepSeek-V4-Flash-0731](#deepseek-v4-flash-0731) | [`vllm-pro6000-fp8-tp2-pp1`](#profile-vllm-pro6000-fp8-tp2-pp1) | vllm | pro6000 | fp8 | 2 | 1 |
| [DeepSeek-V4.1-Flash-NVFP4](#deepseek-v41-flash-nvfp4) | [`vllm-gb300-nvfp4-tp1-pp1`](#profile-vllm-gb300-nvfp4-tp1-pp1) | vllm | gb300 | nvfp4 | 1 | 1 |
| [MiniMax-M2.7](#minimax-m27) | [`vllm-pro6000-bf16-tp4-pp1`](#profile-vllm-pro6000-bf16-tp4-pp1) | vllm | pro6000 | bf16 | 4 | 1 |
| [Qwen3-8B](#qwen3-8b) | [`vllm-pro6000-bf16-tp1-pp1`](#profile-vllm-pro6000-bf16-tp1-pp1-qwen3-8b) | vllm | pro6000 | bf16 | 1 | 1 |
| [Qwen3-Embedding-4B](#qwen3-embedding-4b) | [`vllm-gb10-bf16-tp1-pp1`](#profile-vllm-gb10-bf16-tp1-pp1-qwen3-embedding-4b) | vllm | gb10 | bf16 | 1 | 1 |
| [Qwen3-Embedding-4B](#qwen3-embedding-4b) | [`sglang-gb10-bf16-tp1-pp1`](#profile-sglang-gb10-bf16-tp1-pp1-qwen3-embedding-4b) | sglang | gb10 | bf16 | 1 | 1 |
| [Qwen3-Reranker-4B](#qwen3-reranker-4b) | [`vllm-gb10-bf16-tp1-pp1`](#profile-vllm-gb10-bf16-tp1-pp1-qwen3-reranker-4b) | vllm | gb10 | bf16 | 1 | 1 |
| [Qwen3-Reranker-4B](#qwen3-reranker-4b) | [`sglang-gb10-bf16-tp1-pp1`](#profile-sglang-gb10-bf16-tp1-pp1-qwen3-reranker-4b) | sglang | gb10 | bf16 | 1 | 1 |
| [Qwen3.5-397B-A17B-NVFP4](#qwen35-397b-a17b-nvfp4) | [`sglang-pro6000-nvfp4-tp4-pp1`](#profile-sglang-pro6000-nvfp4-tp4-pp1) | sglang | pro6000 | nvfp4 | 4 | 1 |
| [Qwen3.6-35B-A3B](#qwen36-35b-a3b) | [`vllm-pro6000-bf16-tp1-pp1`](#profile-vllm-pro6000-bf16-tp1-pp1-qwen36-35b-a3b) | vllm | pro6000 | bf16 | 1 | 1 |
| [Qwen3.6-35B-A3B-NVFP4](#qwen36-35b-a3b-nvfp4) | [`vllm-gb10-nvfp4-tp1-pp1`](#profile-vllm-gb10-nvfp4-tp1-pp1) | vllm | gb10 | nvfp4 | 1 | 1 |
| [Qwen3.6-35B-A3B-NVFP4](#qwen36-35b-a3b-nvfp4) | [`vllm-gb300-nvfp4-tp1-pp1`](#profile-vllm-gb300-nvfp4-tp1-pp1-qwen36) | vllm | gb300 | nvfp4 | 1 | 1 |
| [Qwen4-35B-A3B-FP8](#qwen4-35b-a3b-fp8) | [`vllm-gb10-fp8-tp1-pp1`](#profile-vllm-gb10-fp8-tp1-pp1) | vllm | gb10 | fp8 | 1 | 1 |

<a id="deepseek-v4-flash-0731"></a>

## DeepSeek-V4-Flash-0731

<a id="profile-vllm-pro6000-fp8-tp2-pp1"></a>

### `vllm-pro6000-fp8-tp2-pp1`

- 基础配置：`engine=vllm`，`name=ds4-flash-0731`，`engine_port=8000`，`allreduce_mode=default`
- 镜像：`ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522`
- 硬件：`pro6000`（RTX PRO 6000 Blackwell，PCIe）
- 备注：`ALLREDUCE_MODE` 环境变量可覆盖 `allreduce_mode`

```yaml
envs:
  HF_HOME: /root/.cache/huggingface
  LOAD_FORMAT: safetensors
  NCCL_P2P_DISABLE: "1"
```

```text
--model /models/DeepSeek-V4-Flash-0731
--tensor-parallel-size 2
--decode-context-parallel-size 1
--max-model-len 1048576
--max-num-seqs 8
--max-num-batched-tokens 4096
--gpu-memory-utilization 0.975
--mode dspark
--draft-tokens 5
--override-generation-config {"temperature":1.0,"top_p":1.0}
--disable-custom-all-reduce
--enable-prefix-caching
```

<a id="deepseek-v41-flash-nvfp4"></a>

## DeepSeek-V4.1-Flash-NVFP4

<a id="profile-vllm-gb300-nvfp4-tp1-pp1"></a>

### `vllm-gb300-nvfp4-tp1-pp1`

- 运行镜像：ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram。
- TP1 / PP1，上下文 1048576，每批最多 8192 tokens，最多 24 个并发序列，显存利用率 0.97，fp8_ds_mla KV，UVA 卸载 routed experts（140 GiB），Engram CPU offload。加载该权重需要镜像内的 MXFP4 Engram 补丁。
- 推测解码使用 DSpark，每步预测 2 个 token。
- 权重只读挂载：`/data/DeepSeek-V4.1-Flash-NVFP4 → /models/DeepSeek-V4.1-Flash-NVFP4`。

```text
/models/DeepSeek-V4.1-Flash-NVFP4
--served-model-name DeepSeek-V4.1-Flash-NVFP4
--tokenizer-mode deepseek_v41
--offload-backend uva
--cpu-offload-gb 140
--cpu-offload-params routed_experts.w13_weight routed_experts.w2_weight
--engram-config '{"cpu_offload":true}'
--gpu-memory-utilization 0.97
--max-model-len 1048576
--max-num-batched-tokens 8192
--long-prefill-token-threshold 6144
--compilation-config '{"cudagraph_capture_sizes":[1,2,4,6,8,12,16,18,24,32,40,48,64,96,128]}'
--tensor-parallel-size 1
--attention-config '{"backend":"FLASHMLA_MEGA_ATTN_DSV41"}'
--kv-cache-dtype fp8_ds_mla
--max-num-seqs 24
--disable-flashinfer-autotune
--port 8000
--tool-call-parser deepseek_v41
--enable-auto-tool-choice
--reasoning-parser deepseek_v41
--mm-encoder-tp-mode data
--speculative-config '{"method":"dspark","num_speculative_tokens":2}'
--enable-prefix-caching
```

<a id="minimax-m27"></a>

## MiniMax-M2.7

<a id="profile-vllm-pro6000-bf16-tp4-pp1"></a>

### `vllm-pro6000-bf16-tp4-pp1`

- 基础配置：`engine=vllm`，`name=minimax-m27`，`engine_port=8000`
- 镜像：`registry.pintechs.com/cg-img-base/vllm/vllm-openai:minimax27`
- 硬件：`pro6000`（RTX PRO 6000 Blackwell，PCIe）
- 精度：BF16；TP4 / PP1

```text
--model /models/MiniMax-M2.7
--trust-remote-code
--enable-auto-tool-choice
--tool-call-parser minimax_m2
--tensor-parallel-size 4
--pipeline-parallel-size 1
--reasoning-parser minimax_m2
--gpu-memory-utilization 0.8
--max-model-len 192k
--max-num-batched-tokens 16k
--max-num-seqs 32
--disable-custom-all-reduce
--enable-prompt-tokens-details
--enable-force-include-usage
--enable-prefix-caching
```

<a id="qwen3-8b"></a>

## Qwen3-8B

<a id="profile-vllm-pro6000-bf16-tp1-pp1-qwen3-8b"></a>

### `vllm-pro6000-bf16-tp1-pp1`

- 基础配置：`engine=vllm`，`name=qwen3-0.8b`，`engine_port=8000`
- 镜像：`registry.pintechs.com/cg-img-base/vllm/vllm-openai:v0.25.1`
- 硬件：`pro6000`（RTX PRO 6000 Blackwell，PCIe）
- 精度：BF16；TP1 / PP1

```text
--model /models/Qwen3-8B
--trust-remote-code
--enable-auto-tool-choice
--tool-call-parser qwen3_coder
--reasoning-parser qwen3
--tensor-parallel-size 1
--pipeline-parallel-size 1
--gpu-memory-utilization 0.3
--max-model-len 32k
--max-num-seqs 32
--disable-custom-all-reduce
--enable-prompt-tokens-details
--enable-force-include-usage
--enable-prefix-caching
```

<a id="qwen3-embedding-4b"></a>

## Qwen3-Embedding-4B

<a id="profile-vllm-gb10-bf16-tp1-pp1-qwen3-embedding-4b"></a>

### `vllm-gb10-bf16-tp1-pp1`

- 运行镜像：`vllm/vllm-openai:v0.29.0`。
- 运行配置：容器名 `qwen3-embed-4b`，端口映射 `9000:8000`，共享内存 16 GiB，GPU 设备 `device=2`。
- 权重挂载：`/data → /models`。
- 硬件：`gb10`；精度：BF16；TP1 / PP1。

```text
--model /models/Qwen3-Embedding-4B
--served-model-name qwen3-embed-4b
--max-model-len 32768
--dtype bfloat16
--gpu-memory-utilization 0.3
--tensor-parallel-size 1
--max-num-seqs 128
--max-num-batched-tokens 32768
--host 0.0.0.0
```

<a id="profile-sglang-gb10-bf16-tp1-pp1-qwen3-embedding-4b"></a>

### `sglang-gb10-bf16-tp1-pp1`

- 运行镜像：`lmsysorg/sglang:v0.5.17`。
- 运行配置：容器名 `qwen3-embed-4b`，端口映射 `9000:8000`，共享内存 16 GiB，GPU 设备 `device=0`。
- 启动命令：`python -m sglang.launch_server`。
- 权重挂载：`/data → /models`。
- 硬件：`gb10`；精度：BF16；TP1 / PP1。

```text
--model-path /models/Qwen3-Embedding-4B
--is-embedding
--served-model-name qwen3-embed-4b
--host 0.0.0.0
--port 8000
```

<a id="qwen3-reranker-4b"></a>

## Qwen3-Reranker-4B

<a id="profile-vllm-gb10-bf16-tp1-pp1-qwen3-reranker-4b"></a>

### `vllm-gb10-bf16-tp1-pp1`

- 运行镜像：`vllm/vllm-openai:v0.29.0`。
- 运行配置：容器名 `qwen3-rerank-4b`，端口映射 `9001:8000`，共享内存 16 GiB，GPU 设备 `device=2`。
- 权重挂载：`/data → /models`。
- 硬件：`gb10`；精度：BF16；TP1 / PP1。

```text
--model /models/Qwen3-Reranker-4B-seq-cls
--served-model-name qwen3-rerank-4b
--max-model-len 32768
--dtype bfloat16
--gpu-memory-utilization 0.3
--tensor-parallel-size 1
--max-num-seqs 64
--host 0.0.0.0
```

<a id="profile-sglang-gb10-bf16-tp1-pp1-qwen3-reranker-4b"></a>

### `sglang-gb10-bf16-tp1-pp1`

- 运行镜像：`lmsysorg/sglang:v0.5.17`。
- 运行配置：容器名 `qwen3-rerank-4b`，端口映射 `9001:8000`，共享内存 16 GiB，GPU 设备 `device=1`。
- 启动命令：`python -m sglang.launch_server`。
- 权重挂载：`/data → /models`。
- 硬件：`gb10`；精度：BF16；TP1 / PP1。

```text
--model-path /models/Qwen3-Reranker-4B-seq-cls
--is-embedding
--served-model-name qwen3-rerank-4b
--host 0.0.0.0
--port 8000
```

<a id="qwen35-397b-a17b-nvfp4"></a>

## Qwen3.5-397B-A17B-NVFP4

<a id="profile-sglang-pro6000-nvfp4-tp4-pp1"></a>

### `sglang-pro6000-nvfp4-tp4-pp1`

- 基础配置：`engine=sglang`，`name=Qwen3.5`，`engine_port=8000`
- 镜像：`registry.pintechs.com/cg-img-base/voipmonitor/sglang:cu130`
- 硬件：`pro6000`（RTX PRO 6000 Blackwell，PCIe）
- 精度：`--quantization modelopt_fp4`（NVFP4）；TP4 / PP1
- 备注：KV cache 为 `--kv-cache-dtype fp8_e4m3`；`--stream-response-default-include-usage` 已注释（当前 sglang 版本不支持）

- 前缀缓存：使用 SGLang 默认开启的 RadixCache。

```text
--model /models/Qwen3.5-397B-A17B-NVFP4
--tool-call-parser qwen3_coder
--reasoning-parser qwen3
--tensor-parallel-size 4
--pipeline-parallel-size 1
--quantization modelopt_fp4
--kv-cache-dtype fp8_e4m3
--trust-remote-code
--cuda-graph-max-bs 16
--max-running-requests 16
--mem-fraction-static 0.8
--chunked-prefill-size 4096
--attention-backend flashinfer
--fp4-gemm-backend b12x
--moe-runner-backend b12x
--enable-pcie-oneshot-allreduce
--enable-metrics
--sleep-on-idle
--speculative-algo NEXTN
--speculative-num-steps 4
--speculative-eagle-topk 1
--speculative-num-draft-tokens 6
--mamba-scheduler-strategy extra_buffer
--limit-mm-data-per-request {"image":1}
--enable-cache-report
```

<a id="qwen36-35b-a3b"></a>

## Qwen3.6-35B-A3B

<a id="profile-vllm-pro6000-bf16-tp1-pp1-qwen36-35b-a3b"></a>

### `vllm-pro6000-bf16-tp1-pp1`

- 基础配置：`engine=vllm`，`name=qwen36`，`engine_port=8000`
- 镜像：`registry.pintechs.com/cg-img-base/vllm/vllm-openai:v0.25.1`
- 硬件：`pro6000`（RTX PRO 6000 Blackwell，PCIe）
- 精度：BF16；TP1 / PP1
- 备注：未启用 MTP 推测解码

```text
--model /models/Qwen3.6-35B-A3B
--trust-remote-code
--enable-auto-tool-choice
--tool-call-parser qwen3_coder
--reasoning-parser qwen3
--tensor-parallel-size 1
--pipeline-parallel-size 1
--gpu-memory-utilization 0.8
--max-model-len 256k
--max-num-seqs 32
--disable-custom-all-reduce
--enable-prompt-tokens-details
--enable-force-include-usage
--enable-prefix-caching
```

<a id="qwen36-35b-a3b-nvfp4"></a>

## Qwen3.6-35B-A3B-NVFP4

[DGX Spark 实测配置 JSON](profiles.json) 按顺序收录 [单机 full](../logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/deployment.md)、[双机 baseline](../logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/smoke-baseline-20261215/deployment.md) 和 [双机 quick](../logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp2/smoke-quick-20261215c/deployment.md)。同名 PP2 配置按上下文和并发区分。并发取服务槽位上限，KV 取引擎报告的整组 token 数。full 和 baseline 客户端退出码为 1，仅引用部署容量。

- JSON 保留实测启动参数。三组实测均关闭前缀缓存，单机 CUDA Graph 捕获上限为 256。下方推荐配置开启前缀缓存，单机捕获上限为 64。
- 模型大小按单机 server.log 的 checkpoint 21.82 GiB 换算为十进制 GB。实际权重来源为 ModelScope nv-community，HF 链接指向 NVIDIA 对应版本。
- memory_gb 暂填 16。GB10 使用统一内存，nvidia-smi 无独立显存读数。vram_gb 沿用部署日志的 GiB 口径，按单卡（PP2 取 leader）启动时可用量减去预热后可用量，再加上 KV 扩容增量，四舍五入。该估值不宜与 memory_gb 直接相加。

<a id="profile-vllm-gb10-nvfp4-tp1-pp1"></a>

### `vllm-gb10-nvfp4-tp1-pp1`

- 运行镜像：vllm/vllm-openai:latest（v0.34.0）。
- TP1 / PP1，上下文 262144，每批最多 8192 tokens，最多 64 个并发序列，显存利用率 0.6，KV 使用默认值，开启前缀缓存，MTP 3。
- 权重只读挂载：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4 → /model`。

```text
--model /model
--served-model-name Qwen3.6-35B-A3B
--tensor-parallel-size 1
--pipeline-parallel-size 1
--max-model-len 262144
--max-num-seqs 64
--max-num-batched-tokens 8192
--gpu-memory-utilization 0.6
--enable-prefix-caching
--max-cudagraph-capture-size 64
--speculative-config '{"method":"mtp","num_speculative_tokens":3}'
--trust-remote-code
```

<a id="profile-vllm-gb300-nvfp4-tp1-pp1-qwen36"></a>

### `vllm-gb300-nvfp4-tp1-pp1`

- 运行镜像：docker.1ms.run/vllm/vllm-openai:latest（脚本默认值，本轮未记录镜像 ID）。
- TP1 / PP1，上下文 262144，每批最多 8192 tokens，最多 128 个并发序列，显存利用率 0.9，FP8 KV，开启前缀缓存，MTP 3。
- 权重只读挂载：`/data/Qwen3.6-35B-A3B-NVFP4 → /model`。

```text
--model /model
--served-model-name Qwen3.6-35B-A3B
--tensor-parallel-size 1
--pipeline-parallel-size 1
--max-model-len 262144
--max-num-seqs 128
--max-num-batched-tokens 8192
--gpu-memory-utilization 0.9
--kv-cache-dtype fp8
--enable-prefix-caching
--max-cudagraph-capture-size 512
--speculative-config '{"method":"mtp","num_speculative_tokens":3}'
--trust-remote-code
```

<a id="qwen4-35b-a3b-fp8"></a>

## Qwen4-35B-A3B-FP8

<a id="profile-vllm-gb10-fp8-tp1-pp1"></a>

### `vllm-gb10-fp8-tp1-pp1`

- 运行镜像：vllm/vllm-openai:qwen4。
- TP1 / PP1，上下文 262144，每批最多 8192 tokens，最多 64 个并发序列，显存利用率 0.8，KV 和 indexer KV 均为 FP8，block size 3360，开启前缀缓存，MTP 7 并启用 index share，Engram CPU offload。BF16 checkpoint 在同机加载时耗尽统一内存。
- 权重只读挂载：`/home/devv/models/Qwen4-35B-A3B-FP8 → /model`。

```text
--model /model
--served-model-name Qwen4-35B-A3B
--tensor-parallel-size 1
--pipeline-parallel-size 1
--max-model-len 262144
--max-num-seqs 64
--max-num-batched-tokens 8192
--block-size 3360
--gpu-memory-utilization 0.8
--kv-cache-dtype fp8
--attention-config.indexer_kv_dtype fp8
--enable-prefix-caching
--disable-flashinfer-autotune
--enable-auto-tool-choice
--tool-call-parser qwen4
--reasoning-parser qwen4
--speculative-config '{"method":"mtp","num_speculative_tokens":7,"index_share_for_mtp_iteration":true}'
--trust-remote-code
```
