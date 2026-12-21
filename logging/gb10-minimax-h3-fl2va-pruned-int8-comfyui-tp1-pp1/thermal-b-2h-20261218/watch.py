"""Mirror experiment evidence and archive unaggregated Netdata through cooldown."""
import datetime as dt
import json
import os
import pathlib
import subprocess
import time


ROOT = pathlib.Path(__file__).resolve().parent
HOST = "spark-b4fd"
REMOTE = "/home/devv/h3-runs/thermal-b-2h-20261218"
NETDATA = ROOT / "netdata"
NETDATA.mkdir(exist_ok=True)
CHARTS = ["nvidia_smi.gpu0_temperature", "nvidia_smi.gpu0_clocks", "nvidia_smi.gpu0_gpu_utilization", "gpu_power.gpu0_power"]
CHARTS += ["gpu_clock_events.gpu0_" + name for name in ("active", "duration", "temperature_limit")]
CHARTS += [f"sensors.acpitz_{index}-acpi-0_temperature" for index in range(7)]
CHARTS += ["system.ram", "mem.swapio", "disk.nvme0n1"]


def epoch(value):
    return int(dt.datetime.fromisoformat(value).timestamp())


def mirror():
    includes = [
        "--include=*/", "--include=*.json", "--include=*.jsonl", "--include=*.md", "--include=*.log",
        "--include=*.txt", "--include=*.py", "--include=finished", "--exclude=*",
    ]
    subprocess.run(
        ["rsync", "-rt", "--timeout=90", "-e", "ssh -o BatchMode=yes -o ConnectTimeout=10", *includes, f"{HOST}:{REMOTE}/", str(ROOT) + "/"],
        check=True,
        timeout=180,
    )


def fetch(start, end):
    raw = {}
    for chart in CHARTS:
        url = f"http://127.0.0.1:19999/host/spark-b4fd/api/v1/data?chart={chart}&after={start}&before={end}&format=json"
        command = f"curl -sS --max-time 30 -w '\\n%{{http_code}}' '{url}'"
        output = subprocess.check_output(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", HOST, command],
            timeout=60,
            text=True,
        )
        body, status = output.rsplit("\n", 1)
        raw[chart] = (body, status)
    for chart, (part, status) in raw.items():
        if status != "200":
            print("chart unavailable", start, end, chart, status, flush=True)
            continue
        parsed = json.loads(part)
        (NETDATA / f"spark-b4fd__{chart}__{start}__{end}.json").write_text(part, encoding="utf-8")
        if not parsed.get("data"):
            print("no samples", start, end, chart, flush=True)


deadline = time.time() + 8 * 3600
cursor = None
while time.time() < deadline:
    try:
        mirror()
        if cursor is None:
            deployment = ROOT / "deployment.json"
            if deployment.exists():
                cursor = epoch(json.loads(deployment.read_text())["test_start_time"]) - 60
            elif (ROOT / "maintenance.log").exists():
                cursor = epoch((ROOT / "maintenance.log").read_text().split()[0]) - 60
            else:
                remote = subprocess.check_output(
                    ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", HOST, "date +%s"],
                    timeout=30,
                    text=True,
                )
                cursor = int(remote) - 60
        finish = int((ROOT / "finished").stat().st_mtime) + 60 if (ROOT / "finished").exists() else None
        latest = int(time.time()) - 10
        while cursor < min(latest, finish or latest):
            end = min(cursor + 1800, latest, finish or latest)
            fetch(cursor, end)
            cursor = end
        if finish and cursor >= finish:
            (ROOT / "monitor.done").write_text(str(cursor), encoding="utf-8")
            break
    except Exception as exc:
        print(dt.datetime.now(), repr(exc), flush=True)
    time.sleep(120)
else:
    raise RuntimeError("monitor timeout")
