#!/usr/bin/env python3
"""Build the internal thermal review from this round's raw artifacts."""
import csv
import datetime as dt
import json
import math
import pathlib
import re

from PIL import Image, ImageDraw, ImageFont

run_dir = pathlib.Path(__file__).resolve().parent
formal_start = dt.datetime.fromisoformat("2026-12-16T19:34:04-05:00")
formal_end = formal_start + dt.timedelta(seconds=7200)
last_request_end = dt.datetime.fromisoformat("2026-12-16T21:34:04-05:00")
cleanup_time = dt.datetime.fromisoformat("2026-12-16T21:34:46-05:00")
phases = (("0-15", 0, 900), ("15-30", 900, 1800), ("30-60", 1800, 3600),
          ("60-90", 3600, 5400), ("90-120", 5400, 7200))
nodes = ("spark-b4fd", "spark-189a")
charts = {
    "nvidia_smi.gpu0_temperature": "temp",
    "nvidia_smi.gpu0_clocks": "sm",
    "nvidia_smi.gpu0_gpu_utilization": "utilization",
    "gpu_power.gpu0_power": "power",
    "gpu_clock_events.gpu0_active": None,
    "gpu_clock_events.gpu0_duration": None,
    "gpu_clock_events.gpu0_temperature_limit": "tlimit",
}


def mean(values):
    values = [value for value in values if isinstance(value, (int, float))]
    return sum(values) / len(values) if values else None


