# DeepSeek-V4-Flash-0731 TP2 / TP3 / TP4 对比（含 FP8 KV 容量）

日期：2026-10-11。目标机 `pindev@10.10.80.30`（aiserver03），API 端口 48000。

归档说明：本文是跨版本的历史实验报告，配置版本与新目录映射见 [总览](../README.md)。
通用脚本统一放在 `../scripts/`。记录中的“现状”仅指 2026-10-11；
原始数据中的历史输出路径未改写。
镜像固定为 `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5d…c397c77522`
（`karmic-kraken-beta-20260922-3221ccacf71002ea`），模型 `/data2/DeepSeek-V4-Flash-0731`。
除 TP 尺寸与显卡集合外，各档都沿用文档 profile：DSpark K5、B12X attention/MoE、FP8 KV、
`max_num_seqs=8`、`max_num_batched_tokens=4096`、`max_model_len=1048576`、
`gpu_memory_utilization=0.975`、block-size 256、graph cap 48。

## 结论

1. **TP3 在文档镜像上不可用**。`ModelConfig.verify_with_parallel_config` 要求注意力头数能被
   TP 整除，而该模型 `num_attention_heads=64`，不能被 3 整除，服务在启动校验阶段直接失败
   （`Total number of attention heads (64) must be divisible by tensor parallel size (3)`），
   容器处于重启循环。旧镜像 `gilded-gnosis r27` 能跑 TP3，但那是更早的软件栈，且 TP 组
   allreduce 因 `unsupported world size 3` 回退到 PyNCCL。
2. **FP8 KV 容量随 TP 近似线性放大**：TP2 1,288,411 tokens、TP4 7,381,975 tokens。
   TP4 与文档参考值 7,395,064 相差 −0.18%，TP2 与文档 1,301,500 相差 −1.0%。
3. **TP4 在中高并发更快，但低并发被 B12X 拖垮**：C8 648–682（TP2 605）、C4 459–475（387）、
   C2 317–322（260），而 **C1 只有 71–77（TP2 192）**。
4. **C1 崩塌的根因是 B12X PCIe allreduce 在 world size 4 上**。把
   `VLLM_ENABLE_PCIE_ALLREDUCE=0`（TP 组退回 PYNCCL）后，TP4 的 C1 从 71–77 恢复到
   **211.4 tok/s**，C8 基本不变（684.7）。
5. **TP2 相反：PYNCCL 不比 B12X 快，反而略慢**。同一批 GPU（`0,1`）、同一时段、同一脚本的
   五轮对照：C1 从 **190.4 降到 167.1**（−12%）、C8 从 **601.4 降到 587.6**（−2.3%）、
   32K 冷预填持平（9,270 vs 9,254）。原因见下面「TP2 的 B12X vs PYNCCL 对照」一节：
   ws2 有一条 B12X 专用快车道，而 ws4 没有。

## 稳态输出（每档每并发预热 15s 后测 30s）

| 配置 | C1 | C2 | C4 | C8 | 32K 冷预填 |
|---|---:|---:|---:|---:|---:|
| TP2, B12X, `device=0,1` | 192.5 | 259.8 | 387.1 | 604.9 | 11,075 |
| TP4, B12X, `device=0,1,2,3` | 71.3 / 77.2 | 322.3 / 316.9 | 458.6 / 474.7 | 682.3 / 647.7 | 9,643 / 9,443 |
| TP4, B12X, `device=3,4,5,6`（NUMA1，利用率 0.96） | 101.9 | 332.6 | 499.0 | **723.7** | 8,204 |
| TP4, PYNCCL, `device=0,1,2,3` | **211.4** | 321.0 | — | 684.7 | — |
| TP2, PYNCCL（band0）, `device=0,1` | 174.1 | 233.5 | 389.6 | 586.6 | 9,254 |
| TP3, 旧 r27 镜像, PyNCCL, `device=0,1,2`* | 172.1 | 228.0 | 429.1 | 619.4 | 10,218 |

TP4 改用 NUMA1 独占的 `3,4,5,6` 后，**所有并发档位都变快**（C1 77→102、C4 475→499、
C8 682→724），说明跨 socket 的 allreduce 确实是 C1 崩塌的一部分。但 C1 仍远低于同一
TP4 组走 PyNCCL 的 211.4，所以**跨 NUMA 只是次要项，主因仍是 B12X 在 world size 4 上的
小消息路径本身**（见下节）。该行利用率是 0.96 而非 0.975（GPU6 上还有 ComfyUI 842 MiB），
KV 7,167,192 tokens，比 0.975 的 TP4 少 2.9%，不影响 TPS 对比结论。

