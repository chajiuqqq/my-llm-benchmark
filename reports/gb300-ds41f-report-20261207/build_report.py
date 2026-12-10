#!/usr/bin/env python3
"""GB300 单卡 DeepSeek-V4.1-Flash-NVFP4 性能报告图（HTML + 内联 SVG）。

所有数值从原始记录现场计算或直接引用日志原文，不手填：
  logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/full-20261205/
  logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/
"""

import csv
import glob
import html
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
REC = ROOT / "logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300"
FULL = REC / "full-20261205"
DSPARK = REC / "dspark-20261207"

WIDTH = 1152
CONTENT = WIDTH - 96
BLUE, GREEN, ORANGE, PURPLE, RED = "#36a6ff", "#53dda4", "#ff943c", "#c084fc", "#ff6b6b"
MUTED, WHITE, GRID = "#a4b9ce", "#f4f8fd", "#35516a"
FONT_NUM = "Noto Sans Display, Noto Sans CJK SC"


def esc(text):
    return html.escape(str(text), quote=True)


def med(values):
    values = [float(v) for v in values if v not in ("", None)]
    return statistics.median(values) if values else None


def group_samples(path, label=None):
    grouped = {}
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            if label is not None and row["label"] != label:
                continue
            grouped.setdefault(int(row["concurrency"]), []).append(row)
    return grouped


def cell(grouped, concurrency, key):
    rows = grouped.get(concurrency)
    if not rows or any(row["status"] != "ok" for row in rows):
        return None
    return med([row[key] for row in rows])


def prefill(pattern, tokens):
    tps, ttft = [], []
    for name in sorted(glob.glob(str(pattern))):
        block = json.load(open(name))["prefill"][str(tokens)]
        tps.append(block["tok_per_sec"])
        ttft.append(block["ttft_seconds"])
    return {"tps": round(med(tps)), "ttft": round(med(ttft), 3),
            "min": round(min(tps)), "max": round(max(tps)), "n": len(tps)}


# ---------------------------------------------------------------- 原始数据
CONTEXTS = ["0", "4k", "32k", "128k", "256k"]
LEVELS = [1, 2, 4, 8, 16, 24]
full_by_ctx = {ctx: group_samples(FULL / "results/samples.csv", ctx) for ctx in CONTEXTS}
ctx0 = full_by_ctx["0"]

tps_ctx0 = [round(cell(ctx0, c, "aggregate_tps"), 2) for c in LEVELS]
per_user_ctx0 = [round(cell(ctx0, c, "per_user_tps"), 2) for c in LEVELS]

tps_table = {ctx: [round(cell(full_by_ctx[ctx], c, "aggregate_tps"), 2) for c in LEVELS]
             for ctx in CONTEXTS}
ttft_table = {ctx: [round(cell(full_by_ctx[ctx], c, "ttft_p50_ms") / 1000, 3) for c in LEVELS]
              for ctx in CONTEXTS}
delta_256k = [round((tps_table["256k"][i] / tps_table["0"][i] - 1) * 100, 2)
              for i in range(len(LEVELS))]

SPEC_LEVELS = [1, 8, 24]
spec_series, spec_steps, spec_acc = {}, {}, {}
for name, path in [("baseline", FULL / "results/samples.csv"),
                   ("MTP 2", DSPARK / "results-mtp2/samples.csv"),
                   ("MTP 4", DSPARK / "results-mtp4/samples.csv"),
                   ("MTP 6", DSPARK / "results-mtp6/samples.csv")]:
    grouped = group_samples(path, "0")
    spec_series[name] = [round(cell(grouped, c, "aggregate_tps"), 2) for c in SPEC_LEVELS]
    spec_steps[name] = [round(cell(grouped, c, "steps_per_s"), 2) for c in SPEC_LEVELS]
    spec_acc[name] = [round(cell(grouped, c, "accepted_length"), 3) for c in SPEC_LEVELS]

spec_delta = {
    name: [round((spec_series[name][i] / spec_series["baseline"][i] - 1) * 100, 1)
           for i in range(len(SPEC_LEVELS))]
    for name in ("MTP 2", "MTP 4", "MTP 6")
}

pf_8k = prefill(FULL / "results/prefill-*.json", 8192)
pf_32k = prefill(FULL / "results/prefill-*.json", 32768)
spec_pf = {name: prefill(DSPARK / ("results-" + name.lower().replace(" ", "")) / "prefill-*.json", 8192)
           for name in ("MTP 2", "MTP 4", "MTP 6")}

