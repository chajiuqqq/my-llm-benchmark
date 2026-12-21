#!/usr/bin/env python3
"""Build the internal native-cooling versus external-fan comparison."""
import csv
import datetime as dt
import json
import math
import pathlib
import re

from PIL import Image, ImageDraw, ImageFont


run_dir = pathlib.Path(__file__).resolve().parent
native_dir = run_dir.parent / "thermal-decode-ctx0-c32-512-20261217"
output_dir = run_dir / "internal-comparison"
output_dir.mkdir(exist_ok=True)

nodes = ("spark-b4fd", "spark-189a")
groups = {
    "native": {
        "label": "原生散热",
        "dir": native_dir,
        "formal_start": dt.datetime.fromisoformat("2026-12-16T19:34:04-05:00"),
        "cell_done": dt.datetime.fromisoformat("2026-12-16T21:34:04-05:00"),
        "deploy_start": dt.datetime.fromisoformat("2026-12-16T19:28:59-05:00"),
    },
    "fan": {
        "label": "外置风扇",
        "dir": run_dir,
        "formal_start": dt.datetime.fromisoformat("2026-12-17T00:49:03-05:00"),
        "cell_done": dt.datetime.fromisoformat("2026-12-17T02:49:03-05:00"),
        "deploy_start": dt.datetime.fromisoformat("2026-12-17T00:43:41-05:00"),
    },
}

charts = {
    "nvidia_smi.gpu0_temperature": "temp",
    "gpu_power.gpu0_power": "power",
    "nvidia_smi.gpu0_clocks": "sm",
    "nvidia_smi.gpu0_gpu_utilization": "utilization",
    "gpu_clock_events.gpu0_active": None,
    "gpu_clock_events.gpu0_duration": None,
}
event_dimensions = (
    "sw_thermal",
    "hw_thermal",
    "sw_power_cap",
    "hw_slowdown",
    "hw_power_brake",
)
windows = {
    "full": (0, 7200),
    "first_30m": (0, 1800),
    "last_30m": (5400, 7200),
}
cooling_offsets = (0, 10, 30, 60, 300, 600, 900, 1200, 1800)


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def mean(values):
    values = [value for value in values if numeric(value)]
    return sum(values) / len(values) if values else None


def load_netdata(group_dir, node, chart):
    rows = {}
    for path in sorted((group_dir / "netdata").glob(f"{node}__{chart}__*.json")):
        payload = json.loads(path.read_text())
        labels = payload["labels"]
        for row in payload["data"]:
            rows[int(row[0])] = {
                labels[index]: row[index] for index in range(1, len(labels))
            }
    return rows


def window_values(rows, dimension, start, end):
    return [
        rows.get(stamp, {}).get(dimension)
        for stamp in range(int(start.timestamp()), int(end.timestamp()))
    ]


def metric_value(lines, name, include=()):
    found = []
    for line in lines:
        if line.startswith("#") or not line.startswith(name + "{"):
            continue
        if include and not all(token in line for token in include):
            continue
        match = re.search(r"\}\s+([0-9.eE+-]+)$", line)
        if match:
            found.append(float(match.group(1)))
    return sum(found) if found else None


def load_metrics(group_dir):
    metrics = []
    for block in (group_dir / "metrics.jsonl").read_text(errors="replace").split("\n\n"):
        lines = block.splitlines()
        if not lines or not lines[0].startswith("20"):
            continue
        try:
            timestamp = dt.datetime.fromisoformat(lines[0])
        except ValueError:
            continue
        metrics.append((timestamp, lines[1:]))
    metrics.sort(key=lambda item: item[0])
    return metrics


def output_tps(metrics, start, end):
    selected = [item for item in metrics if start <= item[0] < end]
    if len(selected) < 2:
        return None
    elapsed = (selected[-1][0] - selected[0][0]).total_seconds()
    first = metric_value(selected[0][1], "vllm:generation_tokens_total")
    last = metric_value(selected[-1][1], "vllm:generation_tokens_total")
    if first is None or last is None or not elapsed:
        return None
    return (last - first) / elapsed