def percentile(values, fraction):
    values = sorted(value for value in values if isinstance(value, (int, float)))
    if not values:
        return None
    position = (len(values) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return values[lower]
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def load_netdata(node, chart):
    rows = {}
    for path in sorted((run_dir / "netdata").glob(f"{node}__{chart}__*.json")):
        payload = json.loads(path.read_text())
        labels = payload["labels"]
        for row in payload["data"]:
            rows[int(row[0])] = {labels[index]: row[index] for index in range(1, len(labels))}
    return rows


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


def histogram(lines, name):
    buckets = {}
    for line in lines:
        if line.startswith("#") or not line.startswith(name + "_bucket{"):
            continue
        match = re.search(r'le="([^"]+)"[^}]*\}\s+([0-9.eE+-]+)$', line)
        if not match:
            continue
        bound = math.inf if match.group(1) == "+Inf" else float(match.group(1))
        buckets[bound] = buckets.get(bound, 0.0) + float(match.group(2))
    return buckets


def histogram_quantile(start, end, fraction):
    bounds = sorted(set(start) | set(end))
    cumulative = [(bound, max(0.0, end.get(bound, 0.0) - start.get(bound, 0.0))) for bound in bounds]
    total = cumulative[-1][1] if cumulative else 0.0
    if total <= 0:
        return None
    target = total * fraction
    previous = 0.0
    previous_count = 0.0
    for bound, count in cumulative:
        if count >= target:
            if math.isinf(bound):
                return previous
            inside_count = count - previous_count
            inside = (target - previous_count) / inside_count if inside_count else 0
            return previous + (bound - previous) * inside
        previous_count = count
        previous = bound
    return previous


metrics = []
for block in (run_dir / "metrics.jsonl").read_text(errors="replace").split("\n\n"):
    lines = block.splitlines()
    if not lines or not lines[0].startswith("20"):
        continue
    try:
        timestamp = dt.datetime.fromisoformat(lines[0])
    except ValueError:
        continue
    metrics.append((timestamp, lines[1:]))
metrics.sort(key=lambda item: item[0])


def metric_window(start, end):
    return [(stamp, lines) for stamp, lines in metrics if start <= stamp < end]


phase_rows = []
for name, start_offset, end_offset in phases:
    start = formal_start + dt.timedelta(seconds=start_offset)
    end = formal_start + dt.timedelta(seconds=end_offset)
    selected = metric_window(start, end)
    first, last = selected[0][1], selected[-1][1]
    elapsed = (selected[-1][0] - selected[0][0]).total_seconds()
    values = {}
    for metric in ("vllm:prompt_tokens_total", "vllm:generation_tokens_total"):
        values[metric] = metric_value(last, metric) - metric_value(first, metric)
    success = sum(value or 0 for value in (
        metric_value(last, "vllm:request_success_total", ('finished_reason="stop"',)),
        metric_value(last, "vllm:request_success_total", ('finished_reason="length"',)),
    ))
    success_start = sum(value or 0 for value in (
        metric_value(first, "vllm:request_success_total", ('finished_reason="stop"',)),
        metric_value(first, "vllm:request_success_total", ('finished_reason="length"',)),
    ))
    phase_rows.append({
        "phase": name, "start": start.isoformat(), "end": end.isoformat(),
        "samples": len(selected), "coverage": elapsed / (end_offset - start_offset),
        "input_tps": values["vllm:prompt_tokens_total"] / elapsed,
        "output_tps": values["vllm:generation_tokens_total"] / elapsed,
        "success_requests": success - success_start,
        "running_avg": mean([metric_value(lines, "vllm:num_requests_running") for _, lines in selected]),
        "waiting_avg": mean([metric_value(lines, "vllm:num_requests_waiting") for _, lines in selected]),
        "kv_cache_p50": percentile([metric_value(lines, "vllm:kv_cache_usage_perc") for _, lines in selected], 0.5),
        "kv_cache_p99": percentile([metric_value(lines, "vllm:kv_cache_usage_perc") for _, lines in selected], 0.99),
        "ttft_p50_approx": histogram_quantile(histogram(first, "vllm:time_to_first_token_seconds"), histogram(last, "vllm:time_to_first_token_seconds"), 0.5),
        "ttft_p99_approx": histogram_quantile(histogram(first, "vllm:time_to_first_token_seconds"), histogram(last, "vllm:time_to_first_token_seconds"), 0.99),
        "tpot_p50_approx": histogram_quantile(histogram(first, "vllm:request_time_per_output_token_seconds"), histogram(last, "vllm:request_time_per_output_token_seconds"), 0.5),
        "tpot_p99_approx": histogram_quantile(histogram(first, "vllm:request_time_per_output_token_seconds"), histogram(last, "vllm:request_time_per_output_token_seconds"), 0.99),
        "latency_p50_approx": histogram_quantile(histogram(first, "vllm:e2e_request_latency_seconds"), histogram(last, "vllm:e2e_request_latency_seconds"), 0.5),
        "latency_p99_approx": histogram_quantile(histogram(first, "vllm:e2e_request_latency_seconds"), histogram(last, "vllm:e2e_request_latency_seconds"), 0.99),
    })

netdata = {node: {chart: load_netdata(node, chart) for chart in charts} for node in nodes}
node_phase_rows = {}
coverage = {}
event_dimensions = ("sw_thermal", "hw_thermal", "sw_power_cap", "hw_slowdown", "hw_power_brake")
for node in nodes:
    rows = []
    for name, start_offset, end_offset in phases:
        start_epoch = int((formal_start + dt.timedelta(seconds=start_offset)).timestamp())
        end_epoch = int((formal_start + dt.timedelta(seconds=end_offset)).timestamp())
        row = {"phase": name}
        for chart, dimension in charts.items():
            if not dimension:
                continue
            values = [netdata[node][chart].get(stamp, {}).get(dimension) for stamp in range(start_epoch, end_epoch)]
            values = [value for value in values if isinstance(value, (int, float))]
            row[dimension] = {
                "samples": len(values), "avg": mean(values), "p50": percentile(values, 0.5),
                "p99": percentile(values, 0.99), "max": max(values) if values else None,
            }
        events = {}
        for dimension in event_dimensions:
            active_values = [netdata[node]["gpu_clock_events.gpu0_active"].get(stamp, {}).get(dimension)
                             for stamp in range(start_epoch, end_epoch)]
            duration_values = [netdata[node]["gpu_clock_events.gpu0_duration"].get(stamp, {}).get(dimension)
                               for stamp in range(start_epoch, end_epoch)]
            active_values = [value for value in active_values if isinstance(value, (int, float))]
            duration_values = [value for value in duration_values if isinstance(value, (int, float))]
            events[dimension] = {
                "active_seconds": sum(1 for value in active_values if value),
                "duration_start": duration_values[0] if duration_values else None,
                "duration_end": duration_values[-1] if duration_values else None,
                "duration_delta": duration_values[-1] - duration_values[0] if len(duration_values) > 1 else None,
            }
        row["events"] = events
        rows.append(row)
    node_phase_rows[node] = rows
    formal_start_epoch = int(formal_start.timestamp())
    formal_end_epoch = int(formal_end.timestamp())
    expected = formal_end_epoch - formal_start_epoch + 1
    node_coverage = {}
    for chart, values in netdata[node].items():
        valid = sum(1 for stamp in range(formal_start_epoch, formal_end_epoch + 1)
                    if any(isinstance(value, (int, float)) for value in values.get(stamp, {}).values()))
        node_coverage[chart] = {
            "valid_epochs": valid, "expected_seconds": expected, "coverage": valid / expected,
            "first_epoch": min(values) if values else None, "last_epoch": max(values) if values else None,
        }
    coverage[node] = node_coverage

benchmark = json.loads((run_dir / "remote-run/results-baseline/baseline.json").read_text())
result = benchmark["results"][0]
idle_baseline = {}
baseline_start_epoch = int((formal_start - dt.timedelta(minutes=15)).timestamp())
formal_start_epoch = int(formal_start.timestamp())
for node in nodes:
    values = [netdata[node]["nvidia_smi.gpu0_temperature"].get(stamp, {}).get("temp")
              for stamp in range(baseline_start_epoch, formal_start_epoch)]
    idle_baseline[node] = mean(values)

cool_checks = {}
for node in nodes:
    temperatures = netdata[node]["nvidia_smi.gpu0_temperature"]
    target = idle_baseline[node] + 2
    start_epoch = int(last_request_end.timestamp())
    end_epoch = int((last_request_end + dt.timedelta(minutes=30)).timestamp())
    checks = {}
    for label, seconds in (("10s", 10), ("30s", 30), ("60s", 60), ("5m", 300), ("10m", 600),
                           ("15m", 900), ("20m", 1200), ("30m", 1800)):
        values = [temperatures.get(stamp, {}).get("temp") for stamp in range(start_epoch, start_epoch + seconds + 1)]
        checks[label] = mean(values)
    recovered = None
    for stamp in range(start_epoch, end_epoch + 1):
        window = [temperatures.get(item, {}).get("temp") for item in range(stamp, stamp + 60)]
        if len(window) == 60 and all(isinstance(value, (int, float)) and value <= target for value in window):
            recovered = stamp - start_epoch
            break
    cool_checks[node] = {"idle_mean": idle_baseline[node], "target": target, "checks": checks,
                         "seconds_to_target_for_60s": recovered}

first_half = metric_window(formal_start, formal_start + dt.timedelta(minutes=30))
last_half = metric_window(formal_end - dt.timedelta(minutes=30), formal_end)


def output_tps(selected):
    elapsed = (selected[-1][0] - selected[0][0]).total_seconds()
    return (metric_value(selected[-1][1], "vllm:generation_tokens_total")
            - metric_value(selected[0][1], "vllm:generation_tokens_total")) / elapsed


early_tps = output_tps(first_half)
late_tps = output_tps(last_half)
summary = {
    "formal_window": {"start": formal_start.isoformat(), "end": formal_end.isoformat(),
                      "source": "baseline.json event_log ready C=32"},
    "validity": {
        "status": "INVALID for benchmark comparison",
        "reason": "capacity_limited=true despite effective concurrency 31.8/32",
        "effective_concurrency": result["effective_concurrency"],
        "target_concurrency": result["concurrency"],
        "avg_queue_reqs": result["avg_queue_reqs"],
        "capacity_limited": result["capacity_limited"],
        "underfilled": result["underfilled"],
        "warmup_timed_out": result["warmup_timed_out"],
        "request_errors": result["num_errors"],
    },
    "client": {
        "measurement_seconds": result["measurement_seconds"], "aggregate_output_tps": result["aggregate_tps"],
        "output_tps_per_user_avg": result["output_tps_per_user_avg"], "ttft_p50": result["ttft_p50"],
        "ttft_p99": result["ttft_p99"], "request_latency_p50": result["request_latency_p50"],
        "request_latency_p99": result["request_latency_p99"],
        "completed_requests": result["completed_request_count"],
    },
    "equal_30m_windows": {"first_output_tps": early_tps, "last_output_tps": late_tps,
                          "decay_rate": 1 - late_tps / early_tps},
    "phases": phase_rows, "netdata": node_phase_rows, "netdata_coverage": coverage,
    "cooldown": cool_checks, "idle_baseline": idle_baseline,
}
(run_dir / "analysis.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")

with (run_dir / "phase-summary.csv").open("w", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["node", "phase", "output_tps", "running_avg", "waiting_avg", "temp_avg", "temp_p99",
                     "power_avg", "power_p99", "sm_avg", "sm_p99", "utilization_avg",
                     "sw_thermal_active", "hw_thermal_active", "sw_power_cap_active", "hw_power_brake_active"])
    for node in nodes:
        for phase, node_row in zip(phase_rows, node_phase_rows[node]):
            writer.writerow([node, phase["phase"], phase["output_tps"], phase["running_avg"], phase["waiting_avg"],
                             node_row["temp"]["avg"], node_row["temp"]["p99"], node_row["power"]["avg"],
                             node_row["power"]["p99"], node_row["sm"]["avg"], node_row["sm"]["p99"],
                             node_row["utilization"]["avg"], node_row["events"]["sw_thermal"]["active_seconds"],
                             node_row["events"]["hw_thermal"]["active_seconds"],
                             node_row["events"]["sw_power_cap"]["active_seconds"],
                             node_row["events"]["hw_power_brake"]["active_seconds"]])


def number(value, digits=1):
    return "—" if value is None else f"{value:.{digits}f}"


lines = [
    "# Decode 密集型双机热复盘（内部）",
    "",
    "## 结论",
    "",
    f"- 正式窗口：`{formal_start.isoformat()}` 至 `{formal_end.isoformat()}`，来源为 `baseline.json` 的 `ready C=32`。",
    f"- 客户端测量 `{result['measurement_seconds']:.2f}` 秒，总输出 `{result['aggregate_tps']:.2f}` tok/s，单用户 `{result['output_tps_per_user_avg']:.2f}` tok/s，TTFT P50/P99 `{result['ttft_p50']:.2f}/{result['ttft_p99']:.2f}` 秒，请求延迟 P50/P99 `{result['request_latency_p50']:.2f}/{result['request_latency_p99']:.2f}` 秒。",
    f"- 有效并发 `{result['effective_concurrency']:.1f}/32`，平均排队 `{result['avg_queue_reqs']:.1f}`，请求错误 `{result['num_errors']}`，warmup 未超时。",
    "- benchmark 汇总仍标记 INVALID：`capacity_limited=true`，但 `underfilled=false` 且有效并发为 99.4%；吞吐仅用于本轮热行为分析。",
    f"- 首尾等长 30 分钟输出分别为 `{early_tps:.2f}` 与 `{late_tps:.2f}` tok/s，变化 `{summary['equal_30m_windows']['decay_rate'] * 100:.2f}%`。",
]
for node in nodes:
    thermal_seconds = sum(row["events"]["sw_thermal"]["active_seconds"] + row["events"]["hw_thermal"]["active_seconds"]
                          for row in node_phase_rows[node])
    thermal_delta = sum(row["events"]["sw_thermal"]["duration_delta"] or 0 for row in node_phase_rows[node]) + \
        sum(row["events"]["hw_thermal"]["duration_delta"] or 0 for row in node_phase_rows[node])
    lines.append(f"- `{node}` 正式窗口热限制 Active `{thermal_seconds}` 秒，thermal duration 合计增量 `{thermal_delta:.3f}` 秒。")
lines += [
    "",
    "## 服务阶段",
    "",
    "| 阶段 | 输入 tok/s | 输出 tok/s | running | waiting | KV P50 | TTFT P50/P99 秒 | TPOT P50/P99 秒 | 延迟 P50/P99 秒 | 样本 |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for row in phase_rows:
    lines.append(f"| {row['phase']} | {row['input_tps']:.1f} | {row['output_tps']:.2f} | {row['running_avg']:.2f} | "
                 f"{row['waiting_avg']:.2f} | {row['kv_cache_p50']:.4f} | "
                 f"{number(row['ttft_p50_approx'], 2)}/{number(row['ttft_p99_approx'], 2)} | "
                 f"{number(row['tpot_p50_approx'], 3)}/{number(row['tpot_p99_approx'], 3)} | "
                 f"{number(row['latency_p50_approx'], 1)}/{number(row['latency_p99_approx'], 1)} | {row['samples']} |")
lines += ["", "阶段分位数来自 Prometheus 累计直方图桶差值，属于桶内线性插值近似。", "",
          "## 温度、功耗与限制", ""]
for node in nodes:
    lines += [f"### {node}", "", "| 阶段 | 温度 avg/P99 °C | 功耗 avg/P99 W | SM avg/P99 MHz | 利用率 avg % | thermal Active 秒 | power Active 秒 |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for row in node_phase_rows[node]:
        thermal = row["events"]["sw_thermal"]["active_seconds"] + row["events"]["hw_thermal"]["active_seconds"]
        power = row["events"]["sw_power_cap"]["active_seconds"] + row["events"]["hw_power_brake"]["active_seconds"]
        lines.append(f"| {row['phase']} | {row['temp']['avg']:.1f}/{row['temp']['p99']:.1f} | "
                     f"{row['power']['avg']:.1f}/{row['power']['p99']:.1f} | {row['sm']['avg']:.0f}/{row['sm']['p99']:.0f} | "
                     f"{row['utilization']['avg']:.1f} | {thermal} | {power} |")
    lines.append("")
lines += ["## 冷却", "", "| 节点 | 空载均温 | +2°C 目标 | 10s | 30s | 60s | 5m | 10m | 15m | 20m | 30m | 达标并保持 60s |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
for node in nodes:
    row = cool_checks[node]
    checks = [number(row["checks"][key]) for key in ("10s", "30s", "60s", "5m", "10m", "15m", "20m", "30m")]
    recovered = "未在 30 分钟内" if row["seconds_to_target_for_60s"] is None else f"{row['seconds_to_target_for_60s']} 秒"
    lines.append(f"| {node} | {row['idle_mean']:.1f} | {row['target']:.1f} | " + " | ".join(checks) + f" | {recovered} |")
lines += [
    "", "空载均温取部署前最近 15 分钟；冷却从最后请求结束起算，清理发生在最后请求结束后约 42 秒。",
    "", "## 退出码与最终状态", "",
    "- `smoke_exit=1`：三项 smoke 均通过；`run.py` 随后对无 decode 结果调用汇总器，返回 1。",
    "- `baseline_exit=1`：完整结果已生成，但汇总器因 `capacity_limited=true` 标为 INVALID。",
    "- `cleanup_exit=0`：LWS 缩容到 0，两个 Pod 退出，测试客户端容器删除；未恢复任何推理服务。",
    "- 编排器工作退出码 `1` 来自 baseline 的原始有效性标记，不是部署、采样或清理失败。",
    "", "## 口径限制", "",
    "- 室温约 24°C、外置风扇关闭是计划中的用户报告假设，本轮未实测进风温度或风扇状态。",
    "- 两端驱动版本不同；温度或频率变化不能单独证明热降频，事件结论以 Active 和 duration 增量为准。",
    "- 单次压测不能推断散热改造收益；本报告不外推 10% 收益。",
    "- 本轮不发布、不推送；所有原始记录保留在当前目录。",
]
(run_dir / "REPORT.md").write_text("\n".join(lines) + "\n")

# One-minute series for the required dual-axis figure, including startup and cooldown.
plot_start = formal_start - dt.timedelta(minutes=6)
plot_end = cleanup_time + dt.timedelta(minutes=30)
plot_minutes = int((plot_end - plot_start).total_seconds() // 60)
series = {node: {"temp": []} for node in nodes}
output_series = []
for minute in range(plot_minutes):
    start = plot_start + dt.timedelta(minutes=minute)
    end = start + dt.timedelta(minutes=1)
    selected = metric_window(start, end)
    if len(selected) >= 2:
        elapsed = (selected[-1][0] - selected[0][0]).total_seconds()
        first_value = metric_value(selected[0][1], "vllm:generation_tokens_total")
        last_value = metric_value(selected[-1][1], "vllm:generation_tokens_total")
        output_series.append((last_value - first_value) / elapsed
                             if first_value is not None and last_value is not None and elapsed else None)
    else:
        output_series.append(None)
    stamp = int(start.timestamp())
    for node in nodes:
        series[node]["temp"].append(netdata[node]["nvidia_smi.gpu0_temperature"].get(stamp, {}).get("temp"))


def svg_points(values, width, height, low, high):
    points = []
    for index, value in enumerate(values):
        if value is None:
            continue
        x = index * width / max(1, len(values) - 1)
        y = height - (value - low) / (high - low or 1) * height
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


width, height = 1200, 620
left, top, plot_width, plot_height = 80, 70, 1020, 430
all_temperatures = [value for node in nodes for value in series[node]["temp"] if value is not None]
temp_low = math.floor(min(all_temperatures) / 5) * 5
temp_high = math.ceil(max(all_temperatures) / 5) * 5
tps_values = [value for value in output_series if value is not None]
tps_high = math.ceil(max(tps_values) / 100) * 100
colors = {"spark-b4fd": "#ef4444", "spark-189a": "#f59e0b", "tps": "#3b82f6"}
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
       '<rect width="100%" height="100%" fill="#ffffff"/>',
       '<style>text{font-family:system-ui,sans-serif;fill:#111827}.axis{font-size:12px}.title{font-size:18px;font-weight:700}</style>',
       f'<text x="{left}" y="32" class="title">双机 GPU 温度与总输出吞吐（ctx=0，C32，512 tokens）</text>',
       f'<rect x="{left}" y="{top}" width="{plot_width}" height="{plot_height}" fill="#f9fafb" stroke="#9ca3af"/>']
for index in range(6):
    fraction = index / 5
    y = top + plot_height - fraction * plot_height
    temperature = temp_low + fraction * (temp_high - temp_low)
    tps = fraction * tps_high
    svg.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" class="axis">{temperature:.0f}°C</text>')
    svg.append(f'<text x="{left + plot_width + 10}" y="{y + 4:.1f}" class="axis">{tps:.0f} tok/s</text>')
for node in nodes:
    svg.append(f'<polyline points="{svg_points(series[node]["temp"], plot_width, plot_height, temp_low, temp_high)}" '
               f'fill="none" stroke="{colors[node]}" stroke-width="2" transform="translate({left},{top})"/>')
svg.append(f'<polyline points="{svg_points(output_series, plot_width, plot_height, 0, tps_high)}" fill="none" '
           f'stroke="{colors["tps"]}" stroke-width="2" transform="translate({left},{top})"/>')
event_marks = (("部署", dt.datetime.fromisoformat("2026-12-16T19:28:59-05:00")),
               ("ready", formal_start), ("最后请求", last_request_end), ("清理", cleanup_time))
for label, stamp in event_marks:
    x = left + (stamp - plot_start).total_seconds() / (plot_end - plot_start).total_seconds() * plot_width
    svg.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_height}" stroke="#6b7280" stroke-dasharray="5 5"/>')
    svg.append(f'<text x="{x + 4:.1f}" y="{top + 16}" class="axis">{label}</text>')
legend_y = top + plot_height + 38
for index, (label, color) in enumerate((("spark-b4fd 温度", colors["spark-b4fd"]),
                                         ("spark-189a 温度", colors["spark-189a"]),
                                         ("总输出 tok/s", colors["tps"]))):
    x = left + index * 230
    svg.append(f'<line x1="{x}" y1="{legend_y}" x2="{x + 30}" y2="{legend_y}" stroke="{color}" stroke-width="3"/>')
    svg.append(f'<text x="{x + 38}" y="{legend_y + 4}" class="axis">{label}</text>')
svg.append(f'<text x="{left}" y="{height - 18}" class="axis">时间：{plot_start.isoformat()} 至 {plot_end.isoformat()}</text>')
svg.append("</svg>")
(run_dir / "decode-thermal-dual-axis.svg").write_text("\n".join(svg) + "\n")

image = Image.new("RGB", (width, height), "white")
draw = ImageDraw.Draw(image)
font = ImageFont.load_default()
draw.text((left, 24), "Dual GB10 GPU temperature and total output throughput", fill="#111827", font=font)
draw.rectangle((left, top, left + plot_width, top + plot_height), fill="#f9fafb", outline="#9ca3af")
for index in range(6):
    fraction = index / 5
    y = top + plot_height - fraction * plot_height
    draw.line((left, y, left + plot_width, y), fill="#e5e7eb")
    draw.text((left - 55, y - 6), f"{temp_low + fraction * (temp_high - temp_low):.0f}C", fill="#111827", font=font)
    draw.text((left + plot_width + 8, y - 6), f"{fraction * tps_high:.0f} tok/s", fill="#111827", font=font)


def image_points(values, low, high):
    points = []
    for index, value in enumerate(values):
        if value is None:
            continue
        x = left + index * plot_width / max(1, len(values) - 1)
        y = top + plot_height - (value - low) / (high - low or 1) * plot_height
        points.append((x, y))
    return points


for node in nodes:
    points = image_points(series[node]["temp"], temp_low, temp_high)
    if len(points) > 1:
        draw.line(points, fill=colors[node], width=2)
points = image_points(output_series, 0, tps_high)
if len(points) > 1:
    draw.line(points, fill=colors["tps"], width=2)
for label, stamp in event_marks:
    x = left + (stamp - plot_start).total_seconds() / (plot_end - plot_start).total_seconds() * plot_width
    draw.line((x, top, x, top + plot_height), fill="#6b7280", width=1)
    draw.text((x + 4, top + 4), label.encode("ascii", "ignore").decode(), fill="#374151", font=font)
for index, (label, color) in enumerate((("spark-b4fd temp", colors["spark-b4fd"]),
                                         ("spark-189a temp", colors["spark-189a"]),
                                         ("total output tok/s", colors["tps"]))):
    x = left + index * 240
    draw.line((x, legend_y, x + 30, legend_y), fill=color, width=3)
    draw.text((x + 38, legend_y - 6), label, fill="#111827", font=font)
draw.text((left, height - 28), f"{plot_start.isoformat()} to {plot_end.isoformat()}", fill="#111827", font=font)
image.save(run_dir / "decode-thermal-dual-axis.png")
print(json.dumps({"early_tps": early_tps, "late_tps": late_tps,
                  "decay": summary["equal_30m_windows"]["decay_rate"]}, ensure_ascii=False))