TP4 行给出两次独立运行；TP3 行来自旧镜像的保留结果（`NUM_SEQS=16`、batch 8192、显存
利用率 0.88、`max_model_len=1,000,000`），不是同一软件栈，仅作参考。TP2 行来自本次
同一脚本的一次扫描（五轮独立复测的中位数为 C1 182.3 / C8 600.1 / 预填 11,131，见
`../v2/reports/performance-20261011-tp2.md`）。**TP2 PYNCCL 行**的 C1/C8 取五轮中位数，C2/C4 只有
首轮扫描的样本；归档核对发现 `decode-run2.json` 另有 C2/C4，
两次原始读数见 [v9](../v9/README.md)。它的取数窗口比 TP2 B12X 行晚约 7 小时
（预填漂移见「踩过的坑」一节）。

verifier 速率：TP2 C1 65.9、C8 225.3 steps/s；TP4(B12X) C1 25.9–28.9、C8 255.8–258.9；
TP4(PYNCCL) C1 78.8、C8 255.3。TP4 的 C8 步速明显高于 TP2，但 C1 步速用 B12X 时反而低 4 倍。

## FP8 KV 容量与显存

| 配置 | 上报 KV tokens | KV 显存 | 1M 请求最大并发 |
|---|---:|---:|---:|
| TP2 | 1,288,411 | 8.54 GiB/rank | 1.23x |
| TP4, B12X | 7,381,975 | 48.96 GiB/rank | 7.04x |
| TP4, B12X, `device=3,4,5,6`（利用率 0.96） | 7,167,192 | — | 6.84x |
| TP4, PYNCCL | 7,372,544 | — | 7.03x |
| TP3, 旧 r27 镜像（0.88 利用率） | 1,658,649 | 17.99 GiB/rank | — |

文档参考：TP2 1,301,500（Karmic Kraken 表），TP4 7,395,064（`benchmarks/tp4-memory-controls.md`）。
本机 TP2/TP4 分别低 1.0% / 0.18%，同一量级。TP3 的 1,658,649 是旧镜像且显存利用率只有 0.88，
不能与本表其它行直接比较。

## TP4 低并发异常：根因与代码证据

一句话：**vLLM 只把 ≤ 配置带宽的 allreduce 交给 B12X，其余自动回落 NCCL；恰好只有
C1 的消息尺寸落在 B12X 带宽内，而 B12X 在 world size 4 上的小消息 allreduce 比 NCCL
慢约一个数量级**，于是只有 C1 被拖垮，C2 以上完全看不出来。

### 1. 逐调用路由规则（决定谁处理这次 allreduce）

`vllm/distributed/device_communicators/b12x_pcie_all_reduce.py`：

```python
def _allreduce_max_bytes(world_size):
    configured = os.getenv("VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE")
    if configured is not None:            # profile 里显式设了 64KB
        return _parse_byte_size(configured)
    default = _parse_byte_size(envs.VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE)  # 默认 84KB
    return int(recommended_max_bytes(world_size, default=default))
```

`b12x/comm/pcie/pcie_oneshot.py`：

```python
def should_allreduce(self, inp):          # 功能上限
    inp_bytes = inp.numel() * inp.element_size()
    if inp_bytes > self.max_size:
        return False                      # 超限 → 本层交给 NCCL

def should_route_plain_allreduce(self, inp, *, generic_max_bytes, graph_capture=False):
    if self.world_size == 2:
        remote_push = (graph_capture and ... and rows <= TP2_PLAIN_REMOTE_PUSH_AUTO_MAX_ROWS)
        return remote_push or inp_bytes <= generic_max_bytes
    return inp_bytes <= generic_max_bytes   # world size 4：只有 ≤ 带宽才用 B12X
```

- profile 固定 `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=64KB`，且**这个环境变量优先于库的
  推荐值**（`_allreduce_max_bytes` 里 `configured is not None` 直接 return）。
- **world size 2 有一条 TP2 专用的 remote-push 通道**，在 CUDA graph 捕获时把带宽放宽到
  `TP2_PLAIN_REMOTE_PUSH_AUTO_MAX_ROWS = 64` 行 × 4096 × 2 B = **512 KB**
  （默认开启 `B12X_PCIE_TP2_PLAIN_REMOTE_PUSH=1`）。TP2 的 allreduce 走的是这条快路径。