def number(value, digits=2):
    return "" if value is None else f"{value:.{digits}f}"


comparison_rows = []
cooling_rows = []
series = {}
results = {}

for group, config in groups.items():
    group_dir = config["dir"]
    formal_start = config["formal_start"]
    formal_end = config["cell_done"]
    benchmark = json.loads(
        (group_dir / "remote-run/results-baseline/baseline.json").read_text()
    )
    result = benchmark["results"][0]
    metrics = load_metrics(group_dir)
    group_netdata = {
        node: {chart: load_netdata(group_dir, node, chart) for chart in charts}
        for node in nodes
    }
    results[group] = {
        "result": result,
        "first_30m_tps": output_tps(
            metrics, formal_start, formal_start + dt.timedelta(minutes=30)
        ),
        "last_30m_tps": output_tps(
            metrics, formal_end - dt.timedelta(minutes=30), formal_end
        ),
    }
    series[group] = {}

    for node in nodes:
        idle_start = config["deploy_start"] - dt.timedelta(minutes=5)
        idle_temp = mean(
            window_values(
                group_netdata[node]["nvidia_smi.gpu0_temperature"],
                "temp",
                idle_start,
                config["deploy_start"],
            )
        )
        idle_power = mean(
            window_values(
                group_netdata[node]["gpu_power.gpu0_power"],
                "power",
                idle_start,
                config["deploy_start"],
            )
        )
        series[group][node] = {}

        for window, (start_offset, end_offset) in windows.items():
            start = formal_start + dt.timedelta(seconds=start_offset)
            end = formal_start + dt.timedelta(seconds=end_offset)
            values = {}
            coverage = {}
            expected = end_offset - start_offset
            for chart, dimension in charts.items():
                if dimension is None:
                    continue
                raw_values = window_values(
                    group_netdata[node][chart], dimension, start, end
                )
                values[dimension] = [value for value in raw_values if numeric(value)]
                coverage[dimension] = len(values[dimension]) / expected
            events = {}
            for dimension in event_dimensions:
                active = [
                    value
                    for value in window_values(
                        group_netdata[node]["gpu_clock_events.gpu0_active"],
                        dimension,
                        start,
                        end,
                    )
                    if numeric(value)
                ]
                duration = [
                    value
                    for value in window_values(
                        group_netdata[node]["gpu_clock_events.gpu0_duration"],
                        dimension,
                        start,
                        end,
                    )
                    if numeric(value)
                ]
                events[dimension] = {
                    "active_seconds": sum(1 for value in active if value),
                    "duration_delta": (
                        duration[-1] - duration[0] if len(duration) > 1 else None
                    ),
                }
            temperature = values["temp"]
            power = values["power"]
            row = {
                "group": group,
                "group_label": config["label"],
                "node": node,
                "window": window,
                "window_start": start.isoformat(),
                "window_end": end.isoformat(),
                "idle_temp_avg_c": idle_temp,
                "temp_avg_c": mean(temperature),
                "temp_peak_c": max(temperature) if temperature else None,
                "temp_rise_c": (
                    mean(temperature) - idle_temp
                    if temperature and idle_temp is not None
                    else None
                ),
                "idle_power_avg_w": idle_power,
                "power_avg_w": mean(power),
                "power_peak_w": max(power) if power else None,
                "sm_avg_mhz": mean(values["sm"]),
                "utilization_avg_pct": mean(values["utilization"]),
                "temp_coverage": coverage["temp"],
                "power_coverage": coverage["power"],
                "sm_coverage": coverage["sm"],
                "utilization_coverage": coverage["utilization"],
                "output_tps": (
                    result["aggregate_tps"]
                    if window == "full"
                    else output_tps(metrics, start, end)
                ),
                "output_tps_per_user_avg": result["output_tps_per_user_avg"],
                "ttft_p99_s": result["ttft_p99"],
                "request_latency_p99_s": result["request_latency_p99"],
                "inter_token_latency_p99_s": result["inter_token_latency_p99"],
                "request_errors": result["num_errors"],
                "effective_concurrency": result["effective_concurrency"],
                "capacity_limited": result["capacity_limited"],
                "underfilled": result["underfilled"],
                "warmup_timed_out": result["warmup_timed_out"],
                "validity": "INVALID" if result["capacity_limited"] else "VALID",
            }
            for dimension, event in events.items():
                row[f"{dimension}_active_seconds"] = event["active_seconds"]
                row[f"{dimension}_duration_delta_s"] = event["duration_delta"]
            comparison_rows.append(row)

        temperature_rows = group_netdata[node]["nvidia_smi.gpu0_temperature"]
        power_rows = group_netdata[node]["gpu_power.gpu0_power"]
        for offset in cooling_offsets:
            stamp = int((formal_end + dt.timedelta(seconds=offset)).timestamp())
            power_stamp = stamp
            if not numeric(power_rows.get(power_stamp, {}).get("power")):
                power_stamp = stamp - 1
            cooling_rows.append(
                {
                    "group": group,
                    "group_label": config["label"],
                    "node": node,
                    "seconds_after_cell_done": offset,
                    "timestamp": dt.datetime.fromtimestamp(
                        stamp, tz=formal_end.tzinfo
                    ).isoformat(),
                    "temperature_c": temperature_rows.get(stamp, {}).get("temp"),
                    "power_sample_timestamp": dt.datetime.fromtimestamp(
                        power_stamp, tz=formal_end.tzinfo
                    ).isoformat(),
                    "power_w": power_rows.get(power_stamp, {}).get("power"),
                }
            )

    leader = nodes[0]
    for chart, dimension in (
        ("nvidia_smi.gpu0_temperature", "temp"),
        ("gpu_power.gpu0_power", "power"),
    ):
        rows = group_netdata[leader][chart]
        series[group][leader][dimension] = [
            (
                stamp - int(formal_start.timestamp()),
                rows[stamp].get(dimension),
            )
            for stamp in sorted(rows)
            if int(formal_start.timestamp()) <= stamp <= int(formal_end.timestamp())
            and numeric(rows[stamp].get(dimension))
        ]


