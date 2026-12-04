# DeepSeek-V4-Flash-0731 Bento 部署排障纪要

2026-11-25 至 2026-11-26，时间均为 Asia/Taipei。涉及测试主机 `10.10.80.30` 和同一节点上的 `cg-prod/BentoDeployment/d-5`。

本机 Docker 已完成 TP2 聊天、流式响应和 DSpark 验证。集群最初在 InstantTensor 加载权重时崩溃，切换 `LOAD_FORMAT=safetensors` 后两个 TP worker 都加载完成。归档时运行中的 Pod 仍在 B12X 调优，最新滚动副本因绑定同一对 GPU 无法调度。

## 11 月 25 日 · Bento 迁移与 Docker 验证

- 沿用现有 Bento HTTP 代理、SSE、链路追踪与响应头。Bento 通过 `Model.__command__()` 拉起 `/usr/local/bin/lil-entrypoint serve --profile ds4-flash --hardware rtx-pro-6000-pcie`，再经 LIL launcher 和 `lil-runtime-bootstrap` 进入 `python -m vllm.entrypoints.cli.main serve`。该链路解析镜像 profile 并在引擎启动前预加载 NCCL 2.31.2。迁移使用固定 vLLM 基础镜像 `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522` 和 BentoML 1.4.33。 [入口与镜像调查](../ds4-flash-10.10.80.30-48000/bentoml-migration/README.md)
- 默认 TP4 和 TP2 在加载权重前出现 NCCL P2P/CUMEM 路径停滞。GPU2、3 上的原镜像直启也复现了这一阶段的停滞，说明绕过 Bento 仍可复现。对照使用了不同 GPU 组合，宿主驱动也有版本差异，无法据此锁定具体驱动原因。 [路径对照](../bento-service/vllm/DeepSeek-V4-Flash-0731/validation/path-comparison/README.md)
- `NCCL_P2P_DISABLE=1` 让 TP2 通过 NCCL 初始化，随后 B12X `comm.pcie` DMA 预热仍停滞。`band0` 也未绕过这一步。再加 `--disable-custom-all-reduce` 后，TP 后端选中 `PYNCCL`，B12X attention 和 MoE 仍启用，预热与推理通过。TP4 测试在转做 TP2 后停止，未验证就绪。 [TP2 记录](../bento-service/vllm/DeepSeek-V4-Flash-0731/validation/gpu-01-tp2-pynccl-20261125/README.md)
- 本机通过配置为 GPU0、1，TP2、DCP1、上下文 1,048,576、`max-num-seqs=8`、batch tokens 4096、显存利用率 0.975、DSpark K5。权重从 `/data/DeepSeek-V4-Flash-0731` 只读挂载，Docker 使用 `--ulimit memlock=-1` 和持久 `/cache`。InstantTensor 加载约 36 秒、80.64 GiB/卡。首次成功启动约 28 分钟，复用了部分此前生成的缓存。固化配置后重建，零 `-e` 覆盖重启约 13 分钟，`/health` 返回 200，`1+1` 返回 `2`，DSpark 接受计数增加。测试部署随后停止。 [Docker 启动参数](evidence/docker-launch.json) · [重启推理结果](evidence/docker-inference.json)
- 短上下文三轮压测的输出吞吐中位数为 C1 154.5 tok/s、C8 594.9 tok/s。相对 v10 历史报告约低 15.2% 和 0.6%，按草稿接受长度归一化后约低 11.2% 和 0.3%。这是跨日期、驱动和显存预算的对照，无法单独归因给任一通信开关。 [压测原始汇总](evidence/docker-decode-benchmark.json) · [v10 报告](../ds4-flash-10.10.80.30-48000/v10/reports/performance-20261011-tp2-u965.md)

## 11 月 26 日 · 集群重复重启与加载器切换