- **world size 4 没有这条通道**，严格按 `generic_max_bytes`（本机 = 64 KB）判断。

### 2. 为什么只有 C1 掉下去

消息量 ≈ tokens × 4096 × 2 B：

| 并发 | 每步 token（K5+1，按 graph 尺寸对齐） | 消息 | 落在 64KB 带宽内？ | 处理者 |
|---:|---:|---:|---|---|
| C1 | 6 → 8 | 49–64 KB | 是 | **B12X oneshot** |
| C2 | 12 → 16 | ≈131 KB | 否 | NCCL（自动回落） |
| C8 | 48 | ≈393 KB | 否 | NCCL（自动回落） |

这正好解释了观测曲线：**C1 被 B12X 拖垮，C2 一跳就正常，C4/C8 甚至比 TP2 更快**
（后者是并行度更高、每卡权重更少的收益，与 allreduce 无关）。

### 3. 量化

| 配置（同一组 GPU 0,1,2,3） | C1 每步 | C1 | C8 每步 | C8 |
|---|---:|---:|---:|---:|
| TP4 + B12X | 34.6 ms | 77.2 | 3.9 ms | 647.7 |
| TP4 + PYNCCL（`VLLM_ENABLE_PCIE_ALLREDUCE=0`） | 12.7 ms | 211.4 | 3.9 ms | 684.7 |

C1 每步被 B12X 多花 ~22 ms（约 86–129 次 allreduce/步 → 每次 ~170–250 µs），
而 C8 两者每步完全相同。固定延迟只在低批量暴露，是集合通信未被计算掩盖的典型特征。

再加上 NUMA1 实验：把 TP4 整体挪到 `3,4,5,6` 后 C1 每步从 34.6 ms 降到 24.9 ms，
说明**跨 socket 是次要项**（~10 ms），**主因仍是 B12X 的 ws4 小消息路径**（相对 NCCL 的
~12 ms 仍有 ~12 ms 差距）。旁证 NCCL 探针（2 rank，`rows×4096` bf16）：同 NUMA `0,1`
17.1 µs、跨 NUMA `0,3` 29.8 µs，跨 socket 只多 ~13 µs/次，量级远小于每步多出的毫秒数。

### 4. 对部署的含义

- 要在本机用 TP4，**关掉 B12X 的 TP allreduce**（`VLLM_ENABLE_PCIE_ALLREDUCE=0`，或把
  `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` 压到 0，让所有 TP allreduce 都走 NCCL）即可拿回
  C1 ≈ 211，C8 不变。
- 文档 profile 里 64 KB 这个值是**保守**的：库对 ws2 的推荐值实际是 512 KB。对这个 host
  来说方向正好相反——ws4 应当把带宽**收小**而不是放宽。
- 目前**尚未隔离** B12X ws4 oneshot 为什么慢（内核几何/对端 push 次数/autotune 选参都未
  验证）。已验证的只是"它慢"以及"vLLM 在什么尺寸会选它"。

## TP2 的 B12X vs PYNCCL 对照

TP2 **不能**用 `VLLM_ENABLE_PCIE_ALLREDUCE=0` 做对照：关掉 B12X 后 TP 组会落到旧版
custom allreduce，在当前硬件上直接崩溃（`custom_all_reduce.cuh:164 'invalid argument'`，
sm_120）。可行的等价做法是 `ALLREDUCE_MODE=band0`——保留 B12X 注册（于是旧版
custom allreduce 仍在派发链之外），但把两条带宽都压到 0：
`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0KB` **和**
`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0KB`（普通路径与 fused 路径是两条独立带宽，
只压一条不够）。启动日志确认生效：

```
Using B12X PCIe all-reduce (algorithm=oneshot, one-shot max=0, fused max=0, ...)
Using ['B12X_PCIE', 'PYNCCL'] all-reduce backends ... for group 'tp:0'
```

即所有 TP allreduce 都落到 PYNCCL。两次配置的 KV cache 都是 1,288,411 tokens，其它参数一致。

### 结果：PYNCCL 更慢，不是更快

同一台机、同一时段、同一脚本（`--concurrency 1,8`、预热 15s、测 30s），各 5 轮：