comparison_path = output_dir / "comparison.csv"
with comparison_path.open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(comparison_rows[0]))
    writer.writeheader()
    writer.writerows(comparison_rows)

cooling_path = output_dir / "cooling-comparison.csv"
with cooling_path.open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(cooling_rows[0]))
    writer.writeheader()
    writer.writerows(cooling_rows)


def row_for(group, node, window="full"):
    return next(
        row
        for row in comparison_rows
        if row["group"] == group and row["node"] == node and row["window"] == window
    )


def fmt(value, digits=1):
    return "—" if value is None else f"{value:.{digits}f}"


def limit_text(row):
    total_active = sum(row[f"{dimension}_active_seconds"] for dimension in event_dimensions)
    total_delta = sum(
        row[f"{dimension}_duration_delta_s"] or 0 for dimension in event_dimensions
    )
    return f"{total_active} / {total_delta:.3f}"


lines = [
    "# 原生散热与外置风扇 Decode 对比（内部）",
    "",
    "## 结论",
    "",
    "- 正式窗口取各自 `baseline.json` event log 的 `ready C=32` 到真实 `cell done C=32`，均为 7200 秒；没有使用 ready 前或清理时刻替代 cell done。",
    "- 空载取部署前最后 5 分钟；冷却各时点取 cell done 后对应单秒原始采样，不使用累计均温。",
    "- 功耗图表为每 2 秒一个原始采样；冷却表在目标奇偶秒无功耗值时取前 1 秒，并单独记录实际功耗时间戳。",
    "- 两轮基准均因 `capacity_limited=true` 标记 `INVALID`；只用于本轮热行为描述，不能据此发布性能结论。",
    "- 外置风扇状态与风速为用户报告，室温未独立测量；差异同时包含环境与运行波动，不能归因为单一散热变量。",
    "",
    "## 性能与有效性",
    "",
    "| 组 | 总输出 tok/s | 每用户 tok/s | TTFT P99 s | 请求延迟 P99 s | TPOT P99 ms | 错误 | 有效并发 | 有效性 |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---|",
]
for group, config in groups.items():
    result = results[group]["result"]
    lines.append(
        f"| {config['label']} | {result['aggregate_tps']:.2f} | "
        f"{result['output_tps_per_user_avg']:.2f} | {result['ttft_p99']:.3f} | "
        f"{result['request_latency_p99']:.3f} | {result['inter_token_latency_p99'] * 1000:.3f} | "
        f"{result['num_errors']} | {result['effective_concurrency']:.1f}/32 | "
        f"{'INVALID' if result['capacity_limited'] else 'VALID'} |"
    )