| 现场检查 | 结果 |
|---|---|
| `d-5-5b958f6c9d-kj44s` | 节点 `cg-deploy01`，`main` 一直未就绪，现场检查时已重启 6 次，上次退出码 1 |
| 启动日志 | TP2 已选中 `PYNCCL`，随后两个 worker 在 `Loading model from scratch` 后报 `io_uring_register_buffers failed: Cannot allocate memory` |
| 实际进程限制 | PID 1 和 vLLM 的 `RLIMIT_MEMLOCK` 软硬上限均为 8,388,608 bytes（8 MiB） |
| 普通内存与共享内存 | cgroup 内存上限 128 GiB，采样时 `max`、`oom`、`oom_kill` 均为 0。`/dev/shm` 64 GiB、基本空闲 |
| 权重加载差异 | 本机 Docker 使用 unlimited memlock。集群的 InstantTensor 路径尝试注册固定缓冲区，8 MiB 额度最符合 `ENOMEM` 的证据。现场通过切换加载器验证绕过，未做提高 memlock 后的 InstantTensor 对照 |

Triton `matmul_ogs`、DeepSelect 扩展缺失和 Jaeger `UNAVAILABLE` 在日志中也出现过。worker 在这些提示之后仍继续初始化到权重加载，Bento 的 `Service process exited before becoming healthy` 则出现在 worker 退出之后。 [集群原始故障日志](evidence/cluster-main-failure.txt#L85-L98)

在上游 `BentoDeployment/d-5` 的 `spec.envs` 增加 `LOAD_FORMAT=safetensors`，复用现有镜像。LIL 将变量解析成 `--load-format safetensors`，vLLM 使用 Safetensors 加载器读同一批权重，绕过 InstantTensor 的 `io_uring` 固定缓冲区注册，本次未调整运行时的 memlock。运行中的 `d-5-78466d4575-8248c` 确认 `load_format=safetensors`，两个 TP worker 都加载完成（约 72.5 秒，80.64 GiB/卡）。Docker 和集群的加载时间来自不同环境和缓存状态。

同一默认值也固化到 Bento 模板的 `envs`。远端构建修复 `aa85d51` 由 Backend 继续提供模型路径、TP/PP、上下文、序列数与显存利用率。本次仅新增加载器环境变量和对应注释，提交 `a0ebcea` 已推到 `origin/feat_koi`。集群上的变量变更直接来自 BentoDeployment，没有因这次 Git 提交而重新构建镜像。 [模板提交](https://gitlab.pintechs.com/cgllm/bento-service/-/commit/a0ebcea) · [Bento 参数](../bento-service/vllm/DeepSeek-V4-Flash-0731/bento_args.yaml)

## 归档时的集群状态（18:57:14）

| 对象 | 状态 |
|---|---|
| `d-5-78466d4575-8248c` | `3/4 Ready`，`main` 重启 0 次。B12X `norm.mhc` 正在 `TUNE`，已测 156,085 / 1,133,899 个候选，日志显示约 14% |
| `d-5-9bf78d788-kd76q` | `Pending`。两代 Pod 固定同一对 GPU UUID，调度器报告两张指定卡 `CardInsufficientMemory`，另外四张 `CardUuidMismatch` |
| `Deployment/d-5` | Ready `0/1`，可用副本 0。权重加载已通过，集群服务就绪与真实推理仍待确认 |

集群 `--max-num-seqs=256`，本机验证用的是 8。DSpark K5 下，LIL 自动计算的 CUDA Graph 捕获上限分别是 1536 和 48。截图的百分比只描述当前候选测量进度，无法外推总启动时间。 [B12X 调优截图（18:55:57）](evidence/b12x-autotuning.png)

后续复核可用 `kubectl -n cg-prod get pods -l yatai.ai/bento-deployment=d-5` 和 `kubectl -n cg-prod logs <pod> -c main`。先确认引擎 `Application startup complete`、Pod `4/4 Ready` 和一条真实聊天请求，再独立确认最新副本调度与滚动发布状态。
