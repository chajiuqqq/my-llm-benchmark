#!/usr/bin/env python3
"""Render the 128K x C32 admission timeline of this round as a GIF.

Every frame is one 10 s loggers.py line from the C32 cell of the third 128K
round (18:17:53-18:27:53). Running / waiting / KV usage / throughput are logged
values. The per-request state and the chunk progress are derived from them:

  * admitted        = logged Running (requests move waiting -> running in FCFS
                      order, so request i is admitted when Running reaches i)
  * prefill done    = cumulative count of windows whose logged prompt throughput
                      is non-zero; that counter only advances when a request's
                      prefill completes
  * chunk progress  = (KV tokens - finished prompt tokens - generated tokens)
                      / 8192, i.e. how much of the in-flight request's 16 chunks
                      has been computed

The logged prompt throughput is a per-window average (tokens / 10 s) that stays
0 until a request finishes prefilling, so it must not be read as an idle
prefill window. KV usage grows in every window and is the reliable signal.

Nothing in server.log is modified; the GIF is a derived artifact.
"""
import datetime as dt
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RUN_DIR = Path(__file__).resolve().parent
SERVER_LOG = RUN_DIR / "server.log"
OUT_GIF = RUN_DIR / "admission-128k-c32.gif"

KV_BUDGET = 4_962_144          # tokens, from server.log "GPU KV cache size"
PROMPT_TOKENS = 131_072        # calibrated prompt per request
CHUNK = 8_192                  # max_num_batched_tokens
N_REQ = 32
START = "18:17:53"
END = "18:27:53"

W, H = 1280, 880
BG = (15, 20, 32)
PANEL = (23, 30, 46)
PANEL2 = (32, 41, 62)
TEXT = (230, 233, 239)
MUTED = (139, 147, 167)
GRID = (44, 54, 78)
WAIT = (70, 80, 104)
PREFILL = (245, 166, 35)
DECODE = (47, 191, 113)
TIMEOUT = (229, 72, 77)
ACCENT = (76, 141, 255)

FONT_CANDIDATES = [
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
    ("/usr/share/fonts/truetype/arphic/uming.ttc", 0),
]


def load_font(size):
    for path, index in FONT_CANDIDATES:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size, index=index)
            except OSError:
                continue
    return ImageFont.load_default()


F_TITLE = load_font(26)
F_SUB = load_font(15)
F_PANEL = load_font(16)
F_SLOT = load_font(13)
F_NUM = load_font(20)
F_SMALL = load_font(12)


def parse_rows():
    pattern = re.compile(
        r"INFO (12-15 \d\d:\d\d:\d\d).*"
        r"Avg prompt throughput: ([\d.]+) tokens/s, "
        r"Avg generation throughput: ([\d.]+) tokens/s, "
        r"Running: (\d+) reqs, Waiting: (\d+) reqs, "
        r"GPU KV cache usage: ([\d.]+)%"
    )
    rows = []
    with SERVER_LOG.open(errors="replace") as handle:
        for line in handle:
            found = pattern.search(line)
            if not found:
                continue
            rows.append({
                "ts": dt.datetime.strptime(found.group(1), "12-15 %H:%M:%S"),
                "prompt": float(found.group(2)),
                "gen": float(found.group(3)),
                "run": int(found.group(4)),
                "wait": int(found.group(5)),
                "kv": float(found.group(6)),
            })
    start = dt.datetime.strptime("12-15 " + START, "12-15 %H:%M:%S")
    end = dt.datetime.strptime("12-15 " + END, "12-15 %H:%M:%S")
    return [row for row in rows if start <= row["ts"] <= end]


