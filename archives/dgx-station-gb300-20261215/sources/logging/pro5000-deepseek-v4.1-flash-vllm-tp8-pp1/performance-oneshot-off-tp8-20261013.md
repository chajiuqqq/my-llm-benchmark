# DS4.1 Flash / TP8 PRO 5000：关闭 B12X PCIe oneshot 后的高并发、长上下文与冷 prefill 验证

测试日期：2026-10-13（UTC）。服务 `100.91.163.25:8000`，8 × RTX PRO 5000 72GB，
容器 `ds41-flash-tp8`，镜像 `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`。

结论：把 B12X PCIe oneshot 的普通阈值与 fused 阈值同时置 0 后，补测 C1–C32 全并发、
0/4K/32K/121856 四档上下文与冷预填充，**没有发现高并发或长上下文方向的退化**。
ctx=0 的 C1 从约 48 提升到 185 tok/s（×3.9），C2 从约 72 提升到 331（×4.6），
C8 从约 423 提升到 632（×1.5）；C16/C32 与关闭前基本持平甚至略升
（784/1252 对 765/1240）。121856 档的衰减与关闭前同量级（C32 −5.5%，
上一版为 −4.5%），冷 prefill 吞吐不变。据此把该设置写入 `compose.yaml`。

本报告是 [oneshot 阈值 A/B](performance-oneshot-ab-20261013.md) 的后续：A/B 只用
C1/C2/C8、context=0 证明了收益，本轮把它扩展到高并发与长上下文，确认可以固化。

## 配置

只改两个环境变量，其余保持原部署：TP8/DCP1、`--adaptive-verification=true`
`--adaptive-verification-cost-scale 0.5`、probabilistic 草稿采样、RAM Engram、
131072 context、32 request slots、4096 prefill budget、`B12X_AUTOTUNE=1`、GPU-only
prefix cache、每卡 300 W 功率上限。启动日志确认
`Using B12X PCIe all-reduce (algorithm=oneshot, one-shot max=0, fused max=0,
two-shot bf16 max=off, DMA min=6291456)`；容器内环境变量
`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0`、`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0`。

| 变量 | 本部署（off） | 原部署（on） |
|---|---:|---:|
| `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` | 0 | 98304（96 KiB） |
| `VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE` | 0 | 98304（96 KiB） |

启动到就绪 419 秒（B12X 调优计划与编译产物已在 runtime 卷中缓存）。
本轮启动的 KV cache 为 5,244,362 logical tokens，测试时 `--kv-budget 5244362`。

## 测试口径

镜像内 `llm_decode_bench.py` v0.7.9，远端 loopback 客户端，15 秒预热、30 秒稳态窗口，
respect EOS，max_tokens=8192、temperature 1、top_p 0.95，OpenAI stream continuous
usage 计数。矩阵为 context = 0 / 4K / 32K / 121856，并发 1,2,4,8,16,32，外加冷
prefill 8K/32K；**每格五轮取中位数**（runner 默认），任一轮无效则整格判 INVALID。
全部 24 个 decode 单元格与 2 个 prefill 单元格五轮均 `ok`：无请求错误、无容量限制、
无循环输出、无预热超时、无 underfilled。用共享 runner 原样执行：

```bash
python3 ../benchmark/run.py /cache/bench-oneshot-off-ctx-20261013 \
  --suite full --rounds 5 --kv-budget 5244362 \
  --local-dir /home/devv/ds41-flash-tp8/bench-oneshot-off-ctx-20261013
```

“128K”档受 131072 total limit 约束，为输出预留空间后输入目标为 121856 tokens
（实际输入 121856），不是完整 131072-token 输入。

## 合计 TPS（tok/s，五轮中位数）

| 并发 | ctx=0 | 4K | 32K | 121856 | 121856 vs 0 |
|---:|---:|---:|---:|---:|---:|
| 1 | 185.36 | 199.95 | 185.82 | 192.30 | +3.7% |
| 2 | 330.68 | 340.22 | 331.91 | 335.63 | +1.5% |
| 4 | 464.36 | 457.10 | 457.74 | 449.25 | -3.3% |
| 8 | 631.67 | 636.26 | 626.57 | 618.14 | -2.1% |
| 16 | 784.49 | 805.08 | 792.11 | 760.41 | -3.1% |
| 32 | 1252.36 | 1255.66 | 1242.47 | 1183.06 | -5.5% |

与上一版 [context sweep（oneshot on，cost-scale 0.5）](performance-context-cs05-20261010.md)
的 ctx=0 逐点对比，长上下文没有引入新的退化：0→4K→32K 在波动内基本持平，
121856 档 C16/C32 的 −3% ~ −5.5% 与关闭前记录的 −3.5% ~ −4.5% 同量级。

### 与关闭 oneshot 前的对比

