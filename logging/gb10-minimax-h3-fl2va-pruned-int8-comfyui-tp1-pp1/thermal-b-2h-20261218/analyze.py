"""Analyze H3 tasks and Netdata, writing CSV, Markdown, SVG, and PNG."""
import csv
import datetime as dt
import glob
import json
import math
import pathlib
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = pathlib.Path(__file__).resolve().parent
NETDATA = ROOT / "netdata"
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse(value):
    return dt.datetime.fromisoformat(value).timestamp() if value else None


def percentile(values, fraction):
    values = sorted(value for value in values if value is not None)
    if not values:
        return None
    position = (len(values) - 1) * fraction
    low = math.floor(position)
    high = math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def chart_rows(name):
    rows = []
    for path in sorted(glob.glob(str(NETDATA / f"spark-b4fd__{name}__*.json"))):
        payload = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        labels = payload.get("labels", [])
        for values in payload.get("data", []):
            rows.append(dict(zip(labels, values)))
    unique = {}
    for row in rows:
        unique[row["time"]] = row
    return [unique[key] for key in sorted(unique)]


def series(rows, key):
    return [(row["time"], row.get(key)) for row in rows if row.get(key) is not None]


tasks = read_jsonl(ROOT / "tasks.jsonl")
formal = [task for task in tasks if task.get("kind") == "formal"]
success = [task for task in formal if task.get("status") == "success" and not task.get("crossed_stage_boundary")]
phases = read_jsonl(ROOT / "phases.jsonl")
selection = json.loads((ROOT / "selection.json").read_text(encoding="utf-8")) if (ROOT / "selection.json").exists() else []
selected = json.loads((ROOT / "selected.json").read_text(encoding="utf-8")) if (ROOT / "selected.json").exists() else {}

with (OUT / "tasks.csv").open("w", newline="", encoding="utf-8") as handle:
    fields = ["kind", "phase", "index", "seed", "prompt_id", "status", "submit_time", "execution_start", "execution_end", "file_readable_time", "queue_seconds", "execution_seconds", "submit_to_readable_seconds", "avg_power", "peak_power", "video_frames", "video_duration", "width", "height", "audio_frames", "decode_ok", "sampler_ran", "nodes_complete", "crossed_stage_boundary", "output_path"]
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    for task in tasks:
        output = task.get("output", {})
        writer.writerow({
            "kind": task.get("kind"), "phase": task.get("phase"), "index": task.get("index"), "seed": task.get("seed"),
            "prompt_id": task.get("prompt_id"), "status": task.get("status"), "submit_time": task.get("submit_time"),
            "execution_start": task.get("execution_start"), "execution_end": task.get("execution_end"),
            "file_readable_time": task.get("file_readable_time"), "queue_seconds": task.get("queue_seconds"),
            "execution_seconds": task.get("execution_seconds"), "submit_to_readable_seconds": task.get("submit_to_readable_seconds"),
            "avg_power": task.get("avg_power"), "peak_power": task.get("peak_power"), "video_frames": output.get("video_frames"),
            "video_duration": output.get("video_duration"), "width": output.get("width"), "height": output.get("height"),
            "audio_frames": output.get("audio_frames"), "decode_ok": output.get("decode_ok"), "sampler_ran": task.get("sampler_ran"),
            "nodes_complete": task.get("nodes_complete"), "crossed_stage_boundary": task.get("crossed_stage_boundary"),
            "output_path": output.get("path"),
        })

full = [task for task in success if task.get("phase") == "full"]
full_start = min((parse(task["execution_start"]) for task in full), default=None)
first = [task for task in full if full_start is not None and parse(task["execution_start"]) < full_start + 1800]
last_start = max((parse(task["execution_start"]) for task in full), default=None)
last = [task for task in full if last_start is not None and parse(task["execution_start"]) >= last_start - 1800]


def throughput(records):
    if not records:
        return None
    seconds = sum(task["execution_seconds"] for task in records)
    video_seconds = sum(task["output"]["video_duration"] for task in records)
    return 3600 * video_seconds / seconds if seconds else None


def latency_stats(records):
    values = [task["execution_seconds"] for task in records]
    return {
        "samples": len(values), "p50": percentile(values, 0.5), "p95": percentile(values, 0.95),
        "max": max(values) if values else None, "mean": statistics.fmean(values) if values else None,
    }


first_rate = throughput(first)
last_rate = throughput(last)
decay = 1 - last_rate / first_rate if first_rate and last_rate else None
all_stats = latency_stats(success)
first_stats = latency_stats(first)
last_stats = latency_stats(last)
first_five = [task for task in full if parse(task["execution_start"]) < full_start + 300]
first_five_stats = latency_stats(first_five)
first_five_rate = throughput(first_five)

