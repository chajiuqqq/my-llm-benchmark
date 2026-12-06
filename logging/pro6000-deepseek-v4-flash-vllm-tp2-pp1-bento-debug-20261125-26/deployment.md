# 部署记录：DeepSeek-V4-Flash-0731 Bento 迁移排障（2026-11-25 至 11-26）

本文件按 `AGENTS.md`「每次测试必须落盘的部署记录」回填，**2026-12-04 事后补写**。
所有取值均来自本目录已有证据；证据里没有的字段在「缺失项」中明确标注，不做推测。

**本记录性质特殊**：这是**排障纪要**，不是单次基准测试。它包含两类部署：
本机 Docker 验证（成功）与集群 `cg-prod/BentoDeployment/d-5`（多次重启、最终未就绪）。
两者**必须分开看**，不可混为一次测试。

## 时间（Asia/Taipei，UTC+8；证据带 `+08:00`）

| 项 | 值 | 证据 |
|---|---|---|
| 排障周期 | 2026-11-25 至 2026-11-26 | `README.md` |
| 集群失败日志起 | 2026-11-26T18:14:10.172345866+08:00 | `evidence/cluster-main-failure.txt:1` |
| `non-default args` 打印 | 2026-11-26T18:14:28.935957927+08:00 | 同上 |
| 引擎初始化失败 | 2026-11-26T18:15:44.648343297+08:00 | 同上 |
| Bento 退出 | 2026-11-26T18:16:02.476406340+08:00 | 同上 |
| 归档时集群状态检查 | 18:57:14（本地） | `README.md` |
| B12X 调优截图 | 18:55:57（本地） | `README.md`；`evidence/b12x-autotuning.png` |
| 本机 Docker 部署/压测时刻 | **缺失**（`docker-launch.json` 无时间戳；`docker-decode-benchmark.json` 无时间戳） | — |

集群日志同时带 `+08:00` 前缀与容器内 UTC 时间（如 `2026-11-26T10:14:10+0000`），
两者一致（18:14:10+08:00 = 10:14:10Z）。

## 部署 A：本机 Docker 验证（成功）

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | `docker run` | `evidence/docker-launch.json` |
| 容器名 | `ds4-flash-0731-frozen-20261125` | 同上 |
| 容器 ID | `186d529aa96b699462de3fc8f988d61d1847551266d6071c0ed1534fbe9d0929` | 同上 |
| 镜像 | `ds4-flash-0731:bento-frozen-20261125`（**Bento 冻结镜像，非原始 vLLM 镜像**） | 同上 |
| GPU | `--gpus "device=0,1"` | 同上 |
| 端口 | `3300`（`--port 3300`） | 同上 |
| 重启策略 | `no` | 同上 |
| 权重挂载 | `/data/DeepSeek-V4-Flash-0731` → `/models/DeepSeek-V4-Flash-0731`，只读 | 同上 |
| runtime 卷 | `ds4-bento-tp2-01-runtime` → `/cache`（**热卷**） | 同上 |
| HF 卷 | `ds4-bento-hf` → `/root/.cache/huggingface` | 同上 |
| ulimit | `memlock=-1`、`stack=67108864` | 同上 |
| env 覆盖 | **无**（`NCCL_P2P_DISABLE` 与 `ALLREDUCE_MODE` 来自 `bento_args.yaml`） | 同上 `note` |
| TP / DCP | 2 / 1 | `README.md` |
| 上下文 / 槽位 / batch | 1,048,576 / 8 / 4096 | `README.md` |
| 显存利用率 | 0.975 | `README.md` |
| 推测解码 | DSpark K5 | `README.md` |
| 容器启动时刻 | **缺失**（`docker-launch.json` 无时间戳） | — |

### 本机 Docker 就绪情况

| 项 | 值 | 证据 |
|---|---|---|
| InstantTensor 加载 | 约 36 秒、80.64 GiB/卡 | `README.md` |
| 首次成功启动 | 约 28 分钟（复用部分缓存） | `README.md` |
| 固化配置后重建启动 | 约 13 分钟（零 `-e` 覆盖） | `README.md` |
| `/health` | 200 | `README.md` |
| 推理 | `1+1` 返回 `2`，耗时 2.091 s | `evidence/docker-inference.json` |
| DSpark 接受计数 | 增加（`vllm:spec_decode_num_accepted_tokens_total` = 1.0） | 同上 |
| KV cache tokens | **缺失**（本记录无 vLLM 启动日志） | — |
| 测试后是否停止 | 已停止 | `README.md` |

### 本机 Docker 压测

短上下文三轮，输出吞吐中位数（`evidence/docker-decode-benchmark.json`）：

| 并发 | 样本 | 中位数 |
|---|---|---|
| C1 | 154.7 / 154.5 / 149.8 | **154.5 tok/s** |
| C8 | 598.1 / 580.9 / 594.9 | **594.9 tok/s** |