# 日志原文数值（evidence/server.log）
MODEL_LOAD_GIB = 152.37
CONSUMED_GIB = 164.27
NON_TORCH_GIB = round(CONSUMED_GIB - MODEL_LOAD_GIB, 2)
ACTIVATION_GIB = 2.59
CUDA_GRAPH_GIB = 0.64
KV_GIB = 75.15
DEVICE_GIB = 249.5
KV_TOKENS = 34064260
KV_MAX_CONC = 32.49
UVA_OFFLOAD_GIB = 143.44
CPU_OFFLOAD_ARG = 140
ENGRAM_EACH_GIB = 48.64
ENGRAM_ROWS = [384006168, 384016682]
WEIGHTS_DISK_GIB = 399.52
INIT_ENGINE_S = 157.15
LOAD_WEIGHTS_S = 674.42
MODEL_LOAD_S = 735.72
SMI_TOTAL_MIB = 256703

spec_kv = {"MTP 2": (31146007, 68.46), "MTP 4": (31246461, 73.65), "MTP 6": (29449238, 71.21)}

smi_points = [
    ("测试前（腾退后 / 服务启动前）", "2026-12-05T11:38:13+08:00", 2205),
    ("服务就绪后", "2026-12-05T14:17:07+08:00", 250219),
    ("测试进行中（基准结束后）", "2026-12-05T16:17:28+08:00", 252719),
    ("测试结束且容器清理后", "2026-12-05T16:23:09+08:00", 17009),
]

mem_total_gib = round(MODEL_LOAD_GIB + NON_TORCH_GIB + ACTIVATION_GIB + CUDA_GRAPH_GIB + KV_GIB, 2)
bytes_per_token = round(KV_GIB * 1024 ** 3 / KV_TOKENS)
weight_parts = [
    ("显存常驻权重", MODEL_LOAD_GIB, BLUE),
    ("UVA offload（主机）", UVA_OFFLOAD_GIB, ORANGE),
    ("Engram pinned 主机内存", round(ENGRAM_EACH_GIB * 2, 2), GREEN),
]
weight_sum = round(sum(part[1] for part in weight_parts), 2)
weight_rest = round(WEIGHTS_DISK_GIB - weight_sum, 2)

data = {
    "tps_ctx0": tps_ctx0, "per_user_ctx0": per_user_ctx0, "levels": LEVELS,
    "contexts": CONTEXTS, "tps_table": tps_table, "ttft_table": ttft_table,
    "delta_256k": delta_256k, "spec_levels": SPEC_LEVELS, "spec_series": spec_series,
    "spec_steps": spec_steps, "spec_acc": spec_acc, "spec_delta": spec_delta,
    "spec_kv": spec_kv, "pf_8k": pf_8k, "pf_32k": pf_32k, "spec_pf": spec_pf,
    "mem": {"model_load": MODEL_LOAD_GIB, "non_torch": NON_TORCH_GIB,
            "activation": ACTIVATION_GIB, "cuda_graph": CUDA_GRAPH_GIB,
            "kv": KV_GIB, "total": mem_total_gib, "device": DEVICE_GIB},
    "kv": {"tokens": KV_TOKENS, "gib": KV_GIB, "bytes_per_token": bytes_per_token,
           "max_conc": KV_MAX_CONC},
    "uva": {"offload": UVA_OFFLOAD_GIB, "arg": CPU_OFFLOAD_ARG,
            "engram_each": ENGRAM_EACH_GIB, "rows": ENGRAM_ROWS,
            "disk": WEIGHTS_DISK_GIB, "sum": weight_sum, "rest": weight_rest},
    "smi": smi_points, "smi_total_mib": SMI_TOTAL_MIB,
    "timing": {"init_engine": INIT_ENGINE_S, "load_weights": LOAD_WEIGHTS_S,
               "model_load": MODEL_LOAD_S},
}
(OUT / "report-data.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- SVG 构件
def nice_step(vmax, ticks):
    raw = vmax / ticks
    magnitude = 10 ** (len(str(int(raw))) - 1)
    for mult in (1, 2, 2.5, 5, 10):
        step = magnitude * mult
        if step * ticks >= vmax:
            return step
    return magnitude * 10


def vbars(series, cats, colors, height, ticks=4):
    left, right, top, bottom = 76, CONTENT, 30, height - 44
    plot = bottom - top
    values = [v for row in series for v in row if v is not None]
    vmax = max(values)
    step = nice_step(vmax, ticks)
    axis_max = step * ticks
    out = ['<svg viewBox="0 0 %d %d" width="100%%" height="%d">' % (CONTENT, height, height)]
    for tick in range(ticks + 1):
        value = step * tick
        y = bottom - value / axis_max * plot
        stroke = "#7896ad" if tick == 0 else GRID
        width = "1.5" if tick == 0 else "1"
        dash = "" if tick == 0 else ' stroke-dasharray="5 6"'
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="%s"%s/>'
                   % (left, y, right, y, stroke, width, dash))
        out.append('<text x="%d" y="%.1f" fill="%s" text-anchor="end" font-size="19" '
                   'font-family="%s">%g</text>' % (left - 12, y + 7, MUTED, FONT_NUM, value))
    group = (right - left) / len(cats)
    cluster = min(210, group * 0.74)
    if len(series) >= 4:
        cluster = group * 0.88
    gap = 8
    bar = (cluster - gap * (len(series) - 1)) / len(series)
    value_font = 21 if bar >= 76 else 16
    for index, cat in enumerate(cats):
        center = left + group * (index + 0.5)
        for sindex, row in enumerate(series):
            value = row[index]
            x = center - cluster / 2 + sindex * (bar + gap)
            if value is None:
                out.append('<text x="%.1f" y="%d" fill="#8ca5ba" text-anchor="middle" '
                           'font-size="17" font-weight="700" font-family="%s">未测</text>'
                           % (x + bar / 2, bottom - 10, FONT_NUM))
                continue
            bar_h = value / axis_max * plot
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="%s"/>'
                       % (x, bottom - bar_h, bar, bar_h, colors[sindex]))
            out.append('<text x="%.1f" y="%.1f" fill="%s" text-anchor="middle" font-size="%d" '
                       'font-weight="700" font-family="%s">%.2f</text>'
                       % (x + bar / 2, bottom - bar_h - 10, WHITE, value_font, FONT_NUM, value))
        out.append('<text x="%.1f" y="%d" fill="#c4d9e8" text-anchor="middle" font-size="22" '
                   'font-weight="600" font-family="%s">C%s</text>'
                   % (center, bottom + 32, FONT_NUM, cat))
    out.append("</svg>")
    return "".join(out)


