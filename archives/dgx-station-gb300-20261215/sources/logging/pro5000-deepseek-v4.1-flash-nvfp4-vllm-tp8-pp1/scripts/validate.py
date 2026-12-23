#!/usr/bin/env python3
"""Wait for readiness, run smoke and benchmark suites, and preserve evidence."""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request


ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence" / "runs" / dt.datetime.now(dt.timezone.utc).strftime(
    "%Y%m%dT%H%M%S.%fZ")
CONTAINER = "ds41-flash-nvfp4-tp8"
MODEL = "DeepSeek-V4.1-Flash-NVFP4"
HOST = "http://127.0.0.1:8000"
STATUS = {"started_utc": dt.datetime.now(dt.timezone.utc).isoformat()}


def status(phase, **values):
    STATUS.update(phase=phase, updated_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                  **values)
    (EVIDENCE / "validation-status.json").write_text(json.dumps(STATUS, indent=2) + "\n")
    print(json.dumps(STATUS), flush=True)


def healthy():
    try:
        with urllib.request.urlopen(HOST + "/health", timeout=3) as response:
            return response.status == 200
    except Exception:
        return False


def logs(name):
    output = subprocess.run(["docker", "logs", CONTAINER], capture_output=True, text=True)
    text = output.stdout + output.stderr
    (EVIDENCE / name).write_text(text)
    return text


def snapshot(name):
    output = subprocess.check_output(["docker", "inspect", CONTAINER], text=True)
    (EVIDENCE / (name + "-container.json")).write_text(output)
    output = subprocess.check_output([
        "nvidia-smi", "--query-gpu=index,name,driver_version,memory.total,memory.used,"
        "power.limit,power.draw,temperature.gpu,clocks.current.sm,clocks.current.memory",
        "--format=csv"], text=True)
    (EVIDENCE / (name + "-gpu.csv")).write_text(output)


def run(command, logfile):
    with (EVIDENCE / logfile).open("w") as handle:
        return subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT).returncode


def validate():
    status("waiting_for_readiness")
    deadline = time.monotonic() + 5400
    while not healthy():
        state = json.loads(subprocess.check_output([
            "docker", "inspect", CONTAINER], text=True))[0]
        if state["RestartCount"] or not state["State"]["Running"]:
            logs("server-failed.log")
            raise RuntimeError("Container failed or restarted during initialization")
        if time.monotonic() > deadline:
            logs("server-timeout.log")
            raise TimeoutError("Readiness deadline exceeded")
        time.sleep(15)
    startup = logs("server-startup.log")
    matches = re.findall(r"GPU KV cache size: ([0-9,]+) tokens", startup)
    if not matches:
        raise RuntimeError("Startup logs do not contain the measured KV budget")
    kv_budget = int(matches[-1].replace(",", ""))
    status("smoke", ready_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
           kv_budget=kv_budget)
    snapshot("ready")
    result = run([sys.executable, str(ROOT / "scripts" / "smoke.py"), "--output",
                  str(EVIDENCE / "smoke.json")], "smoke.log")
    status("smoke_complete", smoke_exit_code=result)
    if result:
        raise RuntimeError("Smoke validation failed; inspect smoke.json")
    statuses = {}
    for suite in ("tuned", "full"):
        status("benchmark_" + suite)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        result_dir = "bench-" + suite + "-" + stamp
        command = [sys.executable, str(ROOT.parent / "benchmark" / "run.py"),
                   str(ROOT / "benchmarks" / result_dir), "--model", MODEL,
                   "--host", HOST, "--kv-budget", str(kv_budget), "--suite", suite,
                   "--rounds", "1"]
        statuses[suite] = {"directory": "benchmarks/" + result_dir,
                           "exit_code": run(command, result_dir + "-runner.log")}
        status("benchmark_" + suite + "_complete", benchmarks=statuses)
        if not healthy():
            raise RuntimeError("API became unhealthy during benchmarks")
    logs("server-final.log")
    snapshot("final")
    status("complete", healthy=healthy(),
           all_benchmark_cells_valid=all(item["exit_code"] == 0 for item in statuses.values()))


def main():
    global EVIDENCE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=EVIDENCE,
                        help="New evidence directory (default: evidence/runs/<UTC timestamp>)")
    args = parser.parse_args()
    EVIDENCE = args.output_dir.resolve()
    # Create exclusively before validation so a rerun cannot overwrite old evidence.
    EVIDENCE.mkdir(parents=True, exist_ok=False)
    try:
        validate()
    except Exception as error:
        logs("server-failed.log")
        status("failed", error=repr(error))
        raise


if __name__ == "__main__":
    main()