lines += [
    "",
    "## 正式窗口热指标",
    "",
    "| 组 | 节点 | 空载 °C | 均温 °C | 原始峰温 °C | 温升 °C | 均功耗 W | 原始峰功耗 W | SM 均频 MHz | 限制 Active 秒 / duration 增量秒 |",
    "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for group, config in groups.items():
    for node in nodes:
        row = row_for(group, node)
        lines.append(
            f"| {config['label']} | {node} | {fmt(row['idle_temp_avg_c'])} | "
            f"{fmt(row['temp_avg_c'])} | {fmt(row['temp_peak_c'], 0)} | "
            f"{fmt(row['temp_rise_c'])} | {fmt(row['power_avg_w'])} | "
            f"{fmt(row['power_peak_w'])} | {fmt(row['sm_avg_mhz'], 0)} | "
            f"{limit_text(row)} |"
        )

lines += [
    "",
    "## 首尾等长 30 分钟",
    "",
    "| 组 | 节点 | 窗口 | 均温 °C | 原始峰温 °C | 均功耗 W | 输出 tok/s |",
    "|---|---|---|---:|---:|---:|---:|",
]
for group, config in groups.items():
    for node in nodes:
        for window in ("first_30m", "last_30m"):
            row = row_for(group, node, window)
            lines.append(
                f"| {config['label']} | {node} | {window} | "
                f"{fmt(row['temp_avg_c'])} | {fmt(row['temp_peak_c'], 0)} | "
                f"{fmt(row['power_avg_w'])} | {fmt(row['output_tps'])} |"
            )

lines += [
    "",
    "## 冷却单秒值",
    "",
    "| 组 | 节点 | cell done | 10s | 30s | 60s | 5m | 10m | 15m | 20m | 30m |",
    "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for group, config in groups.items():
    for node in nodes:
        values = [
            next(
                row["temperature_c"]
                for row in cooling_rows
                if row["group"] == group
                and row["node"] == node
                and row["seconds_after_cell_done"] == offset
            )
            for offset in cooling_offsets
        ]
        lines.append(
            f"| {config['label']} | {node} | "
            + " | ".join(fmt(value, 0) for value in values)
            + " |"
        )

lines += [
    "",
    "## 完整性",
    "",
    "- 本轮 `deployment.md`、`deployment.json`、四阶段 `gpu-memory.log`、原始 Netdata、指标与客户端结果均保留。",
    "- 本轮 `cleanup_exit=0`，LWS 缩容到 0，未恢复服务；Netdata 抓取错误日志为空。",
    "- `work_exit=1` 来自基准原始有效性标记，不代表部署、采集或清理失败。",
    "- GB10 的 `nvidia-smi` 专用显存字段为 N/A；四阶段同时记录统一内存，ready 后约 77–78 GiB，cleanup 后回到约 4–5 GiB。",
    "",
    "## 产物",
    "",
    "- `comparison.csv`：两轮、两机、全程及首尾 30 分钟统一口径。",
    "- `cooling-comparison.csv`：cell done 后各时点单秒值。",
    "- `leader-temperature-power.png` / `leader-temperature-power.svg`：Leader 温度上图、功耗下图，原生与风扇两系列。",
]
(output_dir / "thermal-comparison.md").write_text("\n".join(lines) + "\n")


colors = {"native": "#2563eb", "fan": "#dc2626"}
labels = {group: config["label"] for group, config in groups.items()}
png_labels = {"native": "Native cooling", "fan": "External fan"}
width, height = 1400, 900
left, right, top, panel_height, gap = 90, 40, 80, 330, 80
plot_width = width - left - right
bottom = top + panel_height * 2 + gap
panels = (
    ("temp", "Leader 温度 (°C)", top),
    ("power", "Leader 功耗 (W)", top + panel_height + gap),
)


def scale(value, low, high):
    return panel_height - (value - low) / (high - low) * panel_height


svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
    '<rect width="100%" height="100%" fill="#ffffff"/>',
    '<style>text{font-family:system-ui,sans-serif;fill:#111827}.axis{font-size:12px}.title{font-size:20px;font-weight:700}.note{font-size:13px}</style>',
    f'<text x="{left}" y="34" class="title">原生散热 vs 外置风扇 · Leader ({nodes[0]}) · 正式 120 分钟</text>',
    f'<text x="{left}" y="58" class="note">实线为原始单秒值；水平虚线为正式窗口均值；三角标记原始峰值。室温与风速未独立测量。</text>',
]

image = Image.new("RGB", (width, height), "white")
draw = ImageDraw.Draw(image)
font = ImageFont.load_default()
draw.text((left, 18), "Native cooling vs external fan - Leader formal 120 minutes", fill="#111827", font=font)
draw.text((left, 42), "Raw seconds; dashed lines are means; triangles are raw peaks.", fill="#374151", font=font)

for dimension, title, panel_top in panels:
    all_values = [
        value
        for group in groups
        for _, value in series[group][nodes[0]][dimension]
    ]
    low = math.floor(min(all_values) / 5) * 5
    high = math.ceil(max(all_values) / 5) * 5
    if high == low:
        high += 1
    svg.append(
        f'<rect x="{left}" y="{panel_top}" width="{plot_width}" height="{panel_height}" fill="#f9fafb" stroke="#9ca3af"/>'
    )
    draw.rectangle(
        (left, panel_top, left + plot_width, panel_top + panel_height),
        fill="#f9fafb",
        outline="#9ca3af",
    )
    svg.append(f'<text x="{left}" y="{panel_top - 12}" class="title">{title}</text>')
    draw.text((left, panel_top - 26), title.encode("ascii", "ignore").decode(), fill="#111827", font=font)
    for index in range(6):
        fraction = index / 5
        value = low + fraction * (high - low)
        y = panel_top + panel_height - fraction * panel_height
        svg.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="#e5e7eb"/>'
        )
        svg.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" class="axis">{value:.0f}</text>'
        )
        draw.line((left, y, left + plot_width, y), fill="#e5e7eb")
        draw.text((left - 45, y - 6), f"{value:.0f}", fill="#111827", font=font)
    for minute in range(0, 121, 20):
        x = left + minute / 120 * plot_width
        svg.append(
            f'<line x1="{x:.1f}" y1="{panel_top}" x2="{x:.1f}" y2="{panel_top + panel_height}" stroke="#e5e7eb"/>'
        )
        svg.append(
            f'<text x="{x:.1f}" y="{panel_top + panel_height + 18}" text-anchor="middle" class="axis">{minute}</text>'
        )
        draw.line((x, panel_top, x, panel_top + panel_height), fill="#e5e7eb")
        draw.text((x - 8, panel_top + panel_height + 6), str(minute), fill="#111827", font=font)
    for group in groups:
        points = []
        for elapsed, value in series[group][nodes[0]][dimension]:
            x = left + elapsed / 7200 * plot_width
            y = panel_top + scale(value, low, high)
            points.append((x, y))
        if not points:
            continue
        svg_points = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        svg.append(
            f'<polyline points="{svg_points}" fill="none" stroke="{colors[group]}" stroke-width="1.2" opacity="0.8"/>'
        )
        draw.line(points, fill=colors[group], width=1)
        average = mean([value for _, value in series[group][nodes[0]][dimension]])
        mean_y = panel_top + scale(average, low, high)
        svg.append(
            f'<line x1="{left}" y1="{mean_y:.1f}" x2="{left + plot_width}" y2="{mean_y:.1f}" stroke="{colors[group]}" stroke-width="2" stroke-dasharray="8 6"/>'
        )
        svg.append(
            f'<text x="{left + plot_width - 6}" y="{mean_y - 6:.1f}" text-anchor="end" class="axis" fill="{colors[group]}">{labels[group]} 均值 {average:.2f}</text>'
        )
        draw.line((left, mean_y, left + plot_width, mean_y), fill=colors[group], width=2)
        label_x = left + 8 if group == "native" else left + plot_width - 190
        label_y = mean_y - 22 if group == "native" else mean_y + 6
        draw.text((label_x, label_y), f"{png_labels[group]} mean {average:.2f}", fill=colors[group], font=font)
        peak_elapsed, peak_value = max(series[group][nodes[0]][dimension], key=lambda item: item[1])
        peak_x = left + peak_elapsed / 7200 * plot_width
        peak_y = panel_top + scale(peak_value, low, high)
        svg.append(
            f'<path d="M {peak_x:.1f} {peak_y - 9:.1f} L {peak_x - 7:.1f} {peak_y + 5:.1f} L {peak_x + 7:.1f} {peak_y + 5:.1f} Z" fill="{colors[group]}"/>'
        )
        svg.append(
            f'<text x="{peak_x + 10:.1f}" y="{peak_y - 8:.1f}" class="axis" fill="{colors[group]}">峰值 {peak_value:.2f}</text>'
        )
        draw.polygon(
            ((peak_x, peak_y - 8), (peak_x - 7, peak_y + 5), (peak_x + 7, peak_y + 5)),
            fill=colors[group],
        )
        draw.text((peak_x + 10, peak_y - 14), f"peak {peak_value:.2f}", fill=colors[group], font=font)

