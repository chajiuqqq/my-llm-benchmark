#!/usr/bin/env python3
import csv
import datetime as dt
import json
import math
import pathlib
import re

run_dir = pathlib.Path(__file__).resolve().parent
formal_start = dt.datetime.fromisoformat("2026-12-16T09:20:06-05:00")
formal_end = formal_start + dt.timedelta(seconds=7200)
phases = [
    ("0-15", 0, 900),
    ("15-30", 900, 1800),
    ("30-60", 1800, 3600),
    ("60-90", 3600, 5400),
    ("90-120", 5400, 7200),
]


def mean(values):
    values = [value for value in values if value is not None]
    return sum(values) / len(values) if values else None


def percentile(values, fraction):
    values = sorted(value for value in values if value is not None)
    if not values:
        return None
    index = (len(values) - 1) * fraction
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return values[lower]
    return values[lower] + (values[upper] - values[lower]) * (index - lower)


def load_netdata(node, chart):
    rows = {}
    for path in sorted((run_dir / "netdata").glob(f"{node}__{chart}__*.json")):
        payload = json.loads(path.read_text())
        labels = payload["labels"]
        for row in payload["data"]:
            timestamp = int(row[0])
            rows[timestamp] = {labels[index]: row[index] for index in range(1, len(labels))}
    return rows


def metric_value(metrics, name, include=None):
    found = []
    for line in metrics:
        if line.startswith("#") or not line.startswith(name + "{"):
            continue
        if include and not all(token in line for token in include):
            continue
        match = re.search(r"\}\s+([0-9.eE+-]+)$", line)
        if match:
            found.append(float(match.group(1)))
    return sum(found) if found else None


def histogram(metrics, name):
    buckets = {}
    for line in metrics:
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
            bucket_count = count - previous_count
            inside = (target - previous_count) / bucket_count if bucket_count else 0.0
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