C1/C2/C8 用同一测试口径的 [A/B 五轮 on 组](performance-oneshot-ab-20261013.md)；
C16/C32 取上一版 context sweep 单轮值，仅作量级参考。

| 并发 | oneshot on（参考） | oneshot off（本轮） | 提升 | on 值来源 |
|---:|---:|---:|---:|---|
| 1 | 47.70 | 185.36 | ×3.89 | A/B on 组（5 轮） |
| 2 | 72.36 | 330.68 | ×4.57 | A/B on 组（5 轮） |
| 4 | — | 464.36 | — | — |
| 8 | 422.78 | 631.67 | ×1.49 | A/B on 组（5 轮） |
| 16 | 764.76 | 784.49 | ×1.03 | context-cs05（单轮） |
| 32 | 1240.03 | 1252.36 | ×1.01 | context-cs05（单轮） |

本轮 ctx=0 的 C1/C2/C8 与 A/B off 组五轮中位数（186.08 / 331.75 / 634.63）
在 1% 以内复现，说明 off 配置本身可重复。

## 分解：执行步速、每步产出与延迟

步速用 `server_steps_per_s`，接受长度用 `server_accept_len_effective`（均由 token
计数推导，非 GPU profiler 直测）。

| ctx | 并发 | 步速 steps/s | 有效接受长度 | 自适应草稿深度 | TTFT p50 (s) | TPOT p50 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 74.15 | 2.51 | 6.11 | 0.292 | 5.46 |
| 0 | 2 | 133.50 | 2.50 | 3.40 | 0.432 | 6.19 |
| 0 | 8 | 289.50 | 2.17 | 2.18 | 0.579 | 12.55 |
| 0 | 32 | 551.00 | 2.28 | 2.65 | 0.694 | 24.69 |
| 32K | 1 | 72.47 | 2.56 | 6.44 | 0.335 | 5.37 |
| 32K | 32 | 534.90 | 2.32 | 2.67 | 1.192 | 25.05 |
| 121856 | 1 | 71.07 | 2.69 | 6.42 | 0.435 | 5.16 |
| 121856 | 32 | 514.30 | 2.30 | 2.64 | 3.082 | 26.13 |

要点：四档上下文的接受长度在同并发下差异 ≤0.2 tokens，说明长上下文的轻微吞吐下滑
来自 KV 读取与调度，而非投机效率。TTFT 仍是上下文长度最直接的代价：C32 从 ctx=0 的
0.69 秒升到 121856 档的 3.08 秒，与上一版（0.75 → 3.00 秒）一致。

## 冷预填充

| 名义长度 | 实际输入 tokens | TTFT (s) | 输入 tokens / TTFT (tok/s) | 样本数 |
|---:|---:|---:|---:|---:|
| 8K | 8194 | 0.796 | 10292 | 29 |
| 32K | 32770 | 3.099 | 10574 | 10 |

与上一版（9547 / 10151 tok/s）一致，说明关闭 oneshot 不影响 prefill 路径
（prefill 不走小消息 oneshot all-reduce）。

## 判定

- 高并发未退化：C16/C32 在 ctx=0 与 121856 档都不低于关闭前；C32 仍是全表吞吐最高点。
- 长上下文未退化：0→121856 的衰减 ≤5.5%，与上一版同量级。
- 冷 prefill 未退化：8K/32K prefill 吞吐与上一版一致。
- 小并发大幅提升：C1 ×3.9、C2 ×4.6、C8 ×1.5。

因此把 `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE` 与
`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE` 置 0 写入 `compose.yaml`
并重启生效（见 [README](README.md) 的操作段）。

## 局限与未验证项

- 本轮为单次启动的五轮测量，未做多启动重复；执行路径的启动间差异不能排除。
- 视觉路径、thinking=true 的长链路质量、以及超过 32 并发的排队行为未测。
- 只测了 0/4K/32K/121856 四档；更大输入长度受 131072 总上限约束。
- `server_steps_per_s` 与接受长度由 token 计数推导，不是 GPU profiler 直接测量。
- 关闭 oneshot 后小消息改走 PYNCCL；本轮未做 PYNCCL 与其它 B12X 传输路径的对照，
  不能断定在所有负载下都是最优。

## 原始数据

`bench-oneshot-off-ctx-20261013/`：`decode-{1..5}.json`、`decode-4k-{1..5}.json`、
`decode-32k-{1..5}.json`、`decode-128k-{1..5}.json`、`prefill-{1..5}.json`、对应
`.log`、`samples.csv`、`summary.md`、`manifest.json`、`run.log`、`server-env.txt`
（GPU 与容器快照）、`extract.py`（中位数提取）。服务器副本位于
`/home/devv/ds41-flash-tp8/bench-oneshot-off-ctx-20261013/`。

复现：`oneshot_off_extract.py` 生成上文的中位数表；
`oneshot_ab.py` 生成 A/B 对照。测试前后 NVFP4 部署保持停止状态。
