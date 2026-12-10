#!/usr/bin/env python3
"""生成「上下文劣化趋势」双折线图 HTML（内联 SVG）。

图 1：prefill 速度劣化 —— 我方旧 GB10 五点阶梯 + 新 GB10 两点 + GPUwerk gpt-oss-120b 单点
图 2：decode 速度劣化  —— 我方新 GB10 四点 + SparkBench 三点

纵轴：相对各自基准点的百分比（同系列归一化）
数据点标注：真实 tok/s
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- 数据
# 我方旧 GB10：logging/gb10-qwen3.6-35b-a3b-vllm-tp1-pp1（单轮，C1，冷 prefill，max_tokens=1）
PREFILL_OLD = [
    (4096, 4170, 0.680, 6136),
    (8192, 8192, 1.397, 5863),
    (32768, 32300, 6.619, 4880),
    (131072, 128717, 47.955, 2684),
    (252928, 248225, 146.654, 1693),
]
# 我方新 GB10：logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1（full-20261206，5 轮中位数）
PREFILL_NEW = [(8192, 1.009, 8124), (32768, 4.844, 6764)]
# GPUwerk gpt-oss-120b：llama.cpp build 7941 / MXFP4，8,192-token prompt 单点
PREFILL_GPUWERK = [(8192, 2444)]

# 我方新 GB10 decode C1 合计 TPS（full 轮 5 轮中位数）
DECODE_MINE = [(4096, 99.47), (32768, 65.70), (131072, 31.62), (252928, 18.10)]
# SparkBench 2026-08-04：NVFP4 + MTP n3 + FP8 KV，vLLM eugr build 1ea84d74b
DECODE_SPARKBENCH = [(4096, 86.3), (51200, 78.8), (102400, 31.5)]


def ctx_label(n):
    """轴刻度用档位名，252928 显示为 256K（该档目标输入，输出预留后实采 248,225）。"""
    if n == 252928:
        return "256K"
    if n >= 1024:
        k = n / 1024
        return f"{k:.0f}K" if abs(k - round(k)) < 0.05 else f"{k:g}K"
    return str(n)


def series(points, base_ctx):
    """转成 [(x_tokens, pct, raw_tps)]，按 base_ctx 归一化。"""
    base = dict(points)[base_ctx]
    return [(c, tps / base * 100.0, tps) for c, tps in points]


# ---------------------------------------------------------------- SVG
W, H = 620, 400
PAD_L, PAD_R, PAD_T, PAD_B = 62, 26, 28, 62


LOG_XMIN = 2048  # 对数轴下界，给 4K 留左侧余量


def scale_x(n, xmin, xmax):
    """对数 X 轴：上下文跨 4K→256K 两个数量级，线性轴会把低点全挤在左侧。"""
    lo = LOG_XMIN
    hi = xmax
    return PAD_L + (math.log10(n) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * (
        W - PAD_L - PAD_R
    )


def scale_y(p, ymin, ymax):
    return H - PAD_B - (p - ymin) / (ymax - ymin) * (H - PAD_T - PAD_B)


def line_chart(title, subtitle, series_list, xmin, xmax, ymin, ymax,
               xticks, yticks, base_note, footnote):
    parts = []
    parts.append(f'<div class="chart-title">{title}</div>')
    parts.append(f'<div class="chart-sub">{subtitle}</div>')
    parts.append('<svg viewBox="0 0 %d %d" width="100%%" role="img">' % (W, H))

    # 网格 + Y 轴
    for yv in yticks:
        y = scale_y(yv, ymin, ymax)
        parts.append(f'<line x1="{PAD_L}" y1="{y:.1f}" x2="{W-PAD_R}" y2="{y:.1f}" class="grid"/>')
        parts.append(f'<text x="{PAD_L-8}" y="{y+4:.1f}" class="axis-y">{yv:g}%</text>')
    # X 轴
    parts.append(f'<line x1="{PAD_L}" y1="{H-PAD_B}" x2="{W-PAD_R}" y2="{H-PAD_B}" class="axis"/>')
    for xv in xticks:
        x = scale_x(xv, xmin, xmax)
        parts.append(f'<line x1="{x:.1f}" y1="{H-PAD_B}" x2="{x:.1f}" y2="{H-PAD_B+5}" class="axis"/>')
        parts.append(f'<text x="{x:.1f}" y="{H-PAD_B+20}" class="axis-x">{ctx_label(xv)}</text>')
    parts.append(f'<text x="{(PAD_L+W-PAD_R)/2:.1f}" y="{H-14}" class="axis-label">输入上下文长度</text>')
    parts.append(f'<text x="16" y="{(PAD_T+H-PAD_B)/2:.1f}" class="axis-label" '
                 f'transform="rotate(-90 16 {(PAD_T+H-PAD_B)/2:.1f})">相对基准点速度</text>')

    # 折线 + 点
    for s in series_list:
        pts = s["pts"]
        if len(pts) >= 2:
            d = " ".join(
                f"{'M' if i == 0 else 'L'}{scale_x(p[0], xmin, xmax):.1f},"
                f"{scale_y(p[1], ymin, ymax):.1f}"
                for i, p in enumerate(pts)
            )
            parts.append(f'<path d="{d}" class="line {s["cls"]}"/>')
        # 标签偏移：优先用系列显式给的 offsets[(dx, dy)]，否则默认上方
        offsets = s.get("offsets") or {}
        for i, (c, pct, raw) in enumerate(pts):
            x = scale_x(c, xmin, xmax)
            y = scale_y(pct, ymin, ymax)
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" class="dot {s["cls"]}"/>')
            dx, dy = offsets.get(c, (0.0, -12.0))
            anchor = "middle"
            if x + dx > W - PAD_R - 34:
                anchor = "end"
            parts.append(
                f'<text x="{x+dx:.1f}" y="{y+dy:.1f}" class="val {s["cls"]}" '
                f'text-anchor="{anchor}">{raw:,.0f}</text>'
            )
    parts.append('</svg>')

    # 图例
    parts.append('<div class="legend">')
    for s in series_list:
        parts.append(
            f'<span class="lg"><i class="sw {s["cls"]}"></i>{s["name"]}'
            f'<em>{s["legend_note"]}</em></span>'
        )
    parts.append('</div>')
    parts.append(f'<div class="base-note">{base_note}</div>')
    parts.append(f'<div class="footnote">{footnote}</div>')
    return "\n".join(parts)


# ---------------------------------------------------------------- 图 1
s_old = series([(c, t) for c, _, _, t in PREFILL_OLD], 4096)
s_new = series([(c, t) for c, _, t in PREFILL_NEW], 8192)
s_gw = series(PREFILL_GPUWERK, 8192)

chart1 = line_chart(
    "图 1 · prefill 速度随上下文的劣化",
    "纵轴 = 相对各自基准点的百分比 · 数据点标注真实 tok/s",
    [
        {"name": "我方旧 GB10", "cls": "c-mine", "pts": s_old,
         "legend_note": "单轮 · C1 · 5 点阶梯",
         "offsets": {4096: (0, -13), 8192: (-34, 22), 32768: (-30, 22),
                     131072: (0, -13), 252928: (-8, -13)}},
        {"name": "我方新 GB10", "cls": "c-new", "pts": s_new,
         "legend_note": "5 轮中位数 · 仅 8K/32K",
         "offsets": {8192: (30, -13), 32768: (30, 24)}},
        {"name": "GPUwerk gpt-oss-120b", "cls": "c-gw", "pts": s_gw,
         "legend_note": "单点 · 8,192 prompt",
         "offsets": {8192: (34, 24)}},
    ],
    xmin=2048, xmax=262144, ymin=0, ymax=110,
    xticks=[4096, 8192, 16384, 32768, 65536, 131072, 252928],
    yticks=[0, 25, 50, 75, 100],
    base_note="归一化基准：旧 GB10 以 <b>4K = 100%</b>；新 GB10 与 GPUwerk 以 <b>8K = 100%</b>。"
              "两条我方曲线在 8K→32K 区间的衰减率几乎相同（<b>83.2%</b> vs <b>83.3%</b>）。",
    footnote="GPUwerk 的 2,444 tok/s 是 <b>llama.cpp + MXFP4 + gpt-oss-120b</b> 的单点，"
             "模型与引擎都与我方不同，<b>不能连成趋势线</b>，仅作绝对值参照。"
             "旧 GB10 记录的 128K / 256K 档单次耗时超过 30 s 窗口，实采 1 样本。",
)

# ---------------------------------------------------------------- 图 2
s_dec_mine = series(DECODE_MINE, 4096)
s_dec_sb = series(DECODE_SPARKBENCH, 4096)

chart2 = line_chart(
    "图 2 · decode 速度随上下文的劣化",
    "纵轴 = 相对各自 4K 档的百分比 · 数据点标注真实 tok/s",
    [
        {"name": "我方新 GB10（C1）", "cls": "c-mine", "pts": s_dec_mine,
         "legend_note": "5 轮中位数 · 30 s 稳态",
         "offsets": {4096: (-26, 22), 32768: (-26, 22), 131072: (0, -13),
                     252928: (-8, -13)}},
        {"name": "SparkBench 2026-08-04", "cls": "c-sb", "pts": s_dec_sb,
         "legend_note": "MTP n3 · eugr build",
         "offsets": {4096: (26, -13), 51200: (26, -13), 102400: (0, 26)}},
    ],
    xmin=2048, xmax=262144, ymin=0, ymax=110,
    xticks=[4096, 8192, 16384, 32768, 65536, 131072, 252928],
    yticks=[0, 25, 50, 75, 100],
    base_note="归一化基准：两条曲线都以 <b>4K = 100%</b>。"
              "我方 4K→128K 掉 <b>68.2%</b>，SparkBench 4k→100k 掉 <b>63.5%</b> —— 量级接近。"
              "但 50k 前差异明显：我方 32K 已掉 <b>34.0%</b>，SparkBench 50k 只掉 <b>8.7%</b>。",
    footnote="SparkBench 未公布并发数、输出长度与统计窗口，<b>口径不完整</b>；"
             "我方为 30 s 稳态窗口、输出至 8,192（实测 3,593–3,986）。"
             "SparkBench 的 50k → 100k 出现断崖（91.3% → 36.5%），我方曲线更接近线性。",
)

# ---------------------------------------------------------------- 页面
html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Qwen3.6-35B-A3B · 上下文劣化趋势</title>
<style>
  :root {{
    --paper: #faf8f4; --card: #ffffff; --ink: #1f2430; --muted: #6b7280;
    --line: #e5e0d8; --grid: #ece7df;
    --mine: #3d6ea5; --new: #5a8f6b; --gw: #b4533c; --sb: #a67c2e;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 28px 26px 30px; background: var(--paper); color: var(--ink);
    font-family: "Noto Sans CJK SC", "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
    font-variant-numeric: tabular-nums;
  }}
  #poster {{ width: 672px; margin: 0 auto; }}
  .eyebrow {{ font-size: 12px; letter-spacing: .08em; color: var(--muted); margin-bottom: 8px; }}
  h1 {{ font-size: 25px; line-height: 1.28; margin: 0 0 8px; font-weight: 700; }}
  .sub {{ font-size: 13px; line-height: 1.6; color: var(--muted); margin-bottom: 20px; }}
  .sub b {{ color: var(--ink); }}
  .card {{
    background: var(--card); border: 1px solid var(--line); border-radius: 10px;
    padding: 20px 22px 18px; margin-bottom: 18px;
  }}
  .chart-title {{ font-size: 17px; font-weight: 700; margin-bottom: 4px; }}
  .chart-sub {{ font-size: 12px; color: var(--muted); margin-bottom: 10px; }}
  .grid {{ stroke: var(--grid); stroke-width: 1; }}
  .axis {{ stroke: #b9b2a6; stroke-width: 1.2; }}
  .axis-y {{ font-size: 11px; fill: var(--muted); text-anchor: end; }}
  .axis-x {{ font-size: 11px; fill: var(--muted); text-anchor: middle; }}
  .axis-label {{ font-size: 11.5px; fill: var(--muted); text-anchor: middle; }}
  .line {{ fill: none; stroke-width: 2.4; stroke-linejoin: round; stroke-linecap: round; }}
  .dot {{ stroke: #fff; stroke-width: 1.6; }}
  .val {{ font-size: 11.5px; font-weight: 700; }}
  .c-mine {{ stroke: var(--mine); }} .dot.c-mine {{ fill: var(--mine); }}
  .val.c-mine {{ fill: var(--mine); stroke: none; }}
  .c-new {{ stroke: var(--new); }} .dot.c-new {{ fill: var(--new); }}
  .val.c-new {{ fill: var(--new); stroke: none; }}
  .c-gw {{ stroke: var(--gw); }} .dot.c-gw {{ fill: var(--gw); }}
  .val.c-gw {{ fill: var(--gw); stroke: none; }}
  .c-sb {{ stroke: var(--sb); }} .dot.c-sb {{ fill: var(--sb); }}
  .val.c-sb {{ fill: var(--sb); stroke: none; }}
  .legend {{ margin-top: 10px; display: flex; flex-direction: column; gap: 5px; }}
  .lg {{ font-size: 12.5px; display: flex; align-items: center; gap: 7px; }}
  .lg em {{ font-style: normal; color: var(--muted); font-size: 11.5px; }}
  .sw {{ width: 16px; height: 3px; border-radius: 2px; display: inline-block; flex: none; }}
  .sw.c-mine {{ background: var(--mine); }} .sw.c-new {{ background: var(--new); }}
  .sw.c-gw {{ background: var(--gw); }} .sw.c-sb {{ background: var(--sb); }}
  .base-note {{
    margin-top: 12px; font-size: 12.5px; line-height: 1.65; color: var(--ink);
    background: #f5f1e9; border-radius: 6px; padding: 10px 12px;
  }}
  .base-note b {{ font-weight: 700; }}
  .footnote {{ margin-top: 10px; font-size: 11.5px; line-height: 1.65; color: var(--muted); }}
  .footnote b {{ color: #8a5a2b; font-weight: 700; }}
  .src {{ font-size: 11px; line-height: 1.7; color: var(--muted); }}
  .src b {{ color: var(--ink); }}
</style>
</head>
<body>
<div id="poster">
  <div class="eyebrow">Qwen3.6-35B-A3B-NVFP4 · 上下文劣化趋势 · 2026-12-08</div>
  <h1>长上下文是否造成速度迅速劣化？<br>我方实测 vs 公开数据</h1>
  <div class="sub">
    prefill 与 decode 分开看：<b>prefill 掉 72.4%（算力 / O(N²) 瓶颈）</b>，
    <b>decode 掉 68.2–81.8%（KV 访存瓶颈）</b>。
    公开数据里只有 SparkBench 有多点 decode 阶梯，趋势方向与我方一致。
  </div>

  <div class="card">{chart1}</div>
  <div class="card">{chart2}</div>

  <div class="src">
    <b>我方旧 GB10</b>：<code>logging/gb10-qwen3.6-35b-a3b-vllm-tp1-pp1</code>（单轮，C1，冷 prefill，<code>max_tokens=1</code>，零前缀缓存命中）。
    实采输入 4,170 / 8,192 / 32,300 / 128,717 / 248,225 tokens。<br>
    <b>我方新 GB10</b>：<code>logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1</code>（full-20261206 五轮中位数，MTP-3，前缀缓存关闭，槽位 64）。
    prefill 为 client 口径；decode 为 C1 合计 TPS，30 s 稳态窗口，输出至 8,192（实测 3,593–3,986）。<br>
    <b>SparkBench 2026-08-04</b>：Qwen3.6-35B-A3B NVFP4 + MTP n3 + FP8 KV，vLLM eugr build 1ea84d74b；
    经 GPUwerk 长上下文指南转引。<b>并发数、输出长度、统计窗口均未公布。</b><br>
    <b>GPUwerk gpt-oss-120b</b>：llama.cpp build 7941 / MXFP4，8,192-token prompt，2,444 tok/s；
    <b>模型与引擎均与我方不同，仅单点。</b><br>
    <b>口径提示</b>：各系列按各自基准点归一化，百分比只表示<b>系列内部的衰减形状</b>，
    跨系列的绝对速度不可直读。
  </div>
</div>
</body>
</html>
"""

dest = os.path.join(HERE, "context-degradation.html")
with open(dest, "w", encoding="utf-8") as fh:
    fh.write(html)
print("written", dest)