def legend(names, colors, note=""):
    items = "".join('<span><i style="background:%s"></i>%s</span>' % (color, esc(name))
                    for name, color in zip(names, colors))
    return '<div class="legend"><span class="window">%s</span>%s</div>' % (esc(note), items)


def hbars(rows, vmax, height, unit="GiB", fmt="{:.2f}"):
    left, right = 330, CONTENT - 170
    row_h = height / len(rows)
    out = ['<svg viewBox="0 0 %d %d" width="100%%" height="%d">' % (CONTENT, height, height)]
    for index, (label, value, color, extra) in enumerate(rows):
        mid = index * row_h + row_h / 2
        width = max(2, value / vmax * (right - left))
        out.append('<text x="%d" y="%.1f" fill="%s" text-anchor="end" font-size="20" '
                   'font-family="%s">%s</text>' % (left - 14, mid + 7, WHITE, FONT_NUM, esc(label)))
        out.append('<rect x="%d" y="%.1f" width="%d" height="22" rx="4" fill="#24384a"/>'
                   % (left, mid - 11, right - left))
        out.append('<rect x="%d" y="%.1f" width="%.1f" height="22" rx="4" fill="%s"/>'
                   % (left, mid - 11, width, color))
        out.append('<text x="%d" y="%.1f" fill="%s" font-size="22" font-weight="700" '
                   'font-family="%s">%s %s</text>'
                   % (right + 14, mid + 8, WHITE, FONT_NUM, fmt.format(value), unit))
        if extra:
            out.append('<text x="%d" y="%.1f" fill="%s" font-size="16" font-family="%s">%s</text>'
                       % (left, mid + 30, MUTED, FONT_NUM, esc(extra)))
    out.append("</svg>")
    return "".join(out)


def stacked(segments, total, height=74, unit="GiB"):
    out = ['<svg viewBox="0 0 %d %d" width="100%%" height="%d">' % (CONTENT, height, height)]
    x = 0.0
    for label, value, color in segments:
        width = value / total * CONTENT
        out.append('<rect x="%.1f" y="10" width="%.1f" height="34" fill="%s"/>' % (x, width, color))
        if width > 78:
            out.append('<text x="%.1f" y="34" fill="#06111d" text-anchor="middle" font-size="19" '
                       'font-weight="800" font-family="%s">%.2f</text>'
                       % (x + width / 2, FONT_NUM, value))
        x += width
    out.append('<rect x="0" y="10" width="%d" height="34" rx="4" fill="none" stroke="#7896ad" '
               'stroke-width="1"/>' % CONTENT)
    out.append('<text x="0" y="%d" fill="%s" font-size="17" font-family="%s">0</text>'
               % (height - 8, MUTED, FONT_NUM))
    out.append('<text x="%d" y="%d" fill="%s" text-anchor="end" font-size="17" font-family="%s">'
               '%.2f %s</text>' % (CONTENT, height - 8, MUTED, FONT_NUM, total, unit))
    out.append("</svg>")
    return "".join(out)


def chips(segments):
    return "".join(
        '<div class="chip"><i style="background:%s"></i>'
        '<span class="chip-name">%s</span>'
        '<span class="chip-value">%.2f GiB</span></div>' % (color, esc(label), value)
        for label, value, color in segments)


def table(headers, rows):
    head = "".join('<th class="%s">%s</th>' % ("left" if i == 0 else "right", esc(h))
                   for i, h in enumerate(headers))
    body = "".join(
        "<tr>" + "".join('<td class="%s">%s</td>' % ("left" if i == 0 else "right", esc(v))
                         for i, v in enumerate(row)) + "</tr>"
        for row in rows)
    return "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (head, body)