相对 v10 历史报告约低 15.2% / 0.6%，按草稿接受长度归一化后约低 11.2% / 0.3%。
`README.md` 明确这是**跨日期、驱动和显存预算的对照**，无法单独归因给任一通信开关。

**缺失**：`docker-decode-benchmark.json` 只有汇总，无 `metadata.timestamp`、无 `server`、
无 `kv_budget`、无并发/contexts 参数、无 per-cell 原始数据。

## 部署 B：集群 `cg-prod/BentoDeployment/d-5`（未就绪）

| 项 | 值 | 证据 |
|---|---|---|
| 方式 | BentoDeployment（k8s），`Model.__command__()` 拉起 `lil-entrypoint serve` | `README.md`；`evidence/cluster-main-failure.txt` |
| BentoML | 1.4.33 | `README.md` |
| 基础镜像 | `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` | `README.md` |
| 节点 | `cg-deploy01` | `README.md` |
| Pod（故障） | `d-5-5b958f6c9d-kj44s`，`main` 未就绪，已重启 6 次，上次退出码 1 | `README.md` |
| Pod（运行中） | `d-5-78466d4575-8248c`，`3/4 Ready`，`main` 重启 0 次 | `README.md` |
| Pod（Pending） | `d-5-9bf78d788-kd76q` | `README.md` |
| Deployment | `d-5` Ready `0/1`，可用副本 0 | `README.md` |
| 端口 | `8000`（`--port 8000`） | `evidence/cluster-main-failure.txt` |

### 集群实际启动参数（取自 `evidence/cluster-main-failure.txt` 的 `non-default args`）

| 参数 | 值 |
|---|---|
| `model` | `/models/DeepSeek-V4-Flash-0731` |
| `served_model_name` | `deepseek-v4-flash-0731`（**小写**，与本机 Docker 的 `ds4-flash-0731` 不同） |
| `tensor_parallel_size` | **2** |
| `pipeline_parallel_size` | **1**（命令行显式 `--pipeline-parallel-size 1`） |
| `decode_context_parallel_size` | 1 |
| `dtype` / `kv_cache_dtype` | `bfloat16` / `fp8` |
| `max_model_len` | 1048576 |
| `max_num_seqs` | **256**（本机验证用的是 8） |
| `max_num_batched_tokens` | 4096 |
| `gpu_memory_utilization` | 0.975 |
| `block_size` | 256 |
| `max_cudagraph_capture_size` | **1536**（本机为 48） |
| `attention_backend` / `moe_backend` | B12X / b12x |
| `load_format` | **`instanttensor`**（本次失败的加载器） |
| `disable_custom_all_reduce` | `True` |
| `enable_prefix_caching` / `enable_chunked_prefill` / `async_scheduling` | 均为开 |
| `prefix_cache_retention_interval` | 4096 |
| `enable_flashinfer_autotune` | `True` |
| `scheduler_reserve_full_isl` | `False` |
| `tokenizer_mode` / `reasoning_parser` / `tool_call_parser` | `deepseek_v4`（三者相同） |
| `override_generation_config` | `{'temperature': 1.0, 'top_p': 1.0}` |
| 推测解码 | `dspark`，`num_speculative_tokens=5`，`draft_sample_method=probabilistic`，`rejection_sample_method=standard` |
| Engram | **缺失**（该行 `non-default args` 无 `engram_config`） |
| 量化 | `quantization_config.scale_fmt=ue8m0`，启用 UE8M0 for DeepGEMM | 
| 链路追踪 | `otlp_traces_endpoint=http://jaeger.jaeger.svc.cluster.local:4317` |
| 环境变量告警 | `Unknown vLLM environment variable detected: VLLM_CACHE_DIR` |

命令行（`evidence/cluster-main-failure.txt`）：
`lil-entrypoint serve --profile ds4-flash --hardware rtx-pro-6000-pcie
--env HF_HOME=/root/.cache/huggingface --env NCCL_P2P_DISABLE=1
--served-model-name deepseek-v4-flash-0731 --host 0.0.0.0 --port 8000
--decode-context-parallel-size 1 --max-num-batched-tokens 4096 --mode dspark
--draft-tokens 5 --override-generation-config {"temperature":1.0,"top_p":1.0}
--disable-custom-all-reduce --model /models/DeepSeek-V4-Flash-0731
--max-model-len 1048576 --max-num-seqs 256 --tensor-parallel-size 2
--pipeline-parallel-size 1 --gpu-memory-utilization 0.97500
--enable-auto-tool-choice --tool-call-parser deepseek_v4 --otlp-traces-endpoint …`

### 集群失败原因与绕过

