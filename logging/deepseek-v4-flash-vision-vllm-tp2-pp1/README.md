# v2：DeepSeek-V4-Flash-Vision-Exp TP2（GPU0/1，端口 48000，8 槽，输出上限 16k）

2026-11-03 在 `pindev@10.10.80.30`（aiserver03）部署。相比
[v1（GPU4/5、端口 48010、4 槽）](../ds4-vision-tp2-45-48010/README.md)，换了
GPU 对、端口、槽位数、显存占用率和调度参数，按仓库版本规则记为 **v2**。

API：`http://10.10.80.30:48000`，模型名 `DeepSeek-V4-Flash-Vision-Exp`。

## 结论

- **16 格 decode 里 15 格有效**，ctx=0 合计吞吐
  **C1/C2/C4/C8 = 164.7 / 269.2 / 369.0 / 549.5 tok/s**；4K/32K/128K 与 ctx=0
  基本持平（128K C8 因 KV 预算超限被工具跳过，见下）。
- 拿满 **1,048,576 完整上下文**（1M），KV 1,104,453 tokens，8 槽并发
  （1M 上下文时每请求并发上限 1.05x，属正常）。
- 16k 输出上限**实测生效**：请求 `max_tokens=20000` → 实际 16384、`finish=length`。
- 冒烟 4/4（文本 3 + 图片 1），图片输入专项 4/4。

## 本次参数（相对 v1 的变化）

| 参数 | v1 | **v2** | 说明 |
|---|---|---|---|
| GPU | 4,5 | **0,1** | NUMA0，原先跑 ds4-0731 的那一对 |
| 端口 | 48010 | **48000** | 接管 ds4-0731 的服务入口 |
| `MAX_NUM_SEQS` | 4 | **8** | 解码槽位 |
| `MAX_CUDAGRAPH_CAPTURE_SIZE` | auto(16) | **32** | 见下方专节 |
| `GPU_MEMORY_UTILIZATION` | 0.95 | **0.965** | GPU0/1 独占，无同卡邻居 |
| `PREFILL_POLICY` | （未设） | **decode-aware** | |
| `PREFILL_COMPUTE_SHARE` | （未设） | **auto** | |
| `MAX_PARALLEL_PREFILLS` | （未设） | **auto** | |
| 输出上限 | 无 | **16384** | `OVERRIDE_GENERATION_CONFIG.max_new_tokens` |
| `--restart` | no | **unless-stopped** | 服务化 |

调度三元组与 ds4-0731 那次 TP2 经验一致；启动日志确认全部生效：
```text
'gpu_memory_utilization': 0.965, 'max_num_seqs': 8,
'prefill_compute_share': 'auto', 'max_parallel_prefills': 'auto',
'prefill_policy': 'decode-aware', 'max_cudagraph_capture_size': 32,
'override_generation_config': {'temperature': 1.0, 'top_p': 0.95, 'max_new_tokens': 16384}
cudagraph_capture_sizes -> [1, 2, 4, 8, 16, 24, 32]
```

### 为什么 cudagraph 捕获尺寸要 32 而不是 8

`MAX_CUDAGRAPH_CAPTURE_SIZE` 的单位是**每次前向的 token 数**，不是序列数。
DSpark K3 下每条序列每步吃 `1 + 3 = 4` 个 token：

- `vllm/v1/worker/gpu/model_runner.py:455`
  `decode_query_len = num_speculative_steps + num_new_sampled_tokens_per_step` = 4
- 同文件 867-875 的 uniform-decode 构图逻辑：
  `num_reqs = num_tokens // decode_query_len` → 捕获 8 token 只够 2 条序列
- `vllm/config/compilation.py:1560+`：capture sizes 必须是 `decode_query_len` 的倍数

所以 8 槽需要 `8 × 4 = 32`。**首轮按字面值设 8 实测印证了这一点**：

| 并发 | 每步 token | 捕获上限 8 | 实测合计 TPS |
|---|---|---:|---:|
| C1 | 4 | 命中 graph | 175.7 |
| C2 | 8 | 恰好命中 | 268.2 |
| C4 | 16 | 超出 → eager | **26.9**（TPOT 147ms）|
| C8 | 32 | 超出 → eager | 51.3 |

改 32 之后 C4 = **369.0**、C8 = **549.5**，TPOT 回到 10.9 / 14.8 ms。
旁证：v1 用 `auto`、4 槽时自动解析成 16 = 4×4，正是同一规则。

## Benchmark

共享 [deployments/benchmark](../../deployments/benchmark/README.md) 流程，单轮快测，
15s 预热 + 30s 测量，temperature=1、respect EOS、`max_tokens=8192`，
KV budget 用本次启动日志实测 **1,104,453**，上下文上限 **1,048,576**。

**合计输出 tok/s（全部 15/16 格 ok）：**

| 上下文 | C1 | C2 | C4 | C8 |
|---|---:|---:|---:|---:|
| 0（约 144 tok） | 164.7 | 269.2 | 369.0 | **549.5** |
| 4K | 173.6 | 257.8 | 364.5 | 553.8 |
| 32K | 172.4 | 260.8 | 354.5 | 546.7 |
| 128K（完整 131072） | 166.6 | 252.7 | 328.4 | — (KV 超限) |

- TPOT：ctx=0 为 6.12 / 7.64 / 10.92 / 14.75 ms；128K 下 C4 升到 12.01 ms（+10%）。
- 单请求 TPS（ctx=0）：163.3 / 131.0 / 91.8 / 67.9。
- 冷 prefill：8K = **7,043 tok/s**（TTFT 1.16s），32K = **8,830 tok/s**（TTFT 3.71s）。
- DSpark K3 接受长度约 2.2–2.3。