# ---------------------------------------------------------------- 组装
mem_segments = [
    ("权重（Model loading）", MODEL_LOAD_GIB, BLUE),
    ("non-torch（推算）", NON_TORCH_GIB, PURPLE),
    ("峰值激活", ACTIVATION_GIB, ORANGE),
    ("CUDA Graph", CUDA_GRAPH_GIB, RED),
    ("KV cache", KV_GIB, GREEN),
]

weight_segments = weight_parts + [("差额（未逐项核对）", weight_rest, "#5c7186")]

smi_rows = [(label, round(used / 1024, 2), color, "%d MiB · %s" % (used, stamp))
            for (label, stamp, used), color in zip(smi_points,
                                                   ["#5c7186", BLUE, ORANGE, "#5c7186"])]

spec_names = ["baseline", "MTP 2", "MTP 4", "MTP 6"]
spec_colors = [BLUE, GREEN, ORANGE, PURPLE]

spec_table_rows = []
for name in spec_names:
    label = "baseline（无推测）" if name == "baseline" else name
    delta = "—" if name == "baseline" else " / ".join("%+.1f%%" % v for v in spec_delta[name])
    steps = "—" if name == "baseline" else " / ".join("%.2f" % v for v in spec_steps[name])
    acc = "—" if name == "baseline" else " / ".join("%.3f" % v for v in spec_acc[name])
    spec_table_rows.append([
        label,
        " / ".join("%.2f" % v for v in spec_series[name]),
        steps,
        acc,
        delta,
    ])

overview = [
    ("显卡 / 显存", "1 × GB300", "256703 MiB · 无 NVLink"),
    ("权重", "NVFP4 399.52 GiB", "48 个 safetensors · MXFP4 Engram"),
    ("并行", "TP1 / PP1 / DP1", "vLLM 0.34.0 + PR #61530 补丁"),
    ("上下文 / 槽位", "1,048,576 / 24", "max_num_seqs=24 · batched 8192"),
    ("KV dtype", "fp8_ds_mla", "block size 128 · group (32,32,32,32,128,8)"),
    ("启动 → 就绪", "约 16 分钟", "init engine %.2f s · 加载权重 %.2f s" % (INIT_ENGINE_S, LOAD_WEIGHTS_S)),
]

insights = [
    "单卡靠 UVA offload %.2f GiB + Engram 主机内存 %.2f GiB 跑起 %.2f GiB NVFP4 权重，剩 %.2f GiB 给 KV"
    % (UVA_OFFLOAD_GIB, ENGRAM_EACH_GIB * 2, WEIGHTS_DISK_GIB, KV_GIB),
    "稳态 decode 几乎不随上下文衰减：256K 相对 ctx=0 最大 %+.2f%%（C8）" % min(delta_256k),
    "合计 TPS C1 %.2f → C24 %.2f tok/s；单请求 C8 %.2f、C24 %.2f tok/s"
    % (tps_ctx0[0], tps_ctx0[-1], per_user_ctx0[3], per_user_ctx0[-1]),
    "只有 MTP 2 有正收益（C1 %+.1f%%、C24 %+.1f%%），MTP 4 / 6 全档更慢"
    % (spec_delta["MTP 2"][0], spec_delta["MTP 2"][2]),
]

notes = [
    "客户端 benchmark/llm_decode_bench.py v0.7.9；5 轮中位数，15 s 预热 + 30 s 稳态，"
    "max_tokens=8192、temperature=1、respect EOS、exact 校准。",
    "并发上限 C24 等于服务 max_num_seqs，再高会被调度器排队。256K 实际输入 262144 tokens，"
    "128K 实际 131072 tokens，均为完整输入。",
    "full-20261205：30 个 job、150 行样本全部 ok；dspark-20261207：三组各 15 行样本全部 ok。",
    "non-torch %.2f GiB 由日志「weights + non-torch %.2f GiB」减「Model loading %.2f GiB」推算；"
    "每 token 字节数由 KV 容量除以 tokens 推算。" % (NON_TORCH_GIB, CONSUMED_GIB, MODEL_LOAD_GIB),
    "镜像需 vllm-project/vllm#61530 补丁（MXFP4 Engram 表）；--cpu-offload-gb 低于约 140 会在 "
    "load_model 阶段 OOM。",
    "来源：logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300 的 full-20261205 / dspark-20261207"
    "（samples.csv、prefill-*.json、evidence/server.log、gpu-memory.log、deployment.json）。",
]

sections = []

sections.append("""<header>
  <div class="topline"><span class="eyebrow">LOCAL INFERENCE / BENCHMARK REPORT</span>
    <span>2026.12.05 – 12.07</span></div>
  <h1>GB300 单卡 DeepSeek-V4.1-Flash 性能报告</h1>
  <p class="subtitle">NVFP4 权重 · vLLM 0.34.0 · TP1 PP1 · UVA offload + Engram 主机内存</p>
  <div class="hardware"><strong>NVIDIA GB300 256703 MiB × 1 · 驱动 595.58.03 · 无 NVLink</strong>
    <small>gb3admin（aarch64）· 端口 8000 · 上下文上限 1,048,576 tokens</small></div>
</header>""")