| TP2 后端 | C1 样本 | C1 中位数 | C1 steps/s | C8 样本 | C8 中位数 | C8 steps/s |
|---|---|---:|---:|---|---:|---:|
| B12X（one-shot max=64KB, fused 84KB） | 175.9, 181.4, 196.8, 197.5, 200.2 | **196.8** | 66.95 | 592.9, 595.4, 608.0, 609.2 | **601.7** | 225.69 |
| PYNCCL（band0） | 152.9, 157.1, 174.1, 174.6, 176.9 | 174.1 | 61.76 | 571.3, 577.7, 586.6, 594.9, 607.6 | 586.6 | 221.35 |

C1 均值 190.4 → 167.1（−12%），C8 均值 601.4 → 587.6（−2.3%）。C1 的差距主要来自
step 速率（66.95 → 61.76，−7.8%），接受长度只有小幅差别（2.95 → 2.81）。

### 为什么 ws2 的结果和 ws4 相反

同一份 B12X 代码里，**world size 2 有一条专用快车道，world size 4 没有**
（`b12x/comm/pcie/pcie_oneshot.py` 的 `should_route_plain_allreduce`）：

```python
if self.world_size == 2:
    remote_push = (graph_capture and ... and rows <= TP2_PLAIN_REMOTE_PUSH_AUTO_MAX_ROWS)
    return remote_push or inp_bytes <= generic_max_bytes      # ws2: 捕获期可放宽到 512 KB
return inp_bytes <= generic_max_bytes                         # ws4: 只按 64 KB 带宽
```

于是同样的小消息：TP2 走 B12X 的 remote-push 路径（比 PYNCCL 略快），TP4 走 B12X 的
oneshot 路径（比 PYNCCL 慢约一个数量级）。这解释了为什么"关掉 PCIe allreduce"在 TP4 是
巨大改善、在 TP2 反而是负优化。

**部署结论：ws2 保持 B12X 默认；ws4（本机 TP4）才需要把 TP allreduce 交给 PYNCCL。**

## util 0.965：只保留 GPU0,1 的 TP2 生产配置

`0.975` 的 KV 最多，但显存余量接近 0；把利用率收到 **0.965** 只损失 11% KV，换来约
2.4 GiB/rank 的余量，吞吐落在跑间噪声内。显存账（vLLM 启动日志，每 rank）：

```
device total 94.97 GiB = 固定 83.95 + KV
固定 = 82.2 (weights+non-torch) + 1.2 (peak activation) + 0.55 (CUDA graph)
利用率下限 = 83.95 / 94.97 = 0.884      实测 FP8 KV 密度 ≈ 150,690 tokens/GiB
```

| `gpu_memory_utilization` | KV/rank | 上报 KV tokens | 1M 请求并发 |
|---:|---:|---:|---:|
| 0.88 | 负（低于 0.884 下限，**起不来**） | — | — |
| 0.958 | 7.03 GiB | ≈1,060,000（计算值） | 1.01× |
| **0.965** | **7.6 GiB** | **1,145,270**（实测） | **1.09×** |
| 0.9718 | 8.34 GiB | ≈1,257,000（计算值） | 1.20× |
| 0.975 | 8.55 GiB | 1,288,411（实测） | 1.23× |

单个 1M 请求的最低利用率是 **0.958**；0.88 不可能起来。0.975 会 OOM 的担心不成立
（在 0.975 上实测一条完整 1M 请求，KV 池占用峰值只有 0.657，零 OOM），它的问题是
没有任何余量。

该配置下的吞吐与**不同上下文**的 TPS 见
`../v10/reports/performance-20261011-tp2-u965.md`；每格原始数据在 `../v10/experiments/context/`。

## 文档参考与差异

| 指标 | 本机 TP2 | 文档 TP2 (KK) | 本机 TP4 | 文档 TP4 (Max-Q) | 文档 TP4 (直连 root 机) |
|---|---:|---:|---:|---:|---:|
| C1 tok/s | 192.5 | 212.5 | 71–77 (B12X) / 211.4 (PYNCCL) | 254.8 | 149.8 |
| C8 tok/s | 604.9 | 667.5 | 648–682 | 887.6 | 670.0 |
| 32K 预填 | 11,075 | 11,392 | 9,443–9,643 | 14,257 | — |
| KV tokens | 1,288,411 | 1,301,500 | 7,381,975 | 7,395,064 | — |

