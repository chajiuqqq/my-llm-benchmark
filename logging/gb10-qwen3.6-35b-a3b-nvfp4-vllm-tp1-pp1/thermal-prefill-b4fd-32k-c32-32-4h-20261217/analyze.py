#!/usr/bin/env python3
"""Build the internal review for the spark-b4fd 32k/32/C32 thermal run."""
import csv
import datetime as dt
import json
import math
import pathlib
import re

from PIL import Image, ImageDraw, ImageFont

run_dir = pathlib.Path(__file__).resolve().parent
timezone = dt.timezone(dt.timedelta(hours=8))
test_start = dt.datetime.fromisoformat("2026-12-17T17:43:25+08:00")
cell_start = dt.datetime.fromisoformat("2026-12-17T17:47:23+08:00")
formal_start = dt.datetime.fromisoformat("2026-12-17T18:17:24+08:00")
formal_end = dt.datetime.fromisoformat("2026-12-17T22:17:24+08:00")
last_request_end = dt.datetime.fromisoformat("2026-12-17T22:17:54+08:00")
cleanup_time = dt.datetime.fromisoformat("2026-12-17T22:18:04+08:00")
cool_end = dt.datetime.fromisoformat("2026-12-17T22:48:04+08:00")
charts = {
    "nvidia_smi.gpu0_temperature": "temp",
    "nvidia_smi.gpu0_clocks": "sm",
    "nvidia_smi.gpu0_gpu_utilization": "utilization",
    "gpu_power.gpu0_power": "power",
    "gpu_clock_events.gpu0_temperature_limit": "tlimit",
}
event_dimensions = (
    "sw_thermal",
    "hw_thermal",
    "sw_power_cap",
    "hw_slowdown",
    "hw_power_brake",
)
windows = (
    ("first_30m", 0, 1800),
    ("middle", 1800, 12600),
    ("last_30m", 12600, 14400),
    ("formal", 0, 14400),
)


def epoch(value):
    return int(value.timestamp())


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


def load_netdata(chart):
    rows = {}
    for path in (run_dir / "netdata").glob(f"*__{chart}__*.json"):
        payload = json.loads(path.read_text())
        labels = payload["labels"]
        for row in payload["data"]:
            rows[int(row[0])] = {labels[index]: row[index] for index in range(1, len(labels))}
    return rows


def values_at(rows, dimension, start, end):
    return [rows.get(stamp, {}).get(dimension) for stamp in range(start, end)]


def numeric(values):
    return [value for value in values if isinstance(value, (int, float))]


def metric_value(lines, name, include=()):
    found = []
    for line in lines:
        if not line.startswith(name + "{"):
            continue
        if include and not all(token in line for token in include):
            continue
        match = re.search(r"\}\s+([0-9.eE+-]+)$", line)
        if match:
            found.append(float(match.group(1)))
    return sum(found) if found else None


def load_metrics():
    rows = []
    timestamp = None
    lines = []
    for line in (run_dir / "metrics.log").read_text(errors="replace").splitlines():
        if line.startswith("20"):
            if timestamp is not None:
                rows.append((timestamp, lines))
            try:
                timestamp = dt.datetime.fromisoformat(line)
            except ValueError:
                timestamp = None
            lines = []
        elif timestamp is not None:
            lines.append(line)
    if timestamp is not None:
        rows.append((timestamp, lines))
    return sorted(rows, key=lambda item: item[0])


def metric_window(metrics, start, end):
    return [(stamp, lines) for stamp, lines in metrics if start <= stamp < end]


def counter_delta(selected, name, include=()):
    if len(selected) < 2:
        return None
    first = metric_value(selected[0][1], name, include)
    last = metric_value(selected[-1][1], name, include)
    if first is None or last is None:
        return None
    return last - first


netdata = {chart: load_netdata(chart) for chart in (
    *charts,
    "gpu_clock_events.gpu0_active",
    "gpu_clock_events.gpu0_duration",
)}
metrics = load_metrics()
benchmark = json.loads((run_dir / "result.json").read_text())
result = benchmark["results"][0]