sections.append('<section class="overview">' + "".join(
    '<div class="ov"><span class="ov-label">%s</span>'
    '<strong class="ov-value">%s</strong>'
    '<span class="ov-note">%s</span></div>' % (esc(label), esc(value), esc(note))
    for label, value, note in overview) + "</section>")

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">01</span>显存分解
    <em>服务就绪后，日志口径</em></h2>
    <span class="badge">合计 %s / %s GiB（%.1f%%）</span></div>
  %s
  <div class="chips">%s</div>
  <p class="caption">日志原文：Free memory on device (238.59/%s GiB)；Actual usage is %s GiB for
    consumed memory (weights + non-torch)、%s GiB peak activation、%s GiB CUDAGraph；
    Available KV cache memory: %s GiB。nvidia-smi 就绪后实测 250219 MiB（244.35 GiB），
    与日志合计的差额为预留与碎片。</p>
</section>""" % (mem_total_gib, DEVICE_GIB, mem_total_gib / DEVICE_GIB * 100,
                 stacked(mem_segments, DEVICE_GIB), chips(mem_segments),
                 DEVICE_GIB, CONSUMED_GIB, ACTIVATION_GIB, CUDA_GRAPH_GIB, KV_GIB))

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">02</span>四时点显存采样
    <em>nvidia-smi 原始值</em></h2>
    <span class="badge">峰值 %d MiB</span></div>
  %s
  <p class="caption">刻度 0–%d MiB（GB300 标称总量）。清理后残留 17009 MiB 是恢复的 nim-qwen38
    容器占用，非本轮服务残留；完整字段见 gpu-memory.log。</p>
</section>""" % (max(used for _, _, used in smi_points), hbars(smi_rows, SMI_TOTAL_MIB / 1024, 232),
                 SMI_TOTAL_MIB))

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">03</span>权重去向与 UVA offload
    <em>磁盘 %s GiB 如何落到单卡</em></h2>
    <span class="badge">UVA offload %s GiB</span></div>
  %s
  <div class="chips">%s</div>
  <div class="kv-grid">
    <div class="kv-box" style="--accent:%s"><h3>UVA 权重 offload</h3>
      <p class="kv-line">配置 <b>--cpu-offload-gb %d</b>，日志实际生效 <b>%s GiB</b>
        （Total CPU offloaded parameters）。</p>
      <p class="kv-line">offload 参数：<b>routed_experts.w13_weight</b>、
        <b>routed_experts.w2_weight</b>；Offloader set to UVAOffloader。</p></div>
    <div class="kv-box" style="--accent:%s"><h3>Engram 主机内存</h3>
      <p class="kv-line">两张表各 <b>%s GiB</b> pinned host memory，合计 <b>%.2f GiB</b>。</p>
      <p class="kv-line">行数 %d / %d（每行 256 字节），走 CPU offload，不占显存。</p></div>
  </div>
  <p class="caption">日志术语为 UVA（Unified Virtual Addressing）offload，
    <b>--offload-backend uva</b>，不是 UVM。磁盘权重按上述三项相加为 %.2f GiB，
    与 %s GiB 的差额 %s GiB 未逐项核对。</p>
