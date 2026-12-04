# DS4.1 Flash / TP8 PRO 5000：B12X PCIe oneshot 阈值 A/B

测试日期：2026-10-13（UTC）。服务 `100.91.163.25:8000`，8 × RTX PRO 5000 72GB，
容器 `ds41-flash-tp8`，镜像 `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`。

结论：**关闭 B12X PCIe oneshot（普通与 fused 阈值同时置 0）后，C1 提升 3.9 倍、
C2 提升 4.6 倍、C8 提升 1.5 倍。** 这是本地小并发 decode 的首要瓶颈，方向与
"无 PCIe switch、双路 Xeon 6515P、TP8 跨 UPI" 的拓扑相符：oneshot 路径在这台机器上
既拖慢每步执行，又让自适应验证把草稿裁到 K1，两个效应叠加。

## 假设与依据

启动日志记录 `Using B12X PCIe all-reduce (algorithm=oneshot, one-shot max=98304,
fused max=98304, two-shot bf16 max=off, DMA min=6291456)`。模型 `hidden_size=5120`，
固定 K7 验证时 BF16 激活约 80 KiB（K1）到 160 KiB（K2），正好跨越 96 KiB 阈值；
而此前实测固定 K7 的 C1 仅约 9.7 tok/s、C2 却约 259 tok/s，提示通信路径随消息大小切换。
镜像源码 `b12x_pcie_all_reduce.py` 确认路径选择使用 `inp.nbytes` 与阈值比较。

## 配置

只改两个环境变量，其余保持原部署：TP8/DCP1、`adaptive-verification=true`
`--adaptive-verification-cost-scale 0.5`、probabilistic 草稿采样、RAM Engram、
131072 context、32 slots、4096 prefill budget、`B12X_AUTOTUNE=1`、GPU-only prefix cache。

| 组 | `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` | `VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE` |
|---|---:|---:|
| on（原配置） | 98304（96 KiB） | 98304（96 KiB） |
| off | 0 | 0 |

`VLLM_PCIE_TWOSHOT_ALLREDUCE_MAX_SIZE` 保持 `off`，`VLLM_PCIE_DMA_MIN_BYTES` 保持 6 MB。
两组启动日志分别确认 `one-shot max=98304, fused max=98304` 与
`one-shot max=0, fused max=0`。

## 测试口径

镜像内 `llm_decode_bench.py` v0.7.9，远端 loopback 客户端，15 秒预热、30 秒稳态窗口，
context=0（实际约 91-token 提示词），respect EOS，max_tokens=8192，temperature 1，
top_p 0.95，OpenAI continuous usage 计数。每并发五轮取中位数。两组各 15 个窗口
全部有效：无请求错误、容量限制、循环输出、预热超时、underfilled，平均等待队列为 0。
每卡功率上限 300 W，测试期间未改时钟。

## 结果

单位 tok/s，括号为五轮实测范围。

| 并发 | oneshot on | oneshot off | 提升 |
|---:|---:|---:|---:|
| 1 | 47.70（47.11–49.42） | 186.08（180.96–191.14） | ×3.90 |
| 2 | 72.36（69.13–78.59） | 331.75（330.28–348.97） | ×4.58 |
| 8 | 422.78（414.78–431.18） | 634.63（625.75–640.06） | ×1.50 |

逐轮原始值：

| 并发 | on | off |
|---:|---|---|
| 1 | 47.4 / 49.4 / 47.1 / 47.7 / 48.2 | 191.1 / 186.1 / 182.4 / 187.4 / 181.0 |
| 2 | 69.1 / 78.6 / 70.8 / 72.4 / 72.4 | 349.0 / 334.5 / 331.7 / 330.3 / 330.6 |
| 8 | 421.5 / 414.8 / 422.8 / 423.7 / 431.2 | 639.7 / 625.8 / 634.6 / 640.1 / 627.5 |

`on` 组的 C1 与此前 `cost-scale 0.5` 记录（47.5 / 48.3）一致，说明本轮 A 组复现了原基线。

## 分解：执行步速与每步产出

| 并发 | 指标 | oneshot on | oneshot off | 倍数 |
|---:|---|---:|---:|---:|
| 1 | 估算步速 steps/s | 28.99 | 72.45 | ×2.50 |
| 1 | 有效接受长度 | 1.64 | 2.57 | ×1.57 |
| 1 | 实际草稿深度 | 1.00 | 6.46 | ×6.46 |
| 2 | 估算步速 steps/s | 64.35 | 133.20 | ×2.07 |
| 2 | 有效接受长度 | 1.10 | 2.52 | ×2.28 |
| 2 | 实际草稿深度 | 2.25 | 3.42 | ×1.52 |
| 8 | 估算步速 steps/s | 177.14 | 290.38 | ×1.64 |
| 8 | 有效接受长度 | 2.39 | 2.19 | ×0.91 |
| 8 | 实际草稿深度 | 7.00 | 2.17 | ×0.31 |