文档 TP4 的直连 root 机（`models/ds4f-b12x-pcie-autotune.md`）同样使用 Server Edition 卡，
本机 TP4 的 C8 与该参考吻合（648–682 vs 670），但该参考的 C1（149.8）高于本机 B12X（71–77）而
低于本机 PYNCCL（211.4），说明 allreduce 选择强依赖主机拓扑（该文档也明确写了按行数校准）。

## 复现

以下命令从 `scripts/` 目录执行；部署脚本在目标机运行，测速脚本在工作机运行。
读取既有数据的汇总命令可在任意目录用脚本路径调用。

- `deploy-tp-mode.sh`：通用启动脚本，TP / 显卡集合 / 利用率 / 端口 / 容器名 / 卷都可覆盖：
  `TP=2 GPUS=0,1 PORT=48000 UTIL=0.975 ALLREDUCE_MODE=band0 \
    NAME=ds4-0731-kk-tp2-band0-20261011 VOLUME=ds4-0731-kk-tp2-20261010-runtime \
    ./deploy-tp-mode.sh`
  `ALLREDUCE_MODE=default|off|band0`（`off` = `VLLM_ENABLE_PCIE_ALLREDUCE=0`；
  `band0` = 保留 B12X 但把普通 + fused 两条带宽都压到 0 → 全走 PYNCCL）。容器同名时会自动
  改名为 `<name>-prev-<时间戳>` 保留日志，失败重试不会丢证据。复用已有 `/cache` 卷约 11–12
  分钟起服务；全新卷要 30 分钟以上。启动耗时取决于卷的冷热，`ENGINE` 就绪以 `/health` 200 为准。
- `deploy-tp.sh <2|3|4>`：早期版本，硬编码显卡集合（2=`0,1`、3=`0,1,2`、4=`0,1,2,3`），
  仅保留作历史记录。
- `smoke.py --host <url>`：连贯性冒烟测试（法国首都、17×23、水沸点），查空答/重复循环/
  usage 计数。**`sweep.sh` 会先跑它，失败就拒绝出结果**（`smoke.log` 留在结果目录），
  避免"引擎静默损坏但 TPS 看起来正常"。
- `sweep.sh <bench_client> <result_dir>`：跑 C1/2/4/8 + 冷 32K 预填；需 `KV_BUDGET`，
  端点用 `BENCH_HOST` 覆盖（默认 48000，NUMA1 那轮用 `http://10.10.80.30:48001`）。
- `summarize.py`：打印各档表格与有效性标志。
- `ctx-sweep.sh <bench_client> <result_dir>`：把上下文维度**批量**串在一次调用里
  （0/8k/32k/128k + 256k/512k + 冷预填）。**已知会产出脏格，仅保留作历史**，新的上下文
  测量用 `ctx-cells.sh`。
- `ctx-cells.sh <bench_client> <result_dir> [ctx:conc ...]`：上下文扫描的正确形态，**每格
  一个独立进程**。默认网格是 C1×{0,8k,32k,128k,256k,512k}、C2×{0,8k,32k,128k}、
  C4×{0,8k,32k,128k,256k}、C8×{0,8k,32k}。需 `KV_BUDGET`，端点用 `BENCH_HOST` 覆盖。
- `ctx-table.py [cell_dir ...]`：把各 `ctx-*.json` 汇总成上下文 TPS / steps/s / 接受长度 /
  TTFT 的中位数矩阵，列出全部原始样本并单独标出无效格（默认读
  `../v10/experiments/context/cells{,-repeat,2,3}` 与
  `../v10/experiments/standard/decode.json`、`../v10/experiments/standard/reruns/*.json`）。
- `longctx_check.py --host <url> --target-tokens 1000000`：发一条**真实**的 ~1M token 请求，
  用 `/tokenize` 校准长度并回读服务端 `prompt_tokens`。默认 `max_tokens=512`——本服务器
  thinking 默认开，预算给小了会把输出全花在 reasoning 通道上、`content` 为空，
  那是脚本假失败而不是服务异常。
- 结果目录：`../v2/experiments/{tp-scan,b12x-rerun,document-five-rounds}/`、
  `../v4/experiments/{run1,run2}/`、`../v5/experiments/tp-scan/`、
  `../v7/experiments/{tp-scan,prefill-rerun}/`、`../v9/experiments/band0/`、
  `../v10/experiments/standard/`（0.965 标准扫描 + 复跑）、
  `../v10/experiments/context/`（上下文格、预填、1M 验证、`context-table.txt`）。
  `prefill-now.json` 根据端口 48001 和 KV budget 7,167,192 从旧 `tp4-nccl/`
  调整归属到 v7 的 `prefill-rerun/`，不是 TP4 PYNCCL 的预填成绩。