</section>""" % (WEIGHTS_DISK_GIB, UVA_OFFLOAD_GIB, stacked(weight_segments, WEIGHTS_DISK_GIB),
                 chips(weight_segments), ORANGE, CPU_OFFLOAD_ARG, UVA_OFFLOAD_GIB, GREEN,
                 ENGRAM_EACH_GIB, ENGRAM_EACH_GIB * 2, ENGRAM_ROWS[0], ENGRAM_ROWS[1],
                 weight_sum, WEIGHTS_DISK_GIB, weight_rest))

spec_kv_rows = [(name, round(tokens / 1e6, 2), color, "%s tokens · %s GiB" % (format(tokens, ","), gib))
                for (name, (tokens, gib)), color in zip(spec_kv.items(), [GREEN, ORANGE, PURPLE])]
spec_kv_drop = " / ".join("%s %.1f%%" % (name, (1 - spec_kv[name][0] / KV_TOKENS) * 100)
                          for name in spec_kv)

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">04</span>KV cache 容量
    <em>tokens / 显存 / 每 token 开销</em></h2>
    <span class="badge">%s tokens</span></div>
  <div class="kv-metrics">
    <div class="kv-metric"><span>KV cache tokens</span><strong>%s</strong></div>
    <div class="kv-metric"><span>KV 显存</span><strong>%s GiB</strong></div>
    <div class="kv-metric"><span>每 token（推算）</span><strong>%s B</strong></div>
    <div class="kv-metric"><span>1M 上下文最大并发</span><strong>%s×</strong></div>
  </div>
  <p class="caption kv-note">KV dtype <b>fp8_ds_mla</b>，block size 128，
    kv cache group sizes (32, 32, 32, 32, 128, 8)，lcm block 128。
    每 token 字节数由 %s GiB ÷ %s tokens 推算。</p>
  <div class="sub-heading">开启推测解码后的 KV 容量（dspark-20261207）</div>
  %s
  <p class="caption">推测解码占用草稿槽位，KV 容量相对 baseline 下降 %s。</p>
</section>""" % (format(KV_TOKENS, ","), format(KV_TOKENS, ","), KV_GIB,
                 format(bytes_per_token, ","), KV_MAX_CONC, KV_GIB, format(KV_TOKENS, ","),
                 hbars([("baseline（无推测）", round(KV_TOKENS / 1e6, 2), BLUE,
                        "%s tokens · %s GiB" % (format(KV_TOKENS, ","), KV_GIB))] + spec_kv_rows,
                       KV_TOKENS / 1e6, 176, unit="M tokens"),
                 spec_kv_drop))

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">05</span>并发吞吐
    <em>ctx=0（实际输入 91 tokens）</em></h2>
    <span class="badge">C24 合计 %.2f tok/s</span></div>
  %s
  %s
  <p class="caption">合计 TPS 为稳态窗口总输出速率；单请求 TPS 为 output_tps_per_user。
    C1 %.2f → C24 %.2f tok/s（%.2f×），单请求在 C8 已降到 %.2f tok/s。</p>
</section>""" % (tps_ctx0[-1],
                 legend(["合计 TPS", "单请求 TPS"], [BLUE, ORANGE],
                        "5 轮中位数 · 15 s 预热 + 30 s 稳态"),
                 vbars([tps_ctx0, per_user_ctx0], LEVELS, [BLUE, ORANGE], 300),
                 tps_ctx0[0], tps_ctx0[-1], tps_ctx0[-1] / tps_ctx0[0], per_user_ctx0[3]))

tps_rows = [[ctx] + ["%.2f" % v for v in tps_table[ctx]] for ctx in CONTEXTS]
ttft_rows = [[ctx] + ["%.3f" % v for v in ttft_table[ctx]] for ctx in CONTEXTS]
delta_rows = [["256K vs 0"] + ["%+.2f%%" % v for v in delta_256k]]

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">06</span>上下文长度影响
    <em>合计 TPS 与 TTFT p50</em></h2>
    <span class="badge">256K 最大 %+.2f%%</span></div>
  <div class="table-grid">
    <div><div class="sub-heading">合计 TPS（tok/s）</div>%s</div>
    <div><div class="sub-heading">TTFT p50（秒）</div>%s</div>
  </div>
  <p class="caption">实际输入：0 → 91 tokens，4K → 4096，32K → 32768，128K → 131072，
    256K → 262144，均为完整输入未被降档。稳态 decode 吞吐基本不随上下文衰减，
    成本主要落在首 token 等待时间（TTFT）。</p>
</section>""" % (min(delta_256k),
                 table(["输入"] + ["C%d" % c for c in LEVELS], tps_rows + delta_rows),
                 table(["输入"] + ["C%d" % c for c in LEVELS], ttft_rows)))

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">07</span>冷 prefill
    <em>客户端口径，5 轮中位数</em></h2>
    <span class="badge">8K %d tok/s</span></div>
  <div class="kv-metrics">
    <div class="kv-metric"><span>8K prefill</span><strong>%d tok/s</strong>
      <small>TTFT %s s · 波动 %d–%d</small></div>
    <div class="kv-metric"><span>32K prefill</span><strong>%d tok/s</strong>
      <small>TTFT %s s · 波动 %d–%d</small></div>
    <div class="kv-metric"><span>MTP 2 / 4 / 6（8K）</span>
      <strong>%d / %d / %d</strong><small>推测解码对冷 prefill 基本无影响</small></div>
  </div>
  <p class="caption">prompt_tokens 分别为 8194 与 32770；样本数 8K 30 个、32K 8 个。</p>
</section>""" % (pf_8k["tps"], pf_8k["tps"], pf_8k["ttft"], pf_8k["min"], pf_8k["max"],
                 pf_32k["tps"], pf_32k["ttft"], pf_32k["min"], pf_32k["max"],
                 spec_pf["MTP 2"]["tps"], spec_pf["MTP 4"]["tps"], spec_pf["MTP 6"]["tps"]))

sections.append("""<section class="panel">
  <div class="panel-heading"><h2><span class="section-number">08</span>DSpark 推测解码
    <em>ctx=0 · 5 轮中位数</em></h2>
    <span class="badge">仅 MTP 2 有正收益</span></div>
  %s
  %s
  <div class="sub-heading">合计 TPS / steps/s / 接受长度（C1 / C8 / C24）</div>
  %s
  <p class="caption">该 checkpoint 默认 dspark_block_size=5，本次 2 / 4 / 6 为显式覆盖。
    草稿变宽后接受长度仅从 %.3f 升到 %.3f / %.3f，但 steps/s 从 %.2f 掉到 %.2f / %.2f（C1），
    验证开销吃掉收益。</p>
