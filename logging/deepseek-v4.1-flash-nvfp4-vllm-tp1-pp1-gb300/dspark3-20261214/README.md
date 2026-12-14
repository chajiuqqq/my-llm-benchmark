# dspark3-20261214：DSpark=3 + 关闭前缀缓存 + max_tokens=512

DeepSeek-V4.1-Flash-NVFP4 在单卡 GB300（TP1/PP1）上，`num_speculative_tokens=3`、
**前缀缓存关闭**（`--no-enable-prefix-caching`）、`max_tokens=512`、**3 轮** 的
性能测试与峰值吞吐测试。

## 配置

| 项 | 值 |
|---|---|
| 部署 | `docker run`，容器 `ds41-flash-nvfp4-gb300-tp1-dspark`，端口 8000 |
| 镜像 | `ds41-flash-nvfp4-gb300-tp1:vllm034-mxfp4engram`（与前两轮相同） |
| 启动 | `SPEC_TOKENS=3 ENABLE_PREFIX_CACHING=0 bash deployment/ds41-flash-nvfp4-gb300-tp1-dspark-start.sh` |
| 推测解码 | `{"method":"dspark","num_speculative_tokens":3}`（覆盖 checkpoint 默认草稿宽度 5） |
| 前缀缓存 | **关闭**，日志确认 `enable_prefix_caching=False` |
| KV cache | 30,042,453 tokens（62.27 GiB） |
| 上下文 | `max_model_len=1048576`，`max_num_seqs=24`，`max_num_batched_tokens=8192` |
| 输出上限 | `max_tokens=512` |
| 轮数 | 3 |

启动脚本的 `ENABLE_PREFIX_CACHING` 开关是本轮新增（默认 1，保持旧行为）。

## 子轮

| 子轮 | 矩阵 | 结果目录 | 部署记录 |
|---|---|---|---|
| `perf` | ctx=0 × C1/C8/C24（与 `dspark-20261207` 同矩阵） | `results-perf/` | `deployment-perf.md` / `deployment-perf.json` |
| `peak` | ctx=0 × 并发 1,2,4,8,12,16,20,24 | `results-peak/` | `deployment-peak.md` / `deployment-peak.json` |

两个子轮共用同一服务，时间范围 perf 11:03:23–11:12:03、peak 11:12:19–11:30:38。
脚本 `bench.sh` 的 trap 会为每个子轮各写一份 `deployment-<子轮>.{md,json}`。

## perf 结果（3 轮中位数，ctx=0）

| 并发 | 合计 TPS | 单请求 TPS | steps/s | accepted length | 有效并发 |
|---:|---:|---:|---:|---:|---:|
| 1 | 88.43 | 96.36 | 40.15 | 2.203 | 1.0 |
| 8 | 184.23 | 24.53 | 84.64 | 2.183 | 7.9 |
| 24 | 294.33 | 13.15 | 139.44 | 2.124 | 24.0 |

9 行样本全部 `ok`，6 个 job 退出码全 0，无 `kv_budget_exceeded`。

## peak 结果与判定（3 轮中位数，ctx=0）

| 并发 | 合计 TPS | 增幅 | 单请求 TPS | 有效并发 |
|---:|---:|---:|---:|---:|
| 1 | 91.78 | — | 96.17 | 1.0 |
| 2 | 110.51 | +20.4% | 57.36 | 2.0 |
| 4 | 144.87 | +31.1% | 37.80 | 3.9 |
| 8 | 184.28 | +27.2% | 24.54 | 7.9 |
| 12 | 214.42 | +16.4% | 20.28 | 11.9 |
| 16 | 236.33 | +10.2% | **17.18** | 15.8 |
| 20 | 268.18 | +13.5% | 14.73 | 19.9 |
| 24 | 291.17 | +8.6% | 13.05 | 24.0 |

- **承载并发 12**（增幅 ≥ 5% 且单请求 TPS ≥ 20 的最高档位）。
- **触发条件：单请求 TPS 不达标**（C16 为 17.18 < 20）。
- **未触发吞吐停滞**：C24 增幅仍有 +8.6%，合计 TPS 尚未见顶。
- 24 行样本全部 `ok`，无 INVALID。
- 单请求 TPS 取 `output_tps_per_user_avg`，未用 `aggregate_tps / C` 代替。

### 峰值测试的局限

服务 `max_num_seqs=24`，超过 24 的并发只会排队，客户端会把「有排队 / 有效并发低于
目标 95%」判为 `capacity_limited` 并将整格标为 INVALID，所以阶梯止于 24。
**合计 TPS 在 C24 仍未收敛，本轮未能测出吞吐拐点**；要确认拐点需放宽
`--max-num-seqs`，那会改变显存与 cudagraph 配置，属于另一口径。

## 启动过程记录

首次启动（10:24:14）在 KV cache 初始化阶段失败：
`ValueError: No available memory for the cache blocks`。原因是启动时 GPU 被其他进程
占用 19.7 GiB（日志 `Free memory on device (229.8/249.5 GiB)`），0.97 利用率下
0 个 KV block 放得下。这些进程退出后（GPU 残留 39 MiB）第二次启动成功。
完整日志见 `evidence/server-attempt1-failed.log`，过程见 `maintenance.log`。

## 与历史轮次的口径差异

**不能与 `dspark-20261207` 直接对比吞吐**：

| 项 | `dspark-20261207` | 本轮 |
|---|---|---|
| `max_tokens` | 8192 | **512** |
| 前缀缓存 | 开（默认） | **关** |
| 轮数 | 5 | 3 |
| KV cache | 31,146,007（MTP=2） | 30,042,453 |
| 推测解码 | MTP 2 / 4 / 6 | MTP 3 |

输出上限与前缀缓存都变了，吞吐差异不能归因给单一开关。

## 文件

- `bench.sh`：本轮专属脚本（就绪校验、四时点显存采样、trap 收尾落盘）。
- `bench-perf.out` / `bench-peak.out`：两个子轮的完整输出。
- `deployment-perf.{md,json}` / `deployment-peak.{md,json}` / `deployment.{md,json}`：
  部署记录（`deployment.*` 与 peak 相同）。
- `gpu-memory.log`：四时点 `nvidia-smi` 原始输出。
- `maintenance.log`：启动、失败、清理全过程。
- `evidence/`：`server.log`、`server-attempt1-failed.log`、`models.json`、
  `smoke-text.json`、`metrics.json`、`container-inspect.json`。
- `results-perf/` / `results-peak/`：原始 JSON、日志、`manifest.json`、
  `samples.csv`、`summary.md`。