legend_y = bottom + 30
for index, group in enumerate(groups):
    x = left + index * 260
    svg.append(
        f'<line x1="{x}" y1="{legend_y}" x2="{x + 34}" y2="{legend_y}" stroke="{colors[group]}" stroke-width="4"/>'
    )
    svg.append(f'<text x="{x + 44}" y="{legend_y + 5}" class="axis">{labels[group]}</text>')
    draw.line((x, legend_y, x + 34, legend_y), fill=colors[group], width=4)
    draw.text((x + 44, legend_y - 6), png_labels[group], fill="#111827", font=font)
svg.append(
    f'<text x="{left}" y="{height - 16}" class="axis">正式窗口内经过时间（分钟）</text>'
)
draw.text((left, height - 26), "Elapsed formal-window time (minutes)", fill="#111827", font=font)
svg.append("</svg>")

(output_dir / "leader-temperature-power.svg").write_text("\n".join(svg) + "\n")
image.save(output_dir / "leader-temperature-power.png")

summary = {
    "formal_windows": {
        group: {
            "start": config["formal_start"].isoformat(),
            "cell_done": config["cell_done"].isoformat(),
        }
        for group, config in groups.items()
    },
    "performance": {
        group: {
            "aggregate_tps": results[group]["result"]["aggregate_tps"],
            "output_tps_per_user_avg": results[group]["result"]["output_tps_per_user_avg"],
            "ttft_p99_s": results[group]["result"]["ttft_p99"],
            "request_latency_p99_s": results[group]["result"]["request_latency_p99"],
            "inter_token_latency_p99_s": results[group]["result"]["inter_token_latency_p99"],
            "errors": results[group]["result"]["num_errors"],
            "capacity_limited": results[group]["result"]["capacity_limited"],
            "first_30m_tps": results[group]["first_30m_tps"],
            "last_30m_tps": results[group]["last_30m_tps"],
        }
        for group in groups
    },
    "outputs": [
        "comparison.csv",
        "cooling-comparison.csv",
        "thermal-comparison.md",
        "leader-temperature-power.png",
        "leader-temperature-power.svg",
    ],
}
(output_dir / "comparison.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
)
print(json.dumps(summary, ensure_ascii=False))