window_rows = []
for name, start_offset, end_offset in windows:
    start = formal_start + dt.timedelta(seconds=start_offset)
    end = formal_start + dt.timedelta(seconds=end_offset)
    start_epoch = epoch(start)
    end_epoch = epoch(end)
    selected = metric_window(metrics, start, end)
    elapsed = (selected[-1][0] - selected[0][0]).total_seconds() if len(selected) > 1 else None
    row = {
        "window": name,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "metric_samples": len(selected),
        "metric_elapsed_seconds": elapsed,
        "input_tps": counter_delta(selected, "vllm:prompt_tokens_total") / elapsed if elapsed else None,
        "output_tps": counter_delta(selected, "vllm:generation_tokens_total") / elapsed if elapsed else None,
        "completed_requests": counter_delta(selected, "vllm:request_success_total", ('finished_reason="length"',)),
        "running_avg": mean([metric_value(lines, "vllm:num_requests_running") for _, lines in selected]),
        "waiting_avg": mean([metric_value(lines, "vllm:num_requests_waiting") for _, lines in selected]),
        "kv_cache_avg": mean([metric_value(lines, "vllm:kv_cache_usage_perc") for _, lines in selected]),
        "preemptions_delta": counter_delta(selected, "vllm:num_preemptions_total"),
        "errors_delta": counter_delta(selected, "vllm:request_success_total", ('finished_reason="error"',)),
    }
    for chart, dimension in charts.items():
        values = numeric(values_at(netdata[chart], dimension, start_epoch, end_epoch))
        row[dimension] = {
            "samples": len(values),
            "avg": mean(values),
            "p50": percentile(values, 0.5),
            "p99": percentile(values, 0.99),
            "min": min(values) if values else None,
            "max": max(values) if values else None,
        }
    row["events"] = {}
    for dimension in event_dimensions:
        active = numeric(values_at(netdata["gpu_clock_events.gpu0_active"], dimension, start_epoch, end_epoch))
        duration = numeric(values_at(netdata["gpu_clock_events.gpu0_duration"], dimension, start_epoch, end_epoch))
        row["events"][dimension] = {
            "active_seconds": sum(1 for value in active if value),
            "duration_delta": duration[-1] - duration[0] if len(duration) > 1 else None,
            "duration_samples": len(duration),
        }
    window_rows.append(row)


formal_start_epoch = epoch(formal_start)
formal_end_epoch = epoch(formal_end)
coverage = {}
for chart, rows in netdata.items():
    expected = formal_end_epoch - formal_start_epoch
    valid = sum(
        1
        for stamp in range(formal_start_epoch, formal_end_epoch)
        if any(isinstance(value, (int, float)) for value in rows.get(stamp, {}).values())
    )
    coverage[chart] = {
        "valid_epochs": valid,
        "expected_epochs": expected,
        "coverage": valid / expected,
        "first_epoch": min(rows),
        "last_epoch": max(rows),
    }

formal_temperature = netdata["nvidia_smi.gpu0_temperature"]
peak_candidates = [
    (stamp, row.get("temp"))
    for stamp, row in formal_temperature.items()
    if formal_start_epoch <= stamp < formal_end_epoch and isinstance(row.get("temp"), (int, float))
]
peak_epoch, peak_temp = max(peak_candidates, key=lambda item: item[1])
peak_rows = []
for name, start_offset, end_offset in (("before_60s", -60, 0), ("after_60s", 1, 61)):
    start_epoch = peak_epoch + start_offset
    end_epoch = peak_epoch + end_offset
    row = {"window": name, "start_epoch": start_epoch, "end_epoch": end_epoch}
    for chart, dimension in charts.items():
        values = numeric(values_at(netdata[chart], dimension, start_epoch, end_epoch))
        row[dimension] = {"samples": len(values), "avg": mean(values), "min": min(values) if values else None,
                         "max": max(values) if values else None}
    row["events"] = {}
    for dimension in event_dimensions:
        active = numeric(values_at(netdata["gpu_clock_events.gpu0_active"], dimension, start_epoch, end_epoch))
        duration = numeric(values_at(netdata["gpu_clock_events.gpu0_duration"], dimension, start_epoch, end_epoch))
        row["events"][dimension] = {
            "active_seconds": sum(1 for value in active if value),
            "duration_delta": duration[-1] - duration[0] if len(duration) > 1 else None,
        }
    peak_rows.append(row)