TTFT p50（秒）几乎不受影响：C1 0.31 → 0.29，C2 0.46 → 0.43，C8 0.63 → 0.58。

两点值得注意：

1. **C1/C2 的落差同时来自执行步速和每步产出。** 关闭 oneshot 后 C1 草稿深度从 K1
   升到 6.46，有效接受长度从 1.64 升到 2.57。自适应验证按执行代价决定裁多少草稿，
   而 oneshot 路径让验证步被估得极贵，于是控制器把草稿裁到 K1。这是"越慢越不敢草拟"
   的负反馈，与此前固定 K7 反而更慢的现象一致。
2. **C8 主要是纯执行提升。** 关闭 oneshot 后接受长度反而略降（2.39 → 2.19），
   步速仍提升 1.64 倍，吞吐提升 1.5 倍。C8 的草稿深度从 7.00 降到 2.17，
   说明控制器的判决随执行代价整体改变，本轮未做控制器内部定位。

## 与文档 TP4 / PRO 6000 的剩余差距

修掉 oneshot 后，与 [Karmic Kraken 记录](../../benchmarks/karmic-kraken-serving.md)
（4 × PRO 6000 Max-Q、VRAM +6000、TP4、greedy 草稿采样，C1 249.1、C8 805.5）相比：

| 指标 | 文档 C1 | 本轮 C1（off） | 比值 |
|---|---:|---:|---:|
| 输出 tok/s | 249.05 | 186.08 | 1.34 |
| 估算步速 steps/s | 98.68 | 72.45 | 1.36 |
| 有效接受长度 | 2.57 | 2.57 | 1.00 |

加上文档 C8 verifier 361.87 对本地 290.38（比值 1.25），剩余差距已从约 5 倍收敛到
约 1.25–1.36 倍，且集中执行速度而非投机效率。该比值与两张卡的显存带宽比
（PRO 5000 1344 GB/s 对 PRO 6000 Max-Q 1792 GB/s，1.33 倍）接近，但本轮没有做
TP4/TP8、显卡型号、显存超频的消融实验，不能据此断定是单一原因。

## 边界与后续

- 本轮只测 context=0 与 C1/C2/C8，未覆盖长上下文、C16/C32、冷 prefill 与视觉路径。
- 每组每并发五轮、每组一次启动，未做多启动重复；单次启动的执行路径差异不能排除。
- `server_steps_per_s` 与接受长度由 token 计数推导，不是 GPU profiler 直接测量。
- 阈值置 0 让 B12X oneshot 完全退出，小消息改走 PYNCCL；这是否在所有负载下都最优，
  需要补测长上下文与高并发。

建议下一步：在保持本轮 off 配置的前提下补测 C16/C32、32K/121856 上下文与冷 prefill，
确认长上下文与高并发没有反向退化，再把该设置写入 `compose.yaml`。

## 恢复过程记录

对照结束后脚本按计划用原 `compose.yaml` 重建容器，但 Docker 未能在超时内停止旧容器，
`docker compose up` 报 `cannot stop container ... did not receive an exit event`。
实际结果是原配置容器已创建成功、旧 `off` 容器已删除，只有改名步骤未完成，容器以
`2fbab6fde07e_ds41-flash-tp8` 命名。已用 `docker rename` 修正为 `ds41-flash-tp8`，
Compose 标签与 config-hash 完整，日志确认恢复为 `one-shot max=98304, fused max=98304`，
`/health` 200、两种思考模式 smoke 通过、restart count 0。恢复耗时约 390 秒。

## 原始数据

`bench-oneshot-ab-20261013/`：`on/` 与 `off/` 各含五份 `decode-N.json`、对应日志、
启动日志、容器与 GPU 快照、smoke 输出、阈值 override 与解析后的 Compose；
顶层含 `status.json`、CPU 与 `nvidia-smi topo -m` 记录、停 NVFP4 前的日志、
`compose-original.yaml` 与 `compose-nvfp4.yaml`。服务器副本位于
`/home/devv/ds41-flash-tp8/bench-oneshot-ab-20261013T0925Z/`。

复现脚本：[oneshot_ab.py](oneshot_ab.py)。测试前后 NVFP4 部署保持停止状态。