power_rows = chart_rows("gpu_power.gpu0_power")
temp_rows = chart_rows("nvidia_smi.gpu0_temperature")
clock_rows = chart_rows("nvidia_smi.gpu0_clocks")
util_rows = chart_rows("nvidia_smi.gpu0_gpu_utilization")
active_rows = chart_rows("gpu_clock_events.gpu0_active")
duration_rows = chart_rows("gpu_clock_events.gpu0_duration")
tlimit_rows = chart_rows("gpu_clock_events.gpu0_temperature_limit")
acpi = {index: chart_rows(f"sensors.acpitz_{index}-acpi-0_temperature") for index in range(7)}

monitor = []
keys = ["temperature", "power", "sm", "utilization", "tlimit", "sw_thermal", "hw_thermal", "sw_power_cap", "hw_power_brake"]
by_time = {}
for source, mapping in [
    (temp_rows, {"temperature": "temp"}), (power_rows, {"power": "power"}), (clock_rows, {"sm": "sm"}),
    (util_rows, {"utilization": "utilization"}), (tlimit_rows, {"tlimit": "tlimit"}),
]:
    for row in source:
        target = by_time.setdefault(int(row["time"]), {})
        for output_key, input_key in mapping.items():
            target[output_key] = row.get(input_key)
for row in active_rows:
    target = by_time.setdefault(int(row["time"]), {})
    for key in ["sw_thermal", "hw_thermal", "sw_power_cap", "hw_power_brake"]:
        target[key] = row.get(key)
for index, rows in acpi.items():
    for row in rows:
        by_time.setdefault(int(row["time"]), {})[f"acpi_{index}"] = row.get("temp1")
for timestamp in sorted(by_time):
    monitor.append({"time": timestamp, **by_time[timestamp]})
monitor_fields = ["time"] + keys + [f"acpi_{index}" for index in range(7)]
with (OUT / "monitor.csv").open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=monitor_fields)
    writer.writeheader()
    writer.writerows(monitor)

duration_delta = {}
previous = None
for row in duration_rows:
    current = {key: row.get(key) for key in ["sw_thermal", "hw_thermal", "sw_power_cap", "hw_power_brake"]}
    if previous:
        duration_delta[row["time"]] = {
            key: max(0, current[key] - previous[key])
            if current[key] is not None and previous[key] is not None else 0
            for key in current
        }
    previous = current
event_totals = {key: sum((value.get(key) or 0) for value in duration_delta.values()) for key in ["sw_thermal", "hw_thermal", "sw_power_cap", "hw_power_brake"]}

full_power = [row for row in chart_rows("gpu_power.gpu0_power") if full_start is not None and full_start <= row["time"] <= parse(phases[-2]["time"])]
full_power_values = [row["power"] for row in full_power if row.get("power") is not None]
full_video_seconds = sum(task["output"]["video_duration"] for task in full)
full_observation_seconds = parse(phases[-2]["time"]) - full_start
full_energy_joules = 0
for previous_row, current_row in zip(full_power, full_power[1:]):
    if previous_row.get("power") is None or current_row.get("power") is None:
        continue
    full_energy_joules += (previous_row["power"] + current_row["power"]) / 2 * (current_row["time"] - previous_row["time"])
cooldown_rows = json.loads((ROOT / "cooldown.json").read_text(encoding="utf-8")) if (ROOT / "cooldown.json").exists() else []
baseline_rows = json.loads((ROOT / "idle-baseline.json").read_text(encoding="utf-8")) if (ROOT / "idle-baseline.json").exists() else []
baseline_gpu = statistics.fmean([row["temperature"] for row in baseline_rows if row.get("temperature") is not None]) if baseline_rows else None
recovery_threshold = baseline_gpu + 2 if baseline_gpu is not None else None
recovery_minute = None
if recovery_threshold is not None:
    sustained = []
    for row in cooldown_rows:
        if row.get("temperature") is not None and row["temperature"] <= recovery_threshold:
            sustained.append(row["cooldown_minute"])
        else:
            sustained = []
        if len(sustained) >= 2:
            recovery_minute = sustained[0]
            break