idle_start_epoch = epoch(test_start) - 900
idle_end_epoch = epoch(test_start)
idle_values = numeric(values_at(formal_temperature, "temp", idle_start_epoch, idle_end_epoch))
idle_mean = mean(idle_values)
cooling_rows = []
for offset in (0, 10, 30, 60, 300, 600, 900, 1200, 1500, 1800):
    stamp = epoch(last_request_end) + offset
    power_rows = netdata["gpu_power.gpu0_power"]
    power_candidates = [
        (candidate, power_rows[candidate].get("power"))
        for candidate in range(stamp - 1, stamp + 2)
        if isinstance(power_rows.get(candidate, {}).get("power"), (int, float))
    ]
    power_stamp, power_value = min(power_candidates, key=lambda item: abs(item[0] - stamp)) if power_candidates else (None, None)
    cooling_rows.append({
        "offset_seconds": offset,
        "timestamp": dt.datetime.fromtimestamp(stamp, timezone).isoformat(),
        "gpu_temp_c": formal_temperature.get(stamp, {}).get("temp"),
        "sm_mhz": netdata["nvidia_smi.gpu0_clocks"].get(stamp, {}).get("sm"),
        "utilization_pct": netdata["nvidia_smi.gpu0_gpu_utilization"].get(stamp, {}).get("utilization"),
        "power_w": power_value,
        "power_offset_seconds": None if power_stamp is None else power_stamp - stamp,
    })
target = idle_mean + 2
recovered = None
for stamp in range(epoch(last_request_end), epoch(cool_end) - 59):
    window = [formal_temperature.get(item, {}).get("temp") for item in range(stamp, stamp + 60)]
    if len(window) == 60 and all(isinstance(value, (int, float)) and value <= target for value in window):
        recovered = stamp - epoch(last_request_end)
        break

acpi = {}
for index in range(7):
    chart = f"sensors.acpitz_{index}-acpi-0_temperature"
    rows = load_netdata(chart)
    values = numeric(values_at(rows, "temp1", formal_start_epoch, formal_end_epoch))
    peak = max(
        (
            (stamp, row.get("temp1"))
            for stamp, row in rows.items()
            if formal_start_epoch <= stamp < formal_end_epoch
            and isinstance(row.get("temp1"), (int, float))
        ),
        key=lambda item: item[1],
    )
    acpi[f"acpitz_{index}"] = {
        "samples": len(values),
        "avg": mean(values),
        "p99": percentile(values, 0.99),
        "max": peak[1],
        "max_timestamp": dt.datetime.fromtimestamp(peak[0], timezone).isoformat(),
        "coverage": len(values) / (formal_end_epoch - formal_start_epoch),
    }

summary = {
    "timeline": {
        "test_start": test_start.isoformat(),
        "cell_start": cell_start.isoformat(),
        "formal_start": formal_start.isoformat(),
        "formal_end": formal_end.isoformat(),
        "cleanup": cleanup_time.isoformat(),
        "cool_end": cool_end.isoformat(),
        "source": "result.json event_log plus result measurement_seconds",
    },
    "validity": {
        "status": "INVALID for C32 throughput comparison",
        "reason": "warmup timed out at running_reqs=4/32",
        "capacity_limited": result["capacity_limited"],
        "underfilled": result["underfilled"],
        "warmup_timed_out": result["warmup_timed_out"],
        "effective_concurrency": result["effective_concurrency"],
        "target_concurrency": result["concurrency"],
        "avg_queue_reqs": result["avg_queue_reqs"],
    },
    "client": {
        key: result[key]
        for key in (
            "measurement_seconds",
            "aggregate_tps",
            "output_tps_per_user_avg",
            "ttft_p50",
            "ttft_p99",
            "request_latency_p50",
            "request_latency_p99",
            "request_count",
            "completed_request_count",
            "num_errors",
            "input_seq_len_avg",
            "output_seq_len_avg",
            "output_seq_len_p99",
        )
    },
    "windows": window_rows,
    "peak": {
        "epoch": peak_epoch,
        "timestamp": dt.datetime.fromtimestamp(peak_epoch, timezone).isoformat(),
        "gpu_temp_c": peak_temp,
        "windows": peak_rows,
    },
    "acpi": acpi,
    "coverage": coverage,
    "cooling": {
        "idle_mean_c": idle_mean,
        "target_c": target,
        "seconds_to_target_for_60s": recovered,
        "rows": cooling_rows,
    },
}
(run_dir / "analysis.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")