| 项 | 值 | 证据 |
|---|---|---|
| 失败点 | 两个 TP worker 在 `Loading model from scratch` 后报 `io_uring_register_buffers failed: Cannot allocate memory` | `README.md` |
| 实际进程限制 | PID 1 与 vLLM 的 `RLIMIT_MEMLOCK` 软硬上限均为 **8,388,608 bytes（8 MiB）** | `README.md` |
| cgroup 内存 | 上限 128 GiB，采样时 `max` / `oom` / `oom_kill` 均为 0 | `README.md` |
| `/dev/shm` | 64 GiB，基本空闲 | `README.md` |
| 绕过方式 | `BentoDeployment/d-5` 的 `spec.envs` 增加 `LOAD_FORMAT=safetensors`，复用现有镜像 | `README.md` |
| 绕过结果 | `d-5-78466d4575-8248c` 确认 `load_format=safetensors`，两个 TP worker 加载完成（约 72.5 秒，80.64 GiB/卡） | `README.md` |
| 未做的对照 | **未做**提高 memlock 后的 InstantTensor 对照 | `README.md` |
| 提交 | 模板提交 `a0ebcea` 推到 `origin/feat_koi`；远端构建修复 `aa85d51` | `README.md` |
| 注意 | 集群变量变更直接来自 BentoDeployment，**没有**因 Git 提交而重新构建镜像 | `README.md` |

### 归档时集群状态（18:57:14）

| 对象 | 状态 |
|---|---|
| `d-5-78466d4575-8248c` | `3/4 Ready`，`main` 重启 0 次。B12X `norm.mhc` 正在 `TUNE`，已测 156,085 / 1,133,899 个候选，日志显示约 14% |
| `d-5-9bf78d788-kd76q` | `Pending`。两代 Pod 固定同一对 GPU UUID，调度器报两张指定卡 `CardInsufficientMemory`、另外四张 `CardUuidMismatch` |
| `Deployment/d-5` | Ready `0/1`，可用副本 0。**权重加载已通过，集群服务就绪与真实推理仍待确认** |

**集群从未达到「服务就绪 + 完成基准测试」状态**，因此本记录**没有**集群侧的
KV cache、吞吐或延迟数据。

## 显存占用

**四个时点的 `nvidia-smi` 采样全部缺失。** 本记录无 `gpu.csv`、无 `hardware.txt`、
无任何整卡快照。

| 时点 | 状态 |
|---|---|
| 测试前（腾退后 / 服务启动前） | **缺失** |
| 服务就绪后 | **缺失** |
| 测试进行中 | **缺失** |
| 测试结束且容器清理后 | **缺失** |

仅有以下**文字记载**（无采样文件）：

- 本机 Docker：InstantTensor 加载约 36 秒、**80.64 GiB/卡**（`README.md`）。
- 集群 `safetensors` 加载：约 72.5 秒、**80.64 GiB/卡**（`README.md`）。
- 调度器报两张指定卡 `CardInsufficientMemory`（`README.md`），**无数值**。

这些是加载阶段的权重占用或调度器定性结论，**不是**整卡 `nvidia-smi` 采样。

## 腾退与恢复

| 项 | 值 | 证据 |
|---|---|---|
| 本机 Docker | 测试部署随后**停止** | `README.md` |
| 集群 Pod 清理 | **缺失**（无执行记录；归档时 `d-5-78466d4575-8248c` 仍在运行） | — |
| 集群 Deployment 恢复 | **未恢复**：`d-5` Ready `0/1`，可用副本 0 | `README.md` |
| 后续复核命令 | `kubectl -n cg-prod get pods -l yatai.ai/bento-deployment=d-5`、`kubectl -n cg-prod logs <pod> -c main` | `README.md` |
| 复核前置条件 | 先确认引擎 `Application startup complete`、Pod `4/4 Ready` 和一条真实聊天请求 | `README.md` |

## 缺失项汇总

1. 本机 Docker 部署与压测的**全部时间戳**（`docker-launch.json`、`docker-decode-benchmark.json` 均无）。
2. 本机 Docker 的 vLLM 启动日志：`non-default args`、`init engine` 耗时、KV cache tokens、
   每卡可用 KV、权重/激活/CUDA graph 占用、Engram、PCIe all-reduce 生效值。
3. 本机压测的 `server`、`kv_budget`、并发/contexts 参数与 per-cell 原始数据。
4. 四个时点的 `nvidia-smi` 显存采样（本记录无任何整卡快照）。
5. 卡型全称、驱动版本、每卡总显存、功耗上限。
6. 集群侧的 KV cache、吞吐、延迟数据（集群从未就绪）。
7. 集群 Pod 清理与 Deployment 恢复的执行记录。
8. 集群 `non-default args` 中的 `engram_config`（该行未出现）。
9. 提高 memlock 后的 InstantTensor 对照实验（`README.md` 明确未做）。