### 目标机状态与踩过的坑

- GPU6 上常驻用户自己的 ComfyUI（842 MiB）。容器内 `cuda:3` 就是物理 6 号卡，该卡会比其余
  三张少约 0.83 GiB，因此 **`gpu_memory_utilization=0.975` 在 `3,4,5,6` 上必然启动失败**
  （`Free memory on device cuda:3 (92.29/94.97 GiB) ... less than 0.975`）。NUMA1 那轮用 0.96。
- `docker stop` 会超时并 SIGKILL vLLM worker（exit 137），紧接着启动新容器时上一份显存可能
  尚未释放，会以同样的 `Free memory ... less than` 报错失败。等十几秒让显存排空即可，与
  "卡没空出来" 无关。
- 启动慢的那 15–18 分钟是 B12X/DeepGEMM 的 JIT + autotune + DSpark graph 捕获，期间
  EngineCore 会每分钟刷 `No available shared memory broadcast block found in 60 seconds`，
  属正常等待，不是卡死。
- `qwen3-0.8b` 不是普通进程，是 k8s `yatai/qwen3` Deployment（BentoML + circusd 托管，
  `vllm serve` 只是它的子进程），`kill` 会被自动拉起。本轮改为
  `kubectl -n yatai scale deployment qwen3 --replicas=0`（spec 备份在
  `../archive/k8s-backup/qwen3-deploy.yaml`），恢复用 `--replicas=1`。
- **这台机的 32K 冷预填会随时间明显漂移**：同配置同脚本，TP2 B12X 上午 11,075–11,131 tok/s，
  傍晚只有 9,224–9,366；TP4-numa1 也从 8,204 掉到 6,867（都约 −16%）。同期 decode 没有
  变化（B12X C8 仍是 592.9–609.2）。漂移期间 GPU 满频（2422/2430 MHz）、无双温/功耗
  throttle、宿主 CPU 98% 空闲、网络 RTT 0.55–3.4 ms，暂未定位原因。**因此跨时段的预填
  对比不可靠**，本页 TP2 的 B12X vs PYNCCL 只用同一批五轮对照。

- **跨上下文批量跑同一份结果不可靠**：`ctx-sweep.sh` 用 `--no-resume` 把多格串在一次调用里
  （`--concurrency 1,4 --contexts 0,8k,32k,128k`），出来的脏格与自身复测差 5 倍
  （C4@32K 76.8 vs 393.0、C4@128K 261.2 vs 367.2、C1@256K 53.5 vs 170.2、C1@512K 1.9 vs
  160.5）。同一并发在 `ctx=0` 的格子没被污染，说明是**大上下文那一格把后续格带偏**，不是
  并发本身的问题（原因未定位：可能是前一格的残余 KV/prefix 与调度状态）。**上下文维度一律
  用 `ctx-cells.sh` 一格一进程测**，`ctx-table.py` 汇总。
- 单格单跑仍有约 ±10% 跑间波动（C1@0 六次 170.9–189.9），256K 那格四次甚至跨 34%
  （128.2/147.0/171.0/171.8）。**结论只从中位数取，且要附样本数**；不要把单次读数当分位延迟。

现状（2026-10-11 10:30 UTC）：**48000 上只跑 `ds4-0731-kk-tp2-u965-20261011`**
（TP2，GPU `0,1`，利用率 0.965，B12X 默认，`max_model_len=1048576`，KV 1,145,270，
`restart=unless-stopped`——它是唯一一个设了自启策略的容器，其余实验容器保持
`--restart no`，免得起不来的配置重启循环占卡。选 `unless-stopped` 而不是 `always`：
宿主重启会拉起来，但明确 `docker stop` 之后保持停止，方便主动下线做维护）。
其余 ds4 容器全部 `docker stop` **保留未删**：`ds4-0731-kk-tp2-20261010`（0.975 TP2）、
`ds4-0731-kk-tp2-band0-20261011`、`ds4-0731-kk-tp4-*`、`ds4-0731-kk-tp3-20261011`、
原始 `ds4-0731-r27`（Exited）。GPU2–5 空闲，GPU6 常驻用户自己的 ComfyUI（855 MiB）。
