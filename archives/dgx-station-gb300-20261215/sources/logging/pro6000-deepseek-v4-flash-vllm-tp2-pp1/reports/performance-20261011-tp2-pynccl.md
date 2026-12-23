# TP2 + PYNCCL 对照 与 连贯性冒烟测试

日期：2026-10-11。目标机 `pindev@10.10.80.30`（aiserver03），API 端口 48000。
回答两个问题：**(1) TP2 换成 PYNCCL 会不会更快？(2) 加一个 smoke 测试确认输出没崩。**

归档说明：B12X 同配置复测归入 [v2](../v2/README.md)，`off` 失败尝试归入
[v8](../v8/README.md)，PYNCCL `band0` 归入 [v9](../v9/README.md)。
按未四舍五入的原始 C1 中位数计算，差异为 -11.6%；下文的 -11.5% 保留原报告取数写法。

## 结论

1. **TP2 + PYNCCL 不会更快，反而略慢**。同一批 GPU、同一时段、同一脚本的五轮对照：
   **C1 中位数 174.1（B12X 196.8，−11.5%）**、**C8 中位数 586.6（B12X 601.7，−2.5%）**，
   32K 冷预填持平（9,254 vs 9,273）。
2. 这和 TP4 的结论**方向相反**：TP4 关掉 B12X 后 C1 从 71–77 回到 211.4。原因在 B12X
   代码里 —— **world size 2 有一条 remote-push 专用快车道（可放宽到 512 KB），world size 4
   没有**，所以 B12X 在 ws2 上比 PYNCCL 略快、在 ws4 上比 PYNCCL 慢一个数量级。
   **部署建议：ws2 保持 B12X 默认；ws4（本机 TP4）才把 TP 组交给 PYNCCL。**
3. **Smoke 测试已加入**：`../scripts/smoke.py` 三个用例（法国首都、17×23、水沸点），
   在 B12X、PYNCCL 两种配置上都 3/3 PASS；并已接进 `sweep.sh` 作为闸门 ——
   冒烟不过就直接退出，不产出 benchmark 结果（已实测：坏端点下 `sweep.sh` 退出码 1，
   结果目录里只有 `smoke.log`）。

## 口径

- 镜像仍是 `ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5d…c397c77522`，
  vLLM `0.1.dev21691+g622912b9b`，NCCL 2.31.2，模型 `/data2/DeepSeek-V4-Flash-0731`。
- 两次配置除以下三处外完全相同：容器名、`/cache` 卷、以及 two B12X 带宽环境变量。
  两次上报 KV cache 都是 **1,288,411 tokens**，说明显存/参数没有漂移。
- TP2 **不能**用 `VLLM_ENABLE_PCIE_ALLREDUCE=0` 做对照（会落到旧版 custom allreduce，
  在当前硬件上崩溃 `custom_all_reduce.cuh:164 'invalid argument'`）。改用
  `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0KB` +
  `VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0KB`（普通 + fused 是两条独立带宽，
  只压一条无效）。启动日志确认 `one-shot max=0, fused max=0`，即 TP allreduce 全走 PYNCCL。
- benchmark v0.7.9，temperature=1、top_p=1、respect EOS、max_tokens 8192，
  `--concurrency 1,8`、预热 15s、测 30s，各配置 5 轮；TTFT/预填含工作机到目标机的网络。

## 稳态输出（同批次五轮）

| TP2 后端 | C1 五轮样本 | C1 中位数 | C1 均值 | C1 steps/s | C8 样本 | C8 中位数 | C8 均值 | C8 steps/s |
|---|---|---:|---:|---:|---|---:|---:|---:|
| B12X（默认，one-shot 64KB / fused 84KB） | 175.9, 181.4, 196.8, 197.5, 200.2 | **196.8** | 190.4 | 66.95 | 592.9, 595.4, 608.0, 609.2 | **601.7** | 601.4 | 225.69 |
| PYNCCL（band0） | 152.9, 157.1, 174.1, 174.6, 176.9 | 174.1 | 167.1 | 61.76 | 571.3, 577.7, 586.6, 594.9, 607.6 | 586.6 | 587.6 | 221.35 |

- C1 差距主要来自 **step 速率**（66.95 → 61.76，−7.8%），接受长度只有小幅差别
  （2.95 → 2.81）。这与"固定延迟只在低批量暴露"的集合通信特征一致。
