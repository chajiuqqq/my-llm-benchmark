#!/usr/bin/env python3
"""Fetch raw Netdata history in <=1800-second chunks through the parent node."""
import json
import pathlib
import subprocess
import sys

run_dir = pathlib.Path(__file__).resolve().parent
out_dir = run_dir / "netdata"
out_dir.mkdir(exist_ok=True)
start = int(sys.argv[1])
end = int(sys.argv[2])
nodes = ("spark-b4fd", "spark-189a")
charts = (
    "nvidia_smi.gpu0_temperature",
    "nvidia_smi.gpu0_clocks",
    "nvidia_smi.gpu0_gpu_utilization",
    "gpu_power.gpu0_power",
    "gpu_clock_events.gpu0_active",
    "gpu_clock_events.gpu0_duration",
    "gpu_clock_events.gpu0_temperature_limit",
)
errors = []
for node in nodes:
    for chart in charts:
        cursor = start
        while cursor < end:
            before = min(cursor + 1800, end)
            output = out_dir / f"{node}__{chart}__{cursor}__{before}.json"
            url = (
                f"http://127.0.0.1:19999/host/{node}/api/v1/data"
                f"?chart={chart}&after={cursor}&before={before}&format=json"
            )
            command = [
                "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", node,
                f"curl --fail --silent --show-error --max-time 120 '{url}'",
            ]
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode:
                errors.append(f"{output.name}: {result.stderr.strip()}")
            else:
                try:
                    payload = json.loads(result.stdout)
                except ValueError as exc:
                    errors.append(f"{output.name}: invalid JSON: {exc}")
                else:
                    output.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
            cursor = before
(out_dir / "fetch-errors.log").write_text("\n".join(errors) + ("\n" if errors else ""))
print(json.dumps({"start": start, "end": end, "errors": len(errors)}))