def build_frames(rows):
    frames = []
    done = 0
    generated = 0.0
    previous_kv = None
    for index, row in enumerate(rows):
        if row["prompt"] > 0:
            done += 1
        generated += row["gen"] * 10
        admitted = row["run"]
        n_done = min(done, admitted)
        kv_tokens = row["kv"] / 100 * KV_BUDGET
        inflight = kv_tokens - n_done * PROMPT_TOKENS - generated
        chunk = max(0.0, min(16.0, inflight / CHUNK))
        rate = None
        if previous_kv is not None:
            rate = max(0.0, (row["kv"] - previous_kv) / 100 * KV_BUDGET / 10)
        previous_kv = row["kv"]
        frames.append({
            "ts": row["ts"],
            "elapsed": int((row["ts"] - rows[0]["ts"]).total_seconds()),
            "run": row["run"],
            "wait": row["wait"],
            "kv": row["kv"],
            "gen": row["gen"],
            "admitted": admitted,
            "n_done": n_done,
            "chunk": chunk,
            "rate": rate,
            "timeout": index == len(rows) - 1,
        })
    if frames and frames[0]["rate"] is None:
        frames[0]["rate"] = frames[1]["rate"] if len(frames) > 1 else 0.0
    return frames


def build_palette():
    colors = [BG, PANEL, PANEL2, TEXT, MUTED, GRID, WAIT, PREFILL, DECODE,
              TIMEOUT, ACCENT, (0, 0, 0), (255, 255, 255)]
    for step in range(1, 8):                      # shades for anti-aliased text
        ratio = step / 8
        colors.append(tuple(int(BG[i] + (TEXT[i] - BG[i]) * ratio) for i in range(3)))
    flat = []
    for color in colors:
        flat.extend(color)
    flat.extend([0] * (768 - len(flat)))
    palette = Image.new("P", (len(colors), 1))
    palette.putpalette(flat)
    return palette


def panel(draw, box, title):
    draw.rounded_rectangle(box, radius=8, fill=PANEL, outline=GRID)
    draw.text((box[0] + 16, box[1] + 12), title, font=F_PANEL, fill=TEXT)


def draw_slots(draw, frame, origin):
    x0, y0 = origin
    slot_w, slot_h, gap = 68, 92, 8
    admitted = frame["admitted"]
    n_done = frame["n_done"]
    for index in range(N_REQ):
        number = index + 1
        col, row = index % 8, index // 8
        x = x0 + col * (slot_w + gap)
        y = y0 + row * (slot_h + gap)
        if frame["timeout"]:
            state, color = ("超时", TIMEOUT) if number > n_done else ("解码", DECODE)
        elif number > admitted:
            state, color = ("等待", WAIT)
        elif number <= n_done:
            state, color = ("解码", DECODE)
        else:
            state, color = ("预填充", PREFILL)
        draw.rounded_rectangle((x, y, x + slot_w, y + slot_h), radius=6,
                               fill=PANEL2, outline=color, width=2)
        draw.text((x + 8, y + 6), f"#{number}", font=F_SLOT, fill=TEXT)
        draw.text((x + 8, y + 24), state, font=F_SLOT, fill=color)
        if state == "预填充":
            for step in range(16):
                sx = x + 6 + (step % 8) * 7
                sy = y + 48 + (step // 8) * 14
                filled = step < int(frame["chunk"])
                draw.rectangle((sx, sy, sx + 5, sy + 10),
                               fill=PREFILL if filled else GRID)
            draw.text((x + 8, y + 76), f"{frame['chunk']:.1f}/16", font=F_SMALL, fill=MUTED)
        elif state == "解码":
            draw.text((x + 8, y + 52), "1 tok/步", font=F_SMALL, fill=MUTED)
        elif state == "超时":
            draw.text((x + 8, y + 52), "600s", font=F_SMALL, fill=MUTED)
        else:
            draw.text((x + 8, y + 52), "排队中", font=F_SMALL, fill=MUTED)


def draw_budget(draw, frame, box):
    panel(draw, box, "每步 token 预算（max_num_batched_tokens = 8192）")
    x0, y0 = box[0] + 16, box[1] + 44
    width = box[2] - box[0] - 32
    decoding = frame["n_done"]
    remaining = max(0.0, PROMPT_TOKENS - frame["chunk"] * CHUNK)
    chunk_tokens = min(CHUNK - decoding, remaining) if not frame["timeout"] else 0
    bar_h = 26
    total = CHUNK
    chunk_w = int(width * chunk_tokens / total)
    decode_w = int(width * decoding / total)
    draw.rectangle((x0, y0, x0 + width, y0 + bar_h), fill=PANEL2, outline=GRID)
    if chunk_w > 0:
        draw.rectangle((x0, y0, x0 + chunk_w, y0 + bar_h), fill=PREFILL)
    if decode_w > 0:
        draw.rectangle((x0 + chunk_w, y0, x0 + chunk_w + decode_w, y0 + bar_h), fill=DECODE)
    draw.text((x0, y0 + bar_h + 8),
              f"预填充 chunk {chunk_tokens:,.0f} tok  +  解码 {decoding} tok × 1  =  "
              f"{chunk_tokens + decoding:,.0f} / 8,192",
              font=F_SUB, fill=TEXT)
    draw.text((x0, y0 + bar_h + 30),
              "预算被单个 chunk 占满，所以一步只能推进一个请求的预填充",
              font=F_SMALL, fill=MUTED)


def draw_chart(draw, box, title, frames, key, ymax, unit, color, cursor, fill=False):
    panel(draw, box, title)
    px0, py0 = box[0] + 54, box[1] + 44
    px1, py1 = box[2] - 20, box[3] - 28
    width, height = px1 - px0, py1 - py0
    for step in range(5):
        value = ymax * step / 4
        y = py1 - height * step / 4
        draw.line((px0, y, px1, y), fill=GRID)
        draw.text((box[0] + 10, y - 8), f"{value:,.0f}", font=F_SMALL, fill=MUTED)
    total = max(frames[-1]["elapsed"], 1)
    points = []
    for item in frames:
        value = item[key] or 0
        x = px0 + width * item["elapsed"] / total
        y = py1 - height * min(value, ymax) / ymax
        points.append((x, y))
    if fill and len(points) > 1:
        draw.polygon([(points[0][0], py1), *points, (points[-1][0], py1)], fill=PANEL2)
    if len(points) > 1:
        draw.line(points, fill=color, width=2)
    cx = px0 + width * cursor["elapsed"] / total
    draw.line((cx, py0, cx, py1), fill=ACCENT, width=1)
    value = cursor[key] or 0
    cy = py1 - height * min(value, ymax) / ymax
    draw.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=color)
    draw.text((px1 - 120, py0 - 2), f"{value:,.1f}{unit}", font=F_SUB, fill=color)