- C8 差距小且样本区间有重叠（571–608 vs 593–609），所以 C8 只能说是"略低"，C1 的
  −12% 才是明确信号。
- 本表对 PYNCCL 的 C2/C4 采用首轮扫描样本：C2 233.5、C4 389.6
  （B12X 259.8 / 387.1）。归档核对发现 `decode-run2.json` 还测过
  C2 271.9 / C4 392.4；两次原始读数均见 [v9 说明](../v9/README.md)，
  C1/C8 的五轮中位数不受影响。
- B12X 五轮里有一轮 C8 被脚本判为 `capacity_limited + warmup_timed_out`（输出 602.4，
  数值与其它轮一致），按协议剔除后 C8 有效 4 轮；PYNCCL 五轮全干净。

## 冷预填（同批次）

| 后端 | 32K 样本 | 说明 |
|---|---|---|
| B12X | 9,366 / 9,228 / 9,224 tok/s | TTFT 约 3.50–3.55 s，各 n=8 |
| PYNCCL | 9,254 tok/s | TTFT 3.54 s，n=8 |

预填持平（相差 ~1%）。注意：**这台机的预填会随时间漂移** —— 同配置 TP2 B12X 上午是
11,075–11,131 tok/s，本批次只有 ~9.3k；同批 TP4-numa1 也从 8,204 掉到 6,867。
漂移期间 GPU 满频（2422/2430 MHz）、无 throttle、宿主 CPU 98% 空闲、网络 RTT 0.55–3.4 ms，
暂未定位；同期 decode 无变化。**因此跨时段的预填数字不能直接比。**

## 为什么 ws2 与 ws4 相反（代码证据）

`b12x/comm/pcie/pcie_oneshot.py` 的 `should_route_plain_allreduce`：

```python
if self.world_size == 2:
    remote_push = (graph_capture and ... and rows <= TP2_PLAIN_REMOTE_PUSH_AUTO_MAX_ROWS)
    return remote_push or inp_bytes <= generic_max_bytes      # ws2: 捕获期可放宽到 512 KB
return inp_bytes <= generic_max_bytes                         # ws4: 严格按 64 KB 带宽
```

`TP2_PLAIN_REMOTE_PUSH_AUTO_MAX_ROWS = 64` 行 × 4096 × 2 B = 512 KB，默认开启
（`B12X_PCIE_TP2_PLAIN_REMOTE_PUSH=1`）。所以 TP2 的 C1 小消息（49–64 KB）走的是 B12X
remote-push，比 PYNCCL 略快；TP4 没有这条通道，同样的尺寸落到 B12X oneshot，慢一个数量级。

## Smoke 测试

```bash
python3 ../scripts/smoke.py --host http://10.10.80.30:48000
# [smoke] capital:    finish=stop expect_hit='巴黎' content='巴黎'
# [smoke] arithmetic: finish=stop expect_hit='391'  content='391'
# [smoke] instruction:finish=stop expect_hit='100'  content='水在标准大气压下的沸点是100摄氏度。'
# [smoke] RESULT: PASS (3/3 cases)
```

检查项：非空输出、期望事实命中、`usage.completion_tokens` 有上报、无重复循环
（24 字符窗口重复 ≥4 次判为 loop）。`sweep.sh` 默认把它作为前置闸门。

## 原始数据与复现

- `../v9/experiments/band0/`：PYNCCL（band0）—— `decode.json`（C1/2/4/8 + 32K 预填）、
  `decode-run2..5.json`（C1/C8 复测）、`smoke.log`。
- `../v2/experiments/b12x-rerun/`：B12X 同批次 —— `decode-run1..5.json`、`prefill*.json`。
- `../scripts/deploy-tp-mode.sh`：`ALLREDUCE_MODE=default|off|band0` 的通用启动脚本。
- `../scripts/smoke.py`、`../scripts/sweep.sh`、`tp-sweep.md`（完整对比与踩坑记录）。

现状：48000 = TP2/B12X（原配置，已恢复）；48001 = TP4/B12X on `3,4,5,6`；
band0 容器已 `docker stop` 保留，可 `docker start` 复用热缓存。所有 `ds4-*` 容器未删除。