with (run_dir / "window-summary.csv").open("w", newline="") as handle:
    fields = [
        "window", "start", "end", "metric_samples", "input_tps", "output_tps", "completed_requests",
        "running_avg", "waiting_avg", "temp_avg", "temp_p99", "temp_max", "sm_avg", "sm_p99",
        "utilization_avg", "power_avg", "power_p99", "tlimit_avg", "tlimit_min",
        "sw_thermal_active", "sw_thermal_duration_delta", "hw_thermal_active",
        "hw_thermal_duration_delta", "sw_power_cap_active", "sw_power_cap_duration_delta",
        "hw_power_brake_active", "hw_power_brake_duration_delta", "errors_delta", "preemptions_delta",
    ]
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    for row in window_rows:
        writer.writerow({
            "window": row["window"], "start": row["start"], "end": row["end"],
            "metric_samples": row["metric_samples"], "input_tps": row["input_tps"],
            "output_tps": row["output_tps"], "completed_requests": row["completed_requests"],
            "running_avg": row["running_avg"], "waiting_avg": row["waiting_avg"],
            "temp_avg": row["temp"]["avg"], "temp_p99": row["temp"]["p99"], "temp_max": row["temp"]["max"],
            "sm_avg": row["sm"]["avg"], "sm_p99": row["sm"]["p99"],
            "utilization_avg": row["utilization"]["avg"], "power_avg": row["power"]["avg"],
            "power_p99": row["power"]["p99"], "tlimit_avg": row["tlimit"]["avg"],
            "tlimit_min": row["tlimit"]["min"],
            "sw_thermal_active": row["events"]["sw_thermal"]["active_seconds"],
            "sw_thermal_duration_delta": row["events"]["sw_thermal"]["duration_delta"],
            "hw_thermal_active": row["events"]["hw_thermal"]["active_seconds"],
            "hw_thermal_duration_delta": row["events"]["hw_thermal"]["duration_delta"],
            "sw_power_cap_active": row["events"]["sw_power_cap"]["active_seconds"],
            "sw_power_cap_duration_delta": row["events"]["sw_power_cap"]["duration_delta"],
            "hw_power_brake_active": row["events"]["hw_power_brake"]["active_seconds"],
            "hw_power_brake_duration_delta": row["events"]["hw_power_brake"]["duration_delta"],
            "errors_delta": row["errors_delta"], "preemptions_delta": row["preemptions_delta"],
        })

with (run_dir / "acpi-second-max.csv").open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=("zone", "samples", "avg_c", "p99_c", "max_c", "max_timestamp", "coverage"))
    writer.writeheader()
    for zone, row in acpi.items():
        writer.writerow({
            "zone": zone,
            "samples": row["samples"],
            "avg_c": row["avg"],
            "p99_c": row["p99"],
            "max_c": row["max"],
            "max_timestamp": row["max_timestamp"],
            "coverage": row["coverage"],
        })

with (run_dir / "peak-window.csv").open("w", newline="") as handle:
    fields = ("window", "start_epoch", "end_epoch", "temp_avg", "temp_min", "temp_max", "sm_avg",
              "utilization_avg", "power_avg", "tlimit_avg", "sw_thermal_active", "hw_thermal_active",
              "sw_power_cap_active", "hw_power_brake_active")
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    for row in peak_rows:
        writer.writerow({
            "window": row["window"], "start_epoch": row["start_epoch"], "end_epoch": row["end_epoch"],
            "temp_avg": row["temp"]["avg"], "temp_min": row["temp"]["min"], "temp_max": row["temp"]["max"],
            "sm_avg": row["sm"]["avg"], "utilization_avg": row["utilization"]["avg"],
            "power_avg": row["power"]["avg"], "tlimit_avg": row["tlimit"]["avg"],
            "sw_thermal_active": row["events"]["sw_thermal"]["active_seconds"],
            "hw_thermal_active": row["events"]["hw_thermal"]["active_seconds"],
            "sw_power_cap_active": row["events"]["sw_power_cap"]["active_seconds"],
            "hw_power_brake_active": row["events"]["hw_power_brake"]["active_seconds"],
        })

with (run_dir / "cooling.csv").open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(cooling_rows[0]))
    writer.writeheader()
    writer.writerows(cooling_rows)

with (run_dir / "coverage.csv").open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=("chart", "valid_epochs", "expected_epochs", "coverage", "first_epoch", "last_epoch"))
    writer.writeheader()
    for chart, row in coverage.items():
        writer.writerow({"chart": chart, **row})


def number(value, digits=1):
    return "—" if value is None else f"{value:.{digits}f}"