</section>""" % (legend(["baseline（无推测）", "MTP 2", "MTP 4", "MTP 6"], spec_colors,
                        "草稿权重内置于 checkpoint（mtp.0/1/2），无独立草稿模型"),
                 vbars([spec_series[name] for name in spec_names], SPEC_LEVELS, spec_colors, 292),
                 table(["配置", "合计 TPS", "steps/s", "接受长度", "相对 baseline"], spec_table_rows),
                 spec_acc["MTP 2"][0], spec_acc["MTP 4"][0], spec_acc["MTP 6"][0],
                 spec_steps["MTP 2"][0], spec_steps["MTP 4"][0], spec_steps["MTP 6"][0]))

sections.append('<section class="insights">' + "".join(
    '<p%s>%s</p>' % (' class="secondary"' if index else "", esc(line))
    for index, line in enumerate(insights)) + "</section>")

sections.append('<footer><div class="footer-label">测试口径 / 实测条件与统计说明</div>'
                + "".join("<p>· %s</p>" % esc(line) for line in notes)
                + '<div class="footer-bottom"><span>GB300 · gb3admin:8000 · '
                  'ds41-flash-nvfp4-gb300-tp1</span>'
                  '<span>C1 / C2 / C4 / C8 / C16 / C24 = 并发 1 / 2 / 4 / 8 / 16 / 24</span>'
                  "</div></footer>")

body = "\n".join(sections)

CSS = """
  :root {
    color-scheme: dark;
    --background: #06111d;
    --white: #f4f8fd;
    --muted: #a4b9ce;
    --line: #243c50;
    --body-font: "Noto Sans CJK SC", sans-serif;
    --number-font: "Noto Sans Display, Noto Sans CJK SC";
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; }
  body { background: #030b12; color: var(--white); font-family: var(--body-font); }
  .stage { position: relative; margin: 0 auto; overflow: hidden; }
  #poster {
    position: relative;
    width: 1152px;
    padding: 44px 48px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    transform-origin: top left;
    overflow: hidden;
    background:
      radial-gradient(ellipse at 4% 0%, #12344a99, transparent 37%),
      radial-gradient(ellipse at 100% 45%, #092c4380, transparent 50%),
      radial-gradient(ellipse at 48% 100%, #083753aa, transparent 32%),
      var(--background);
  }
  #poster::before {
    content: "";
    position: absolute;
    inset: 0;
    pointer-events: none;
    opacity: .22;
    background-image:
      linear-gradient(#77b8e90a 1px, transparent 1px),
      linear-gradient(90deg, #77b8e90a 1px, transparent 1px);
    background-size: 48px 48px;
  }
  #poster > * { position: relative; z-index: 1; flex: 0 0 auto; }
  .topline { display: flex; justify-content: space-between; color: var(--muted);
    font: 500 19px/26px var(--number-font); letter-spacing: 1.2px; }
  .eyebrow { display: flex; align-items: center; gap: 10px; color: #c0d6e9; }
  .eyebrow::before { content: ""; width: 8px; height: 8px; background: #53dda4; }
  h1 { margin: 12px 0 0; font: 800 52px/1.16 var(--number-font); letter-spacing: -1.6px;
    text-align: center; white-space: nowrap; }
  .subtitle { margin: 6px 0 0; text-align: center; font-size: 26px; font-weight: 700;
    color: #b7d8f5; }
  .hardware { margin-top: 10px; text-align: center; }
  .hardware strong { font: 700 23px/1.3 var(--number-font); letter-spacing: .3px; }
  .hardware small { display: block; margin-top: 2px; font-size: 18px; color: var(--muted);
    letter-spacing: .5px; }
  .overview { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
  .ov { border: 1px solid #2a6080; border-radius: 14px; padding: 12px 16px;
    background: linear-gradient(145deg, #0c2032b0, #07121ed9); }
  .ov-label { display: block; font-size: 17px; color: var(--muted); }
  .ov-value { display: block; margin-top: 2px; font: 800 26px/1.25 var(--number-font);
    color: #d6e9f8; }
  .ov-note { display: block; margin-top: 2px; font-size: 15px; color: #8cabc4; }
  .panel { border: 1px solid #2a6080; border-radius: 20px;
    background: linear-gradient(125deg, #0c2032b0, #07121ed9); padding: 18px 26px;
    overflow: hidden; }
  .panel-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
  h2 { margin: 0; font-size: 27px; line-height: 36px; letter-spacing: -.3px; }
  h2 em { font-style: normal; font-size: 21px; color: var(--muted); }
  .section-number { color: #6287a5; font: 500 17px/1 var(--number-font); margin-right: 12px;
    vertical-align: 3px; }
  .badge { color: #53dda4; background: #123529; border: 1px solid #327255;
    padding: 6px 11px; border-radius: 6px; white-space: nowrap; font-size: 18px; }
  .legend { display: flex; justify-content: flex-end; align-items: center; gap: 22px;
    margin: 8px 0 0; color: #d0deeb; font: 500 19px/26px var(--number-font); }
  .legend span { display: flex; align-items: center; gap: 8px; }
  .legend i { width: 14px; height: 14px; border-radius: 3px; }
  .legend .window { margin-right: auto; font-size: 16px; color: #8cabc4; }
  .caption { margin: 6px 0 0; color: var(--muted); font-size: 16px; line-height: 1.42; }
  .caption b { color: var(--white); font-weight: 700; }
  .chips { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px 18px;
    margin-top: 8px; }
  .chip { display: flex; align-items: center; gap: 8px; font-size: 17px; }
  .chip i { width: 12px; height: 12px; border-radius: 3px; flex: 0 0 auto; }
  .chip-name { color: #c4d9e8; }
  .chip-value { margin-left: auto; font: 700 18px/1 var(--number-font);
    font-variant-numeric: tabular-nums; }
  .kv-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 12px; }
  .kv-box { border: 1px solid #2f4a60; border-radius: 14px; padding: 10px 16px;
    background: #08152399; }
  .kv-box h3 { margin: 0 0 4px; font-size: 19px; color: var(--accent); font-weight: 700; }
  .kv-line { margin: 3px 0 0; font-size: 16px; line-height: 1.4; color: var(--muted); }
  .kv-line b { color: var(--white); font-weight: 700; }
  .kv-metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px;
    margin-top: 10px; }
  .kv-metric { border: 1px solid #2f4a60; border-radius: 12px; padding: 10px 14px;
    background: #08152399; }
  .kv-metric span { display: block; font-size: 16px; color: var(--muted); }
  .kv-metric strong { display: block; margin-top: 3px; font: 800 28px/1.2 var(--number-font);
    font-variant-numeric: tabular-nums; }
  .kv-metric small { display: block; margin-top: 3px; font-size: 14px; color: #8cabc4;
    line-height: 1.35; }
  .kv-note { margin-top: 8px; }
  .sub-heading { margin: 12px 0 4px; font-size: 18px; font-weight: 700; color: #c4d9e8; }
  .table-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
  th, td { padding: 6px 6px; font-size: 16px; border-bottom: 1px solid #24384a; }
  th { color: var(--muted); font-weight: 700; }
  td { color: var(--white); font-family: var(--number-font); }
  td.left, th.left { text-align: left; }
  td.right, th.right { text-align: right; }
  tbody tr:last-child td { border-bottom: none; }
  .insights { padding: 2px 0; text-align: center; }
  .insights p { margin: 0 0 4px; font-size: 23px; line-height: 1.4; font-weight: 700;
    letter-spacing: -.4px; }
  .insights p.secondary { font-size: 21px; color: #ccdeed; }
  footer { border-top: 1px solid #356381; padding-top: 12px; }
  .footer-label { color: #c4d9e8; font-size: 17px; font-weight: 700; margin-bottom: 4px;
    letter-spacing: 2px; }
  footer p { margin: 3px 0 0; color: #a4b9ce; font-size: 15px; line-height: 1.35; }
  .footer-bottom { margin-top: 8px; display: flex; justify-content: space-between;
    color: #66849b; font: 500 15px/1.4 var(--number-font); letter-spacing: .4px; }
  @media print {
    @page { margin: 0; }
    body { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
    #poster { transform: none !important; }
    .stage { width: 1152px !important; }
  }
"""

page = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GB300 单卡 DeepSeek-V4.1-Flash 性能报告</title>
<style>%s</style>
</head>
<body>
<div class="stage">
<main id="poster" aria-label="GB300 性能报告">
%s
</main>
</div>
<script>
function fitPoster() {
  const poster = document.querySelector("#poster");
  const scale = Math.min(1, innerWidth / 1152);
  poster.style.transform = "scale(" + scale + ")";
  const stage = document.querySelector(".stage");
  stage.style.width = (1152 * scale) + "px";
  stage.style.height = (poster.offsetHeight * scale) + "px";
}
fitPoster();
addEventListener("resize", fitPoster);
document.fonts.ready.then(() => {
  const title = document.querySelector("h1");
  let fontSize = 52;
  while (title.scrollWidth > title.clientWidth && fontSize > 34) {
    title.style.fontSize = (--fontSize) + "px";
  }
  fitPoster();
  window.posterReady = true;
});
</script>
</body>
</html>
""" % (CSS, body)

(OUT / "report.html").write_text(page, encoding="utf-8")
print("wrote", OUT / "report-data.json")
print("wrote", OUT / "report.html")