minute_rows = []
if full_start is not None:
    for minute in range(0, 121):
        start = full_start - 1800 + minute * 60
        end = start + 60
        window = [task for task in success if start <= parse(task["execution_start"]) < end]
        samples = [row for row in monitor if start <= row["time"] < end]
        minute_rows.append({
            "minute": minute,
            "tasks": len(window),
            "execution_seconds": sum(task["execution_seconds"] for task in window),
            "video_seconds": sum(task["output"]["video_duration"] for task in window),
            "avg_temperature": statistics.fmean([row["temperature"] for row in samples if row.get("temperature") is not None]) if samples else None,
            "avg_power": statistics.fmean([row["power"] for row in samples if row.get("power") is not None]) if samples else None,
            "avg_sm": statistics.fmean([row["sm"] for row in samples if row.get("sm") is not None]) if samples else None,
            "avg_utilization": statistics.fmean([row["utilization"] for row in samples if row.get("utilization") is not None]) if samples else None,
        })
with (OUT / "minute.csv").open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(minute_rows[0]) if minute_rows else ["minute"])
    writer.writeheader()
    writer.writerows(minute_rows)

phase_times = [(parse(item["time"]), item["name"]) for item in phases]
origin = min((timestamp for timestamp, _ in phase_times), default=None)


def hours(timestamp):
    return (timestamp - origin) / 3600 if origin is not None else timestamp / 3600


def plot_panel(axis, title, lines):
    for label, points in lines:
        if points:
            axis.plot([hours(timestamp) for timestamp, _ in points], [value for _, value in points], label=label, linewidth=1)
    for timestamp, name in phase_times:
        axis.axvline(hours(timestamp), color="gray", alpha=0.2, linewidth=0.6)
        axis.text(hours(timestamp), 1.01, name, transform=axis.get_xaxis_transform(), rotation=45, fontsize=6, va="bottom")
    axis.set_title(title)
    axis.grid(alpha=0.25)
    if len(lines) > 1:
        axis.legend(loc="upper left", fontsize=7)


fig, axes = plt.subplots(4, 1, figsize=(18, 15), sharex=True)
plot_panel(axes[0], "GPU / ACPI temperatures and T.Limit (°C)", [
    ("GPU", series(temp_rows, "temp")), ("T.Limit", series(tlimit_rows, "tlimit")),
    *[(f"ACPI {index}", series(acpi[index], "temp1")) for index in range(7)],
])
plot_panel(axes[1], "GPU power and limit-active indicators", [
    ("Power W", series(power_rows, "power")), ("SW thermal", series(active_rows, "sw_thermal")),
    ("HW thermal", series(active_rows, "hw_thermal")), ("SW power cap", series(active_rows, "sw_power_cap")),
    ("HW power brake", series(active_rows, "hw_power_brake")),
])
plot_panel(axes[2], "SM clock and utilization", [("SM MHz", series(clock_rows, "sm")), ("Utilization %", series(util_rows, "utilization"))])
task_points = [(parse(task["execution_start"]), task["execution_seconds"]) for task in success if task.get("execution_start")]
rate_points = []
for task in success:
    timestamp = parse(task["execution_start"])
    window = [item for item in success if timestamp - 300 <= parse(item["execution_start"]) <= timestamp]
    rate_points.append((timestamp, throughput(window)))
plot_panel(axes[3], "Execution latency and 5-task rolling valid video seconds/hour", [("Execution s", task_points), ("Valid video s/hour", rate_points)])
axes[3].set_xlabel("Hours since experiment start")
fig.tight_layout()
fig.savefig(OUT / "thermal-trends.svg")
fig.savefig(OUT / "thermal-trends.png", dpi=150)
plt.close(fig)