### C1 长上下文 TTFT（8k / 200k / 500k）

共享流程的 standalone prefill 只校准到 128k，200k/500k 用
[`ttft_probe.py`](ttft_probe.py) 单独测：每次请求带唯一随机前缀（防止 prefix
cache 把 prefill 变成命中），流式读第一个 `reasoning_content`/`content` delta 作为
首 token，token 数由 `/tokenize` 校准并以响应 `usage.prompt_tokens` 为准。

| 目标上下文 | 实际 prompt tokens | TTFT | 有效 prefill 速率 | 采样 |
|---:|---:|---:|---:|---|
| 8K | 8,288 | **1.18–1.20 s** | 6,930 tok/s | 6 次（后 4 次稳定值）|
| 200K | 200,119 | **23.45 s** | 8,533 tok/s | 23.60 / 23.31 |
| 500K | 500,097 | **75.44 s** | 6,629 tok/s | 75.52 / 75.36 |

几点说明：

- **8K 有冷启动偏差**：服务空闲后的头两次是 2.38 / 2.37 s，之后稳定在
  1.18–1.20 s；共享流程那次 8K（39 个样本、含 15s 预热）也是 1.18 s，两者一致。
  上表取稳定值。
- **速率不是单调的**：8K 偏低是固定开销（调度、首 token 往返）占比大；200K 拿到
  最高 8,533 tok/s；到 500K 降到 6,629 tok/s。按边际速率看更清楚：
  8K→200K 为 **8,618 tok/s**，200K→500K 只有 **5,770 tok/s**，反应长上下文下
  DSA/indexer 与稀疏注意力的开销随上下文增长。
- 单请求 500K 占 KV 约 500K tokens（预算 1,104,453），仍在容量内；
  5 次请求全部 `finish` 正常，无截断。
- 原始数据：`results/ttft-c1-long.json`、`results/ttft-c1-8k.json`、
  对应 `.log`；128K 以内的工具口径结果见 `results/quick-20261103/prefill.json`。

**128k/C8 为什么是 INVALID**：`8 × (131072 + 8192) = 1,114,112 > 1,104,453`
（超 0.9%）。共享流程对 KV 超预算的格子直接跳过并记进 manifest，不会悄悄降并发；
这是容量边界，不是部署故障。要覆盖该格需要提高 util 或改用更长上下文的 KV 配置。

**与 v1 对比（同为 ctx=0，单轮，非同批启动）：**

| | C1 | C2 | C4 | C8 | KV | 上下文 |
|---|---:|---:|---:|---:|---:|---:|
| v1（GPU4/5, util .95, 4 槽） | 175.2 | 266.1 | 323.3 | n/a | 814,460 | 814,336 |
| **v2（GPU0/1, util .965, 8 槽）** | 164.7 | 269.2 | **369.0** | **549.5** | 1,104,453 | **1,048,576** |

C1 略低、C4 提升约 14%、并且首次拿到 C8 有效值；同时上下文从 814K 扩到完整 1M。
两轮之间 GPU 对和显存占用都不同，只作方向参考，不作严格 A/B。

## Smoke 与图片输入

```bash
python3 smoke.py --host http://10.10.80.30:48000
python3 vision_input_test.py --host http://10.10.80.30:48000 --out results/vision-input-20261103.json
```

均 4/4 通过。图片被切成 108 / 312 个多模态 token；细节类提问需
`max_tokens ≥ 1024`（默认 thinking=high，512 会被截断成空 `content`）。

**16k 输出上限验证**：`max_tokens=20000` 的请求返回 `completion_tokens=16384`、
`finish=length`，说明服务端全局上限生效。

## 运维

```bash
# 部署（在 30 上；GPU0/1 必须空闲）
bash /home/pindev/ds4-vision-tp2-01-48000/deploy.sh

# 状态
docker logs -f ds4-vision-tp2-01-20261103
curl -fsS http://127.0.0.1:48000/health
curl -fsS http://127.0.0.1:48000/v1/models

# 回到 ds4-0731 文本服务（占用同一对 GPU 与端口，需先停本容器）
docker stop ds4-vision-tp2-01-20261103
docker start ds4-0731-kk-tp2-u965-20261011
```

`--restart unless-stopped`：跟随主机重启自动拉起，`docker stop` 后保持停止。

## 目录结构

```text
.
├── README.md              # 本文
├── config.json            # 机器可读配置摘要
├── deploy.sh              # 部署脚本（GPU0/1、端口 48000、cgbs=32）
├── bench.sh               # 共享 benchmark 入口（C1–C8）
├── smoke.py               # 文本 + 图片冒烟
├── vision_input_test.py   # 图片输入专项
├── ttft_probe.py          # C1 长上下文 TTFT（8k/200k/500k，流式首个 delta）
├── assets/                # 模型自带示例图
├── evidence/startup.log   # 本次启动完整日志
└── results/
    ├── quick-20261103/    # 16 格 decode + prefill 原始 JSON、manifest、summary
    ├── ttft-c1-long.json  # 200k/500k（含 8k）TTFT 原始数据
    ├── ttft-c1-8k.json    # 8k 六次重测
    └── vision-input-20261103.json
```

脚本与结果已同步到 30 上 `/home/pindev/ds4-vision-tp2-01-48000/`。
