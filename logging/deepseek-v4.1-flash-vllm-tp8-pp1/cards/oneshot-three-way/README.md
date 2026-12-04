# 三方对比卡片：满血版优化前 / 优化后 / NVFP4 优化后

8 × RTX PRO 5000 72GB、TP8，同一台机器上的三组配置实测。深蓝竖版 1152×2048，
数字、坐标与比例都由 `data.json` 生成，便于复核。

## 文件

- `three-way-comparison.png` — 最终卡片，1152×2048
- `three-way-comparison@2x.png` — 2× 高清版，2304×4096
- `three-way-comparison.html` — 浏览器实际渲染并导出 PNG 的 HTML
- `card.html` — 带 `__DATA_JSON__` 占位符的模板
- `build.py` — 把 `data.json` 注入模板生成 `three-way-comparison.html`
- `data.json` — 卡片数据（下方来源）

重新生成：

```bash
python3 build.py
python3 /home/dev/.codex/skills/html-performance-card/scripts/export_png.py \
  "$(pwd)/three-way-comparison.html" "$(pwd)/three-way-comparison.png" \
  --width 1152 --height 2048 --selector '#poster' --browser /snap/bin/chromium --mobile-check
```

## 数值来源

单位均为合计输出 tok/s，每格为稳态窗口中位数。

| 配置 | 画面标签 | 来源 | 采样 |
|---|---|---|---|
| 满血·优化前 | 橙 | [performance-adaptive-cost-scale-20261010.md](../../ds41-flash-pro5000-tp8/performance-adaptive-cost-scale-20261010.md)（cost-scale 0.5、oneshot on） | 单次启动，每并发 2 × 30 s 窗口 |
| 满血·优化后 | 蓝 | [performance-oneshot-off-tp8-20261013.md](../../ds41-flash-pro5000-tp8/performance-oneshot-off-tp8-20261013.md)（oneshot off） | 5 × 30 s 窗口中位数 |
| NVFP4·优化后 | 绿 | [performance-oneshot-off-20261013.md](../../../ds41-flash-nvfp4-pro5000-tp8/reports/performance-oneshot-off-20261013.md)（NVFP4 + overlay、oneshot off） | 5 × 30 s 窗口中位数 |

| 并发 | 满血·优化前 | 满血·优化后 | NVFP4·优化后 |
|---:|---:|---:|---:|
| 1 | 47.90 | 185.36 | 203.04 |
| 2 | 61.30 | 330.68 | 343.04 |
| 4 | 311.20 | 464.36 | 471.90 |
| 8 | 414.15 | 631.67 | 644.93 |
| 16 | 765.60 | 784.49 | 799.09 |
| 32 | 1253.35 | 1252.36 | 1260.11 |

共享逻辑 KV 容量：满血版 5,244,362、NVFP4 7,450,435 tokens。冷 prefill（输入 tokens / TTFT）：
满血版 8K/32K = 10292/10574，NVFP4 = 10447/10884；优化前的 9719/9992 取自同一 cost-scale 0.5 单次启动。

## 口径与边界

- 三组非同时 A/B：优化前为 2026-10-10 单次启动，另两组为 2026-10-14 UTC 各五轮。
- 冷 prefill 不经过 oneshot 小消息路径，其差异视为轮次波动，不归因于 oneshot 改动。
- 共享 runner 把 NVFP4 的 3 个单元格标为 `capacity_limited`（某轮瞬时排队）；其 TPS 与其余轮一致，卡片按五轮中位数采纳。
- 每卡吞吐可由总吞吐除以 8 得到，不代表单请求速度；吞吐含推测解码接受长度影响。