def draw_two_series(draw, box, title, frames, cursor):
    panel(draw, box, title)
    px0, py0 = box[0] + 54, box[1] + 44
    px1, py1 = box[2] - 20, box[3] - 28
    width, height = px1 - px0, py1 - py0
    ymax = 32
    for step in range(5):
        value = ymax * step / 4
        y = py1 - height * step / 4
        draw.line((px0, y, px1, y), fill=GRID)
        draw.text((box[0] + 10, y - 8), f"{value:,.0f}", font=F_SMALL, fill=MUTED)
    total = max(frames[-1]["elapsed"], 1)
    for key, color in (("wait", WAIT), ("run", DECODE)):
        points = [(px0 + width * item["elapsed"] / total,
                   py1 - height * min(item[key], ymax) / ymax) for item in frames]
        if len(points) > 1:
            draw.line(points, fill=color, width=2)
    cx = px0 + width * cursor["elapsed"] / total
    draw.line((cx, py0, cx, py1), fill=ACCENT, width=1)
    draw.text((px1 - 200, py0 - 2),
              f"running {cursor['run']}   waiting {cursor['wait']}",
              font=F_SUB, fill=TEXT)


def render(frame, frames):
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    draw.text((28, 16), "128K × C32 准入过程 · 双机 Spark GB10 · TP1/PP2", font=F_TITLE, fill=TEXT)
    draw.text((28, 52),
              f"server.log 第 3 轮 128K · {frame['ts'].time()} · 已过 {frame['elapsed']} s"
              f" · 每帧 = 一条 10 s loggers 记录",
              font=F_SUB, fill=MUTED)

    panel(draw, (24, 88, 652, 860), "32 个请求流（FCFS 准入顺序）")
    draw_slots(draw, frame, (40, 132))

    detail = (40, 540, 636, 700)
    draw.rounded_rectangle(detail, radius=8, fill=PANEL2, outline=GRID)
    if frame["timeout"]:
        draw.text((56, 554), "600 s 客户端 read 超时触发", font=F_PANEL, fill=TIMEOUT)
        draw.text((56, 584),
                  "8 个流从未收到首 token（7 个在 waiting + 1 个预填充未完成），"
                  "read 超时后被关闭。", font=F_SUB, fill=TEXT)
        draw.text((56, 612),
                  "running 25→24，waiting 7→0；warmup 在 +1800 s 以 24/32 超时，"
                  "从未进入 30 s 测量窗口。", font=F_SUB, fill=MUTED)
        draw.text((56, 646), "measurement_seconds = 0 · num_errors = 8", font=F_NUM, fill=TIMEOUT)
    else:
        inflight = frame["n_done"] + 1
        draw.text((56, 554), f"正在预填充：#{inflight}（第 {inflight} 个被准入的请求）",
                  font=F_PANEL, fill=PREFILL)
        draw.text((56, 584),
                  f"已完成 {frame['chunk']:.1f} / 16 个 chunk · "
                  f"还需 {16 - frame['chunk']:.1f} 个 chunk 才能进入解码",
                  font=F_SUB, fill=TEXT)
        draw.text((56, 612),
                  f"已准入 {frame['admitted']} / 32 · 预填充完成 {frame['n_done']} · "
                  f"等待 {frame['wait']} · KV {frame['kv']:.1f}%",
                  font=F_SUB, fill=MUTED)
        draw.text((56, 646),
                  f"预填充速率 {frame['rate']:,.0f} tok/s（由 KV 增长折算）",
                  font=F_NUM, fill=PREFILL)

    legend_y = 716
    for offset, (color, label) in enumerate([
            (WAIT, "等待"), (PREFILL, "预填充"), (DECODE, "解码"), (TIMEOUT, "超时")]):
        x = 40 + offset * 150
        draw.rectangle((x, legend_y, x + 16, legend_y + 16), fill=color)
        draw.text((x + 24, legend_y), label, font=F_SUB, fill=TEXT)
    draw.text((40, 750), "推算口径：准入 = logged Running；预填充完成 = prompt 吞吐非零的窗口累计；",
              font=F_SMALL, fill=MUTED)
    draw.text((40, 770), "chunk 进度 = (KV tokens − 已完成 prompt − 已生成 token) / 8192。",
              font=F_SMALL, fill=MUTED)
    draw.text((40, 790), "日志的 prompt 吞吐是 10 s 窗口均值，只在某个请求预填充完成时非零，",
              font=F_SMALL, fill=MUTED)
    draw.text((40, 810), "不能读成「该窗口预填充空闲」——KV 占用每个窗口都在涨。",
              font=F_SMALL, fill=MUTED)

    draw_budget(draw, frame, (672, 88, 1256, 226))
    draw_two_series(draw, (672, 240, 1256, 440), "running / waiting 请求数", frames, frame)
    draw_chart(draw, (672, 454, 1256, 640), "GPU KV cache 占用",
               frames, "kv", 100, "%", ACCENT, frame, fill=True)
    draw_chart(draw, (672, 654, 1256, 860), "预填充速率（KV 增长折算）",
               frames, "rate", 9000, " tok/s", PREFILL, frame)
    return image


def main():
    rows = parse_rows()
    if not rows:
        raise SystemExit(f"no loggers lines found in {SERVER_LOG} for {START}-{END}")
    frames = build_frames(rows)
    palette = build_palette()
    images = [render(frame, frames).quantize(palette=palette, dither=Image.Dither.NONE)
              for frame in frames]
    durations = [1500] + [300] * (len(images) - 2) + [3000]
    images[0].save(OUT_GIF, save_all=True, append_images=images[1:],
                   duration=durations, loop=0, optimize=True)
    print(f"frames: {len(images)}  ->  {OUT_GIF}")
    print(f"size:   {OUT_GIF.stat().st_size / 1024 / 1024:.2f} MiB")
    print(f"span:   {frames[0]['ts'].time()} - {frames[-1]['ts'].time()}"
          f"  ({frames[-1]['elapsed']} s, {len(frames)} frames)")


if __name__ == "__main__":
    main()