first = next(row for row in window_rows if row["window"] == "first_30m")
last = next(row for row in window_rows if row["window"] == "last_30m")
formal = next(row for row in window_rows if row["window"] == "formal")
output_change = (last["output_tps"] / first["output_tps"] - 1) * 100
input_change = (last["input_tps"] / first["input_tps"] - 1) * 100
lines = [
    "# spark-b4fd 32K 输入 / 32 输出 / C32 四小时热复盘（内部）",
    "",
    "## 结论",
    "",
    f"- 正式计时窗口为 `{formal_start.isoformat()}` 至 `{formal_end.isoformat()}`，来自 `result.json` 的 C32 warmup timeout 与 `measurement_seconds={result['measurement_seconds']:.3f}`；客户端 `cell done` 为 `{last_request_end.isoformat()}`，部署、预热、收尾和清理另计。",
    f"- 客户端有效并发 `{result['effective_concurrency']:.1f}/32`、平均排队 `{result['avg_queue_reqs']:.1f}`；C32 预热在 1800 秒超时，原因是 `running_reqs=4/32`。因此本轮是长预填充容量受限的热行为样本，**不能作为 C32 吞吐对比的有效基准**。",
    f"- 正式窗口输出 `{result['aggregate_tps']:.3f}` tok/s，输入吞吐 `{formal['input_tps']:.1f}` tok/s，单用户流式输出 `{result['output_tps_per_user_avg']:.3f}` tok/s；请求延迟 P50/P99 `{result['request_latency_p50']:.2f}/{result['request_latency_p99']:.2f}` 秒，TTFT P50/P99 `{result['ttft_p50']:.2f}/{result['ttft_p99']:.2f}` 秒。",
    f"- `{result['completed_request_count']}` 个完成请求输出全部为 32；输入均值 `{result['input_seq_len_avg']:.1f}` tokens（唯一前缀使服务端计数比校准的 32768 多 27–37 tokens），零请求错误、零抢占。",
    f"- 首尾 30 分钟输出吞吐 `{first['output_tps']:.3f}` → `{last['output_tps']:.3f}` tok/s，变化 `{output_change:+.2f}%`；输入吞吐变化 `{input_change:+.2f}%`。首尾窗口 P99 无法从现有原始数据精确拆分：客户端样本无请求时间戳，服务端 Prometheus 未保存延迟直方图。",
    f"- 正式窗口 GPU 温度 avg/P99/max `{formal['temp']['avg']:.1f}/{formal['temp']['p99']:.1f}/{formal['temp']['max']:.0f}` °C，SM avg/P99 `{formal['sm']['avg']:.0f}/{formal['sm']['p99']:.0f}` MHz，利用率 `{formal['utilization']['avg']:.1f}%`，功耗 avg/P99 `{formal['power']['avg']:.1f}/{formal['power']['p99']:.1f}` W。",
    f"- 正式窗口软件/硬件热限制 Active 与 Duration 增量均为 0，供电刹车 Active 与 Duration 增量均为 0；软件功率限制 Active 为 `{formal['events']['sw_power_cap']['active_seconds']}` 秒、Duration 增量 `{formal['events']['sw_power_cap']['duration_delta']:.3f}` 秒。",
    f"- 峰温 `{peak_temp:.0f}` °C 出现在 `{dt.datetime.fromtimestamp(peak_epoch, timezone).isoformat()}`；峰前/后 60 秒热限制、功率限制和供电刹车均未触发。",
    f"- 释放后 30 分钟 GPU 温度为 `{cooling_rows[-1]['gpu_temp_c']}` °C；部署前 15 分钟均温 `{idle_mean:.1f}` °C，"
    + ("未在 30 分钟内回到均温 +2°C 并保持 60 秒。" if recovered is None else f"第 `{recovered}` 秒回到均温 +2°C 并保持 60 秒。"),
    "",
    "## 阶段对比",
    "",
    "| 窗口 | 输入 tok/s | 输出 tok/s | running | waiting | GPU °C avg/P99/max | SM MHz avg/P99 | 利用率 % | 功耗 W avg/P99 | T.Limit °C avg/min |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for row in window_rows:
    lines.append(
        f"| {row['window']} | {row['input_tps']:.1f} | {row['output_tps']:.3f} | {row['running_avg']:.2f} | "
        f"{row['waiting_avg']:.2f} | {row['temp']['avg']:.1f}/{row['temp']['p99']:.1f}/{row['temp']['max']:.0f} | "
        f"{row['sm']['avg']:.0f}/{row['sm']['p99']:.0f} | {row['utilization']['avg']:.1f} | "
        f"{row['power']['avg']:.1f}/{row['power']['p99']:.1f} | {row['tlimit']['avg']:.1f}/{row['tlimit']['min']:.0f} |"
    )
lines += [
    "",
    "## 限制事件",
    "",
    "| 窗口 | sw thermal Active/ΔDuration | hw thermal Active/ΔDuration | sw power Active/ΔDuration | hw power brake Active/ΔDuration |",
    "|---|---:|---:|---:|---:|",
]
for row in window_rows:
    event = row["events"]
    lines.append(
        f"| {row['window']} | {event['sw_thermal']['active_seconds']}/{number(event['sw_thermal']['duration_delta'], 3)} | "
        f"{event['hw_thermal']['active_seconds']}/{number(event['hw_thermal']['duration_delta'], 3)} | "
        f"{event['sw_power_cap']['active_seconds']}/{number(event['sw_power_cap']['duration_delta'], 3)} | "
        f"{event['hw_power_brake']['active_seconds']}/{number(event['hw_power_brake']['duration_delta'], 3)} |"
    )
lines += [
    "",
    "`duration` 是驱动加载以来的累计秒数；表中只取窗口首末差值。`hw_slowdown` 原始图表没有对应 duration 维度，因此不伪造 duration 增量。",
    "",
    "## 七个 ACPI 温区",
    "",
    "| 温区 | avg °C | P99 °C | 逐秒最大值 °C | 最大值时间 | 覆盖率 |",
    "|---|---:|---:|---:|---|---:|",
]
for zone, row in acpi.items():
    lines.append(f"| {zone} | {row['avg']:.1f} | {row['p99']:.1f} | {row['max']:.1f} | {row['max_timestamp']} | {row['coverage'] * 100:.2f}% |")
lines += [
    "",
    "## 峰温前后 60 秒",
    "",
    "| 窗口 | GPU °C avg/min/max | SM MHz avg | 利用率 % | 功耗 W avg | T.Limit °C avg | thermal Active | power Active | brake Active |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for row in peak_rows:
    thermal = row["events"]["sw_thermal"]["active_seconds"] + row["events"]["hw_thermal"]["active_seconds"]
    lines.append(
        f"| {row['window']} | {row['temp']['avg']:.1f}/{row['temp']['min']:.0f}/{row['temp']['max']:.0f} | "
        f"{row['sm']['avg']:.0f} | {row['utilization']['avg']:.1f} | {row['power']['avg']:.1f} | "
        f"{row['tlimit']['avg']:.1f} | {thermal} | {row['events']['sw_power_cap']['active_seconds']} | "
        f"{row['events']['hw_power_brake']['active_seconds']} |"
    )
lines += [
    "",
    "## 释放后冷却",
    "",
    "| 释放后 | GPU °C | SM MHz | 利用率 % | 功耗 W |",
    "|---:|---:|---:|---:|---:|",
]
for row in cooling_rows:
    lines.append(f"| {row['offset_seconds']} s | {number(row['gpu_temp_c'], 0)} | {number(row['sm_mhz'], 0)} | "
                 f"{number(row['utilization_pct'], 0)} | {number(row['power_w'], 0)} |")
lines += [
    "",
    "功耗每 2 秒采样；目标秒没有功耗值时取前后 1 秒内最近的真实采样，`cooling.csv` 同时记录时间差。清理发生在最后请求结束后 10 秒。",
    "",
    "## 部署与清理",
    "",
    "- `deployment.md` / `deployment.json` 已落盘；容器、镜像 digest、端口、驱动、权重、TP1/PP1、上下文、槽位、batched tokens、显存利用率、KV dtype、MTP3 均有记录。",
    "- `gpu-memory.log` 含测试前、服务就绪后、正式测试中、清理后四个时点；清理后利用率 0%、功耗 5.07 W、主机可用内存回到 125.5 GB。",
    "- `finished` 为 `0 0 0`，benchmark、容器清理和部署记录写入均成功；没有恢复或改动其他服务与 LWS。",
    "- `server.log` 的 warning 均出现在启动阶段；正式窗口无请求错误、无抢占。",
    "",
    "## 覆盖率与异常",
    "",
    "| 图表 | 有效点 | 期望点 | 覆盖率 |",
    "|---|---:|---:|---:|",
]
for chart, row in coverage.items():
    lines.append(f"| `{chart}` | {row['valid_epochs']} | {row['expected_epochs']} | {row['coverage'] * 100:.2f}% |")
lines += [
    "",
    "- 功耗约每 2 秒一个点，约 50% 覆盖率属于预期；其余秒级图表应接近 100%。",
    "- 客户端样本的 `request_count=3080` 含 2 个在测量边界被取消的流（输出 25 和 9），不是错误；完成的 3078 个请求均为 32 输出。",
    "- 本轮未实测室温、进风温度或风速，结论只描述本配置这一次热行为。",
    "",
    "## 产物",
    "",
    "- `analysis.json`：完整机器可读汇总。",
    "- `window-summary.csv`：首尾 30 分钟、中段和正式窗口汇总。",
    "- `acpi-second-max.csv`：七个 ACPI 温区逐秒最大值。",
    "- `peak-window.csv`：峰温前后 60 秒。",
    "- `cooling.csv`：释放后 30 分钟冷却时点。",
    "- `coverage.csv`：Netdata 正式窗口覆盖率。",
    "- `thermal-throughput-trend.svg` / `thermal-throughput-trend.png`：温度、功耗与吞吐趋势。",
    "- `acpi-temperature-trend.svg` / `acpi-temperature-trend.png`：七个 ACPI 温区趋势。",
]
(run_dir / "REPORT.md").write_text("\n".join(lines) + "\n")


def bucket_series(rows, dimension, start_epoch, end_epoch, seconds=60):
    output = []
    for bucket_start in range(start_epoch, end_epoch, seconds):
        values = numeric(values_at(rows, dimension, bucket_start, min(bucket_start + seconds, end_epoch)))
        output.append(mean(values))
    return output


plot_start_epoch = epoch(cell_start)
plot_end_epoch = epoch(cool_end)
temperature_series = bucket_series(netdata["nvidia_smi.gpu0_temperature"], "temp", plot_start_epoch, plot_end_epoch)
power_series = bucket_series(netdata["gpu_power.gpu0_power"], "power", plot_start_epoch, plot_end_epoch)
sm_series = bucket_series(netdata["nvidia_smi.gpu0_clocks"], "sm", plot_start_epoch, plot_end_epoch)
output_series = []
for bucket_start in range(plot_start_epoch, plot_end_epoch, 60):
    selected = metric_window(
        metrics,
        dt.datetime.fromtimestamp(bucket_start, timezone),
        dt.datetime.fromtimestamp(bucket_start + 60, timezone),
    )
    elapsed = (selected[-1][0] - selected[0][0]).total_seconds() if len(selected) > 1 else None
    delta = counter_delta(selected, "vllm:generation_tokens_total")
    output_series.append(delta / elapsed if elapsed and delta is not None else None)


def scale(values, low, high):
    return [None if value is None else (value - low) / (high - low or 1) for value in values]


def svg_polyline(values, left, top, width, height, low, high, color):
    points = []
    for index, value in enumerate(values):
        if value is None:
            continue
        x = left + index * width / max(1, len(values) - 1)
        y = top + height - (value - low) / (high - low or 1) * height
        points.append(f"{x:.1f},{y:.1f}")
    return f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>'


def axis_range(values):
    values = [value for value in values if value is not None]
    low = min(values)
    high = max(values)
    if low == high:
        return low - 1, high + 1
    return low, high


def write_svg(path, title, series, units, marks, shared_axis=False):
    width, left, plot_width = 1400, 110, 1180
    panel_height, panel_gap, top = 120, 34, 70
    height = top + len(series) * (panel_height + panel_gap) + 50
    all_values = [value for values in series.values() for value in values if value is not None]
    shared_low, shared_high = axis_range(all_values)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>text{font-family:system-ui,sans-serif;fill:#111827}.axis{font-size:12px}.title{font-size:20px;font-weight:700}</style>',
        f'<text x="{left}" y="36" class="title">{title}</text>',
    ]
    for panel_index, (label, values) in enumerate(series.items()):
        panel_top = top + panel_index * (panel_height + panel_gap)
        low, high = (shared_low, shared_high) if shared_axis else axis_range(values)
        svg.append(f'<rect x="{left}" y="{panel_top}" width="{plot_width}" height="{panel_height}" fill="#f9fafb" stroke="#9ca3af"/>')
        svg.append(f'<text x="{left}" y="{panel_top - 8}" class="axis">{label}</text>')
        for tick in (low, high):
            y = panel_top + panel_height - (tick - low) / (high - low or 1) * panel_height
            svg.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="#e5e7eb"/>')
            svg.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" class="axis">{tick:.1f} {units}</text>')
        svg.append(svg_polyline(values, left, panel_top, plot_width, panel_height, low, high, COLORS[label]))
        for mark_label, stamp in marks:
            x = left + (stamp - plot_start_epoch) / (plot_end_epoch - plot_start_epoch) * plot_width
            svg.append(f'<line x1="{x:.1f}" y1="{panel_top}" x2="{x:.1f}" y2="{panel_top + panel_height}" stroke="#6b7280" stroke-dasharray="5 5"/>')
            if panel_index == 0:
                svg.append(f'<text x="{x + 4:.1f}" y="{panel_top + 16}" class="axis">{mark_label}</text>')
    svg.append(f'<text x="{left}" y="{height - 20}" class="axis">1-minute buckets; formal window {formal_start.isoformat()} to {formal_end.isoformat()}</text>')
    svg.append("</svg>")
    path.write_text("\n".join(svg) + "\n")


COLORS = {
    "GPU temp C": "#dc2626",
    "Power W": "#2563eb",
    "SM MHz": "#16a34a",
    "Output tok/s": "#9333ea",
    **{f"ACPI {index}": color for index, color in enumerate(
        ("#dc2626", "#ea580c", "#d97706", "#16a34a", "#0891b2", "#2563eb", "#9333ea"))},
}
marks = (
    ("C32 start", epoch(cell_start)),
    ("formal", formal_start_epoch),
    ("release", formal_end_epoch),
)
write_svg(
    run_dir / "thermal-throughput-trend.svg",
    "spark-b4fd 32k/32 C32: temperature, power, SM clock and output throughput",
    {
        "GPU temp C": temperature_series,
        "Power W": power_series,
        "SM MHz": sm_series,
        "Output tok/s": output_series,
    },
    "native units",
    marks,
)
acpi_series = {
    f"ACPI {index}": bucket_series(
        load_netdata(f"sensors.acpitz_{index}-acpi-0_temperature"),
        "temp1",
        plot_start_epoch,
        plot_end_epoch,
    )
    for index in range(7)
}
write_svg(
    run_dir / "acpi-temperature-trend.svg",
    "spark-b4fd seven ACPI thermal zones",
    acpi_series,
    "C",
    marks,
    shared_axis=True,
)


def write_png(path, title, series, marks, shared_axis=False):
    width, left, plot_width = 1400, 110, 1180
    panel_height, panel_gap, top = 120, 34, 70
    height = top + len(series) * (panel_height + panel_gap) + 50
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    all_values = [value for rows in series.values() for value in rows if value is not None]
    shared_low, shared_high = axis_range(all_values)
    draw.text((left, 24), title, fill="#111827", font=font)
    for panel_index, (label, rows) in enumerate(series.items()):
        panel_top = top + panel_index * (panel_height + panel_gap)
        low, high = (shared_low, shared_high) if shared_axis else axis_range(rows)
        draw.rectangle((left, panel_top, left + plot_width, panel_top + panel_height), fill="#f9fafb", outline="#9ca3af")
        draw.text((left, panel_top - 16), label, fill="#111827", font=font)
        for tick in (low, high):
            y = panel_top + panel_height - (tick - low) / (high - low or 1) * panel_height
            draw.line((left, y, left + plot_width, y), fill="#e5e7eb")
            draw.text((left - 70, y - 6), f"{tick:.1f}", fill="#111827", font=font)
        points = []
        for index, value in enumerate(rows):
            if value is None:
                continue
            x = left + index * plot_width / max(1, len(rows) - 1)
            y = panel_top + panel_height - (value - low) / (high - low or 1) * panel_height
            points.append((x, y))
        if len(points) > 1:
            draw.line(points, fill=COLORS[label], width=2)
        for mark_label, stamp in marks:
            x = left + (stamp - plot_start_epoch) / (plot_end_epoch - plot_start_epoch) * plot_width
            draw.line((x, panel_top, x, panel_top + panel_height), fill="#6b7280")
            if panel_index == 0:
                draw.text((x + 4, panel_top + 4), mark_label, fill="#111827", font=font)
    image.save(path)


write_png(
    run_dir / "thermal-throughput-trend.png",
    "spark-b4fd 32k/32 C32 thermal and throughput trend",
    {
        "GPU temp C": temperature_series,
        "Power W": power_series,
        "SM MHz": sm_series,
        "Output tok/s": output_series,
    },
    marks,
)
write_png(
    run_dir / "acpi-temperature-trend.png",
    "spark-b4fd seven ACPI thermal zones",
    acpi_series,
    marks,
    shared_axis=True,
)