summary = {
    "selected": selected,
    "formal_success_samples": len(success),
    "formal_all_samples": len(formal),
    "technical_pass_rate": len(success) / len(formal) if formal else None,
    "all_execution": all_stats,
    "first_30_minutes": {"samples": len(first), "throughput_video_seconds_per_hour": first_rate, "latency": first_stats},
    "last_30_minutes": {"samples": len(last), "throughput_video_seconds_per_hour": last_rate, "latency": last_stats},
    "first_5_minutes_full_speed": {"samples": len(first_five), "throughput_video_seconds_per_hour": first_five_rate, "latency": first_five_stats},
    "decay_rate": decay,
    "limit_duration_delta_seconds": event_totals,
    "power_mean": statistics.fmean([row["power"] for row in power_rows if row.get("power") is not None]) if power_rows else None,
    "power_peak": max([row["power"] for row in power_rows if row.get("power") is not None], default=None),
    "gpu_temperature_peak": max([row["temp"] for row in temp_rows if row.get("temp") is not None], default=None),
    "full_speed": {
        "observation_seconds": full_observation_seconds,
        "valid_video_seconds": full_video_seconds,
        "valid_video_seconds_per_hour": 3600 * full_video_seconds / full_observation_seconds if full_observation_seconds else None,
        "qualified_videos_per_hour": 3600 * len(full) / full_observation_seconds if full_observation_seconds else None,
        "generated_frames_per_second": sum(task["output"]["video_frames"] for task in full) / full_observation_seconds if full_observation_seconds else None,
        "mean_power_watts": statistics.fmean(full_power_values) if full_power_values else None,
        "peak_power_watts": max(full_power_values, default=None),
        "gpu_joules_per_valid_video_second": full_energy_joules / full_video_seconds if full_video_seconds else None,
    },
    "cooldown": {
        "baseline_gpu_mean_celsius": baseline_gpu,
        "recovery_threshold_celsius": recovery_threshold,
        "first_sustained_recovery_minute": recovery_minute,
        "samples": len(cooldown_rows),
        "gpu_temperature_by_minute": {str(row["cooldown_minute"]): row.get("temperature") for row in cooldown_rows},
    },
    "monitor_samples": len(monitor),
    "selection": [{key: value for key, value in item.items() if key != "records"} for item in selection],
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")

md = [
    "# H3 热稳定性实验分析",
    "",
    f"- 选档：`{json.dumps(selected, ensure_ascii=False)}`",
    f"- 正式任务：成功 {len(success)} / 提交 {len(formal)}；技术合格率 {summary['technical_pass_rate']}",
    f"- 全程执行延迟：样本 {all_stats['samples']}，P50 {all_stats['p50']} s，P95 {all_stats['p95']} s，最大 {all_stats['max']} s。",
    f"- 满速首 30 分钟：样本 {len(first)}，有效视频秒/小时 {first_rate}，P50 {first_stats['p50']} s。",
    f"- 满速末 30 分钟：样本 {len(last)}，有效视频秒/小时 {last_rate}，P50 {last_stats['p50']} s。",
    f"- 满速起始 5 分钟：样本 {len(first_five)}，有效视频秒/小时 {first_five_rate}，P50 {first_five_stats['p50']} s。",
    f"- 首末衰减率：`{decay}`。",
    f"- 限制事件 duration 增量：`{json.dumps(event_totals)}`。",
    f"- GPU 功耗均值/峰值：`{summary['power_mean']}` / `{summary['power_peak']}` W；GPU 温度峰值 `{summary['gpu_temperature_peak']}` °C。",
    f"- 满速段：有效视频秒/小时 `{summary['full_speed']['valid_video_seconds_per_hour']}`，合格条/小时 `{summary['full_speed']['qualified_videos_per_hour']}`，生成帧/秒 `{summary['full_speed']['generated_frames_per_second']}`，GPU 焦耳/有效视频秒 `{summary['full_speed']['gpu_joules_per_valid_video_second']}`。",
    f"- 冷却：空闲基线 GPU 均温 `{baseline_gpu}` °C，恢复阈值 `{recovery_threshold}` °C，首次持续 60 秒恢复分钟 `{recovery_minute}`。",
    "- 少于 100 条的分段不解读 P99；本报告未给 P99。",
    "- 本实例 WebSocket/History 只保留开始、缓存和成功时间戳；逐节点切换及采样器每步耗时不可得。采样器真实运行由节点 10 未缓存、成功产出和完整解码交叉确认。",
    "- 七区温度是 ACPI 温区，不直接称为 CPU 温度。",
    "- 外置风扇：用户现场确认已关闭；关闭时刻、位置和档位未知，实验未改动风扇。",
    "- 室温：用户现场确认 24°C；不是持续仪表采样。进风温度未知。",
    "- 冷却恢复阈值仅按已采 GPU/ACPI 温度计算，不推断室温。",
    "",
    "## 判读",
    "",
]
if decay is None:
    md.append("- 样本不足，无法计算首末衰减。")
elif decay >= 0.05:
    md.append("- 持续衰减达到或超过 5%，建议按计划另行复验；本轮没有自动启动复验。")
else:
    md.append("- 首末衰减低于 5%；是否由热限制造成仍需结合限制事件、SM 和每步时间判断。")
if event_totals["hw_thermal"] or event_totals["hw_power_brake"]:
    md.append("- 观察到硬件热限制或供电刹车事件，应优先排查保护与散热。")
elif event_totals["sw_power_cap"]:
    md.append("- 观察到软件功耗上限事件；仅此不能证明热降频。")
else:
    md.append("- 未观察到限制 duration 增量。")
(OUT / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