phase_rows = []
for name, start_offset, end_offset in phases:
    start = formal_start + dt.timedelta(seconds=start_offset)
    end = formal_start + dt.timedelta(seconds=end_offset)
    selected = [(stamp, lines) for stamp, lines in metrics if start <= stamp < end]
    if not selected:
        continue
    first = selected[0][1]
    last = selected[-1][1]
    elapsed = (selected[-1][0] - selected[0][0]).total_seconds()
    prompt = metric_value(last, "vllm:prompt_tokens_total")
    prompt_start = metric_value(first, "vllm:prompt_tokens_total")
    generation = metric_value(last, "vllm:generation_tokens_total")
    generation_start = metric_value(first, "vllm:generation_tokens_total")
    success = sum(value for value in [
        metric_value(last, "vllm:request_success_total", ['finished_reason="stop"']),
        metric_value(last, "vllm:request_success_total", ['finished_reason="length"']),
    ] if value is not None)
    success_start = sum(value for value in [
        metric_value(first, "vllm:request_success_total", ['finished_reason="stop"']),
        metric_value(first, "vllm:request_success_total", ['finished_reason="length"']),
    ] if value is not None)
    phase_rows.append({
        "phase": name,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "samples": len(selected),
        "coverage": elapsed / (end_offset - start_offset),
        "input_tps": (prompt - prompt_start) / elapsed,
        "output_tps": (generation - generation_start) / elapsed,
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

netdata = {}
netdata_coverage = {}
for node in ("spark-b4fd", "spark-189a"):
    node_data = {}
    for chart in (
        "nvidia_smi.gpu0_temperature", "nvidia_smi.gpu0_clocks",
        "nvidia_smi.gpu0_gpu_utilization", "gpu_power.gpu0_power",
        "gpu_clock_events.gpu0_active", "gpu_clock_events.gpu0_duration",
        "gpu_clock_events.gpu0_temperature_limit",
    ):
        node_data[chart] = load_netdata(node, chart)
    node_phases = []
    for name, start_offset, end_offset in phases:
        start_epoch = int((formal_start + dt.timedelta(seconds=start_offset)).timestamp())
        end_epoch = int((formal_start + dt.timedelta(seconds=end_offset)).timestamp())
        row = {"phase": name}
        for chart, dimension in (
            ("nvidia_smi.gpu0_temperature", "temp"),
            ("nvidia_smi.gpu0_clocks", "sm"),
            ("nvidia_smi.gpu0_gpu_utilization", "utilization"),
            ("gpu_power.gpu0_power", "power"),
            ("gpu_clock_events.gpu0_temperature_limit", "tlimit"),
        ):
            values = [node_data[chart].get(stamp, {}).get(dimension) for stamp in range(start_epoch, end_epoch)]
            values = [value for value in values if isinstance(value, (int, float))]
            row[dimension] = {
                "samples": len(values),
                "avg": mean(values),
                "p50": percentile(values, 0.5),
                "p99": percentile(values, 0.99),
                "max": max(values) if values else None,
            }
        active = node_data["gpu_clock_events.gpu0_active"]
        duration = node_data["gpu_clock_events.gpu0_duration"]
        events = {}
        for dimension in ("sw_thermal", "hw_thermal", "sw_power_cap", "hw_slowdown", "hw_power_brake"):
            active_values = [active.get(stamp, {}).get(dimension) for stamp in range(start_epoch, end_epoch)]
            active_values = [value for value in active_values if isinstance(value, (int, float))]
            duration_values = [duration.get(stamp, {}).get(dimension) for stamp in range(start_epoch, end_epoch)]
            duration_values = [value for value in duration_values if isinstance(value, (int, float))]
            events[dimension] = {
                "active_seconds": sum(1 for value in active_values if value),
                "duration_start": duration_values[0] if duration_values else None,
                "duration_end": duration_values[-1] if duration_values else None,
                "duration_delta": duration_values[-1] - duration_values[0] if len(duration_values) > 1 else None,
            }
        row["events"] = events
        node_phases.append(row)
    netdata[node] = node_phases
    coverage = {}
    formal_start_epoch = int(formal_start.timestamp())
    formal_end_epoch = int(formal_end.timestamp())
    expected_seconds = formal_end_epoch - formal_start_epoch + 1
    for chart, rows in node_data.items():
        valid_epochs = 0
        for stamp in range(formal_start_epoch, formal_end_epoch + 1):
            values = rows.get(stamp, {})
            if any(isinstance(value, (int, float)) for value in values.values()):
                valid_epochs += 1
        coverage[chart] = {
            "valid_epochs": valid_epochs,
            "expected_seconds": expected_seconds,
            "coverage": valid_epochs / expected_seconds,
            "first_epoch": min(rows) if rows else None,
            "last_epoch": max(rows) if rows else None,
        }
    netdata_coverage[node] = coverage

benchmark = json.loads((run_dir / "remote-run/results-baseline/baseline-32k.json").read_text())
result = benchmark["results"][0]
early = phase_rows[0]["input_tps"]
late = phase_rows[-1]["input_tps"]
summary = {
    "formal_window": {
        "start": formal_start.isoformat(),
        "end": formal_end.isoformat(),
        "source": "baseline-32k.json event_log ready C=32",
    },
    "validity": {
        "status": "INVALID for benchmark comparison",
        "reason": "capacity_limited=true; underfilled=true; effective concurrency <95% of target",
        "effective_concurrency": result["effective_concurrency"],
        "target_concurrency": result["concurrency"],
        "avg_queue_reqs": result["avg_queue_reqs"],
        "warmup_timed_out": result["warmup_timed_out"],
        "request_errors": result["num_errors"],
    },
    "client": {
        "measurement_seconds": result["measurement_seconds"],
        "aggregate_output_tps": result["aggregate_tps"],
        "output_tps_per_user_avg": result["output_tps_per_user_avg"],
        "ttft_p50": result["ttft_p50"],
        "ttft_p99": result["ttft_p99"],
        "request_latency_p50": result["request_latency_p50"],
        "request_latency_p99": result["request_latency_p99"],
        "completed_requests": result["completed_request_count"],
    },
    "input_decay": {
        "early_0_15_input_tps": early,
        "late_90_120_input_tps": late,
        "decay_rate": 1 - late / early if early else None,
    },
    "phases": phase_rows,
    "netdata": netdata,
    "netdata_coverage": netdata_coverage,
}
(run_dir / "analysis.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")

lines = [
    "# 实验 A 内部复盘",
    "",
    "## 结论",
    "",
    f"- 正式窗口：`{formal_start.isoformat()}` 至 `{formal_end.isoformat()}`，来源为客户端 `event_log` 的 `ready C=32`。",
    f"- 客户端完整运行 `{result['measurement_seconds']:.2f}` 秒，输出 `{result['aggregate_tps']:.2f}` tok/s，单用户 `{result['output_tps_per_user_avg']:.2f}` tok/s，TTFT P50/P99 `{result['ttft_p50']:.2f}/{result['ttft_p99']:.2f}` 秒，请求延迟 P50/P99 `{result['request_latency_p50']:.2f}/{result['request_latency_p99']:.2f}` 秒。",
    f"- 正式窗口内平均有效并发 `{result['effective_concurrency']:.1f}/{result['concurrency']}`，平均排队 `{result['avg_queue_reqs']:.1f}`；warmup 未超时，请求错误 `{result['num_errors']}`。",
    "- 该格对 benchmark 汇总仍为 INVALID：客户端判定 `capacity_limited=true`、`underfilled=true`，有效并发低于目标的 95%。原始吞吐和延迟只用于本轮热行为分析，不能作为完整 C32 性能结论。",
    f"- 服务输入吞吐从 0–15 分钟 `{early:.1f}` tok/s 到 90–120 分钟 `{late:.1f}` tok/s，衰减率 `{summary['input_decay']['decay_rate'] * 100:.2f}%`。",
    "",
    "## 阶段",
    "",
    "| 阶段 | 输入 tok/s | 输出 tok/s | running | waiting | KV P50 | KV P99 | TTFT P50/P99 秒 | TPOT P50/P99 秒 | 延迟 P50/P99 秒 | 样本 |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for row in phase_rows:
    kv_p50 = "—" if row["kv_cache_p50"] is None else f"{row['kv_cache_p50']:.4f}"
    kv_p99 = "—" if row["kv_cache_p99"] is None else f"{row['kv_cache_p99']:.4f}"
    def pair(prefix, digits):
        p50 = row[f"{prefix}_p50_approx"]
        p99 = row[f"{prefix}_p99_approx"]
        return f"{p50:.{digits}f}/{p99:.{digits}f}" if p50 is not None and p99 is not None else "—"
    lines.append(
        f"| {row['phase']} | {row['input_tps']:.1f} | {row['output_tps']:.2f} | "
        f"{row['running_avg']:.2f} | {row['waiting_avg']:.2f} | {kv_p50} | "
        f"{kv_p99} | {pair('ttft', 2)} | {pair('tpot', 3)} | "
        f"{pair('latency', 1)} | {row['samples']} |"
    )
lines += [
    "",
    "阶段延迟分位数由 Prometheus 累计直方图桶计数差值线性插值得到，是桶上界近似；全窗口精确客户端分位数见结论。",
    "",
    "## 温度、功耗与限制事件",
    "",
]
for node, rows in netdata.items():
    lines.append(f"### {node}")
    lines.append("")
    lines.append("| 阶段 | 温度 avg/P99 °C | 功耗 avg/P99 W | SM avg/P99 MHz | 利用率 avg % | 热限制 Active 秒 | 功耗限制 Active 秒 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for row in rows:
        thermal = row["events"]["sw_thermal"]["active_seconds"] + row["events"]["hw_thermal"]["active_seconds"]
        power = row["events"]["sw_power_cap"]["active_seconds"] + row["events"]["hw_power_brake"]["active_seconds"]
        lines.append(
            f"| {row['phase']} | {row['temp']['avg']:.1f}/{row['temp']['p99']:.1f} | "
            f"{row['power']['avg']:.1f}/{row['power']['p99']:.1f} | {row['sm']['avg']:.0f}/{row['sm']['p99']:.0f} | "
            f"{row['utilization']['avg']:.1f} | {thermal} | {power} |"
        )
    lines.append("")
lines += [
    "## 退出码与恢复",
    "",
    "- `smoke_exit=1`：smoke 三项均通过；编排器随后调用只适用于 decode 的 `summarize.py`，因无 decode 结果返回 1。",
    "- `baseline_exit=1`：正式结果生成，但有效并发不足触发 INVALID。",
    "- `teardown_exit=1`：启动时残留旧编排器与新 systemd 编排器发生删除竞态；新进程收到 `NotFound` 后把变量置为 1。结束时删除实际成功，但该变量未被重置，因此最终记录仍为 1；不是 10 分钟 Pod 清空超时。",
    "- `restore_exit=0`：原 8192 上下文、2 槽位服务恢复，两个 Pod Ready，`/health` 通过；测试客户端容器已清理。",
    "",
    "## 口径限制",
    "",
    "- 室温 24°C 和外置风扇关闭为用户报告值，不是进风实测。",
    "- 两端驱动版本不同；温度和频率本身不能证明热降频，事件判定以 Netdata Active 与累计 Duration 增量为准。",
    "- 本轮不能证明外置风扇或降温改造收益；10% 仅作为后续配对实验目标。",
]
lines += [
    "",
    "## Netdata 有效点覆盖",
    "",
    "覆盖率按正式窗口 7201 个 epoch 统计；任一维度有数值即计为该秒有效。功耗图表为 2 秒更新，覆盖率约 50% 属预期。",
    "",
    "| 节点 | 图表 | 有效点 | 期望点 | 覆盖率 |",
    "|---|---|---:|---:|---:|",
]
for node, charts in netdata_coverage.items():
    for chart, row in charts.items():
        lines.append(f"| {node} | `{chart}` | {row['valid_epochs']} | {row['expected_seconds']} | {row['coverage'] * 100:.2f}% |")
lines += [
    "",
    "## 累计限制计数器增量",
    "",
    "Duration 为驱动加载起累计秒数；下表仅报告正式窗口首末差值。`hw_slowdown` 在原始图表中无数值时留空，不按 0 处理。",
    "",
    "| 节点 | 阶段 | sw_thermal | hw_thermal | sw_power_cap | hw_slowdown | hw_power_brake |",
    "|---|---|---:|---:|---:|---:|---:|",
]
for node, rows in netdata.items():
    for row in rows:
        cells = []
        for dimension in ("sw_thermal", "hw_thermal", "sw_power_cap", "hw_slowdown", "hw_power_brake"):
            delta = row["events"][dimension]["duration_delta"]
            cells.append("—" if delta is None else f"{delta:.3f}")
        lines.append(f"| {node} | {row['phase']} | " + " | ".join(cells) + " |")
(run_dir / "REPORT.md").write_text("\n".join(lines) + "\n")


def points(values, width, height, minimum=None, maximum=None):
    values = [value for value in values if value is not None]
    if not values:
        return ""
    low = min(values) if minimum is None else minimum
    high = max(values) if maximum is None else maximum
    span = high - low or 1
    result = []
    for index, value in enumerate(values):
        x = index * width / max(1, len(values) - 1)
        y = height - (value - low) / span * height
        result.append(f"{x:.1f},{y:.1f}")
    return " ".join(result)


def chart_panel(title, series, x, y, width=520, height=170):
    parts = [f'<text x="{x}" y="{y}" class="title">{title}</text>']
    for offset, (label, values, color) in enumerate(series):
        panel_y = y + 20 + offset * (height + 28)
        valid = [value for value in values if value is not None]
        if not valid:
            continue
        low, high = min(valid), max(valid)
        parts.append(f'<rect x="{x}" y="{panel_y}" width="{width}" height="{height}" class="plot"/>')
        parts.append(f'<polyline points="{points(values, width, height, low, high)}" fill="none" stroke="{color}" stroke-width="1.5" transform="translate({x},{panel_y})"/>')
        parts.append(f'<text x="{x}" y="{panel_y - 4}" class="label">{label}: min {low:.2f}, max {high:.2f}</text>')
    return "\n".join(parts)


minutes = list(range(120))
input_series = []
output_series = []
for minute in minutes:
    start = formal_start + dt.timedelta(minutes=minute)
    end = start + dt.timedelta(minutes=1)
    selected = [(stamp, lines) for stamp, lines in metrics if start <= stamp < end]
    if len(selected) < 2:
        input_series.append(None)
        output_series.append(None)
        continue
    elapsed = (selected[-1][0] - selected[0][0]).total_seconds()
    input_series.append((metric_value(selected[-1][1], "vllm:prompt_tokens_total") - metric_value(selected[0][1], "vllm:prompt_tokens_total")) / elapsed)
    output_series.append((metric_value(selected[-1][1], "vllm:generation_tokens_total") - metric_value(selected[0][1], "vllm:generation_tokens_total")) / elapsed)

series = {
    "temperature": [], "power": [], "sm": [], "utilization": [], "thermal": [], "power_limit": []
}
for minute in minutes:
    stamp = int((formal_start + dt.timedelta(minutes=minute)).timestamp())
    for node in ("spark-b4fd", "spark-189a"):
        temperature = load_netdata(node, "nvidia_smi.gpu0_temperature").get(stamp, {}).get("temp")
        power = load_netdata(node, "gpu_power.gpu0_power").get(stamp, {}).get("power")
        sm = load_netdata(node, "nvidia_smi.gpu0_clocks").get(stamp, {}).get("sm")
        utilization = load_netdata(node, "nvidia_smi.gpu0_gpu_utilization").get(stamp, {}).get("utilization")
        active = load_netdata(node, "gpu_clock_events.gpu0_active").get(stamp, {})
        series["temperature"].append(temperature)
        series["power"].append(power)
        series["sm"].append(sm)
        series["utilization"].append(utilization)
        series["thermal"].append(sum(1 for key in ("sw_thermal", "hw_thermal") if active.get(key)))
        series["power_limit"].append(sum(1 for key in ("sw_power_cap", "hw_power_brake") if active.get(key)))

phase_input = [row["input_tps"] for row in phase_rows]
phase_ttft = [row["ttft_p50_approx"] for row in phase_rows]
phase_latency = [row["latency_p50_approx"] for row in phase_rows]

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="1640" viewBox="0 0 1160 1640">
<style>
text {{ font-family: system-ui, sans-serif; fill: #e5e7eb; }} .title {{ font-size: 17px; font-weight: 700; }} .label {{ font-size: 12px; fill: #9ca3af; }} .plot {{ fill: #111827; stroke: #374151; }}
</style>
<rect width="1160" height="1640" fill="#030712"/>
<text x="30" y="35" class="title">实验 A · GB10 双机 · 32K C32 · 7200 秒 · 外置风扇关闭（用户报告室温 24°C）</text>
<text x="30" y="58" class="label">正式窗口 {formal_start.isoformat()} 至 {formal_end.isoformat()} · 平均有效并发 {result['effective_concurrency']:.1f}/32 · benchmark 状态 INVALID</text>
{chart_panel("服务输入 / 输出吞吐（分钟差分）", [("输入 tok/s", input_series, "#60a5fa"), ("输出 tok/s", output_series, "#34d399")], 30, 90)}
{chart_panel("两节点 GPU 温度（°C）", [("spark-b4fd", series["temperature"][0::2], "#f87171"), ("spark-189a", series["temperature"][1::2], "#fb923c")], 590, 90)}
{chart_panel("两节点 GPU 功耗（W）", [("spark-b4fd", series["power"][0::2], "#f87171"), ("spark-189a", series["power"][1::2], "#fb923c")], 30, 480)}
{chart_panel("两节点 SM 时钟（MHz）", [("spark-b4fd", series["sm"][0::2], "#f87171"), ("spark-189a", series["sm"][1::2], "#fb923c")], 590, 480)}
{chart_panel("两节点 GPU 利用率（%）", [("spark-b4fd", series["utilization"][0::2], "#f87171"), ("spark-189a", series["utilization"][1::2], "#fb923c")], 30, 870)}
{chart_panel("限制事件 Active 数（两节点合计）", [("thermal", series["thermal"], "#ef4444"), ("power", series["power_limit"], "#eab308")], 590, 870)}
{chart_panel("阶段对照：输入 tok/s", [("0-15 / 15-30 / 30-60 / 60-90 / 90-120", phase_input, "#60a5fa")], 30, 1260)}
{chart_panel("阶段对照：TTFT P50 / 请求延迟 P50（秒）", [("TTFT P50", phase_ttft, "#a78bfa"), ("请求延迟 P50", phase_latency, "#f472b6")], 590, 1260)}
</svg>
'''
(run_dir / "thermal-a.svg").write_text(svg)
print(json.dumps(summary["input_decay"], ensure_ascii=False))
