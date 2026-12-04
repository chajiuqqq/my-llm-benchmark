#!/usr/bin/env python3
"""Run a reversible oneshot threshold comparison on the deployment host."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import time
import urllib.request


BASE = Path("/home/devv/ds41-flash-tp8")
NVFP4 = Path("/home/devv/ds41-flash-nvfp4-tp8")
CONTAINER = "ds41-flash-tp8"
MODEL = "DeepSeek-V4.1-Flash"
IMAGE = "sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e"


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_dir", type=Path)
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    args.result_dir.mkdir(parents=True, exist_ok=False)
    result_dir = args.result_dir.resolve()
    original = (BASE / "compose.yaml").read_bytes()
    (result_dir / "compose-original.yaml").write_bytes(original)
    (result_dir / "compose-nvfp4.yaml").write_bytes((NVFP4 / "compose.yaml").read_bytes())
    state = {"started_utc": stamp(), "status": "preparing", "rounds": args.rounds,
             "concurrency": [1, 2, 8], "commands": [], "arms": {}}

    def save():
        temporary = result_dir / "status.tmp"
        temporary.write_text(json.dumps(state, indent=2) + "\n")
        temporary.replace(result_dir / "status.json")

    def event(message):
        state["phase"] = message
        state["updated_utc"] = stamp()
        save()
        print(f"{stamp()} {message}", flush=True)

    def run(command, output=None, timeout=180):
        state["commands"].append({"utc": stamp(), "argv": command})
        save()
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        if output:
            output.write_text(completed.stdout + completed.stderr)
        if completed.returncode:
            raise RuntimeError(f"{command!r}: {completed.returncode}\n"
                               + (completed.stdout + completed.stderr)[-5000:])
        return completed.stdout

    def compose(override=None):
        if (BASE / "compose.yaml").read_bytes() != original:
            raise RuntimeError("Original Compose changed externally; stop and inspect.")
        command = ["docker", "compose", "-f", str(BASE / "compose.yaml")]
        if override:
            command += ["-f", str(override)]
        return command

    def fetch(endpoint):
        with urllib.request.urlopen("http://127.0.0.1:8000" + endpoint, timeout=5) as response:
            return response.read().decode()

    def wait_ready(label):
        started = time.monotonic()
        event(f"{label}: waiting for readiness")
        while time.monotonic() - started < 2400:
            inspection = json.loads(run(["docker", "inspect", CONTAINER]))[0]
            if inspection["State"]["Status"] != "running":
                raise RuntimeError(f"Container stopped during {label}: {inspection['State']}")
            try:
                fetch("/health")
                models = json.loads(fetch("/v1/models"))
                if [entry["id"] for entry in models["data"]] != [MODEL]:
                    raise RuntimeError(f"Unexpected served model: {models}")
                (result_dir / f"{label}-models.json").write_text(json.dumps(models, indent=2))
                event(f"{label}: ready after {time.monotonic() - started:.1f}s")
                return time.monotonic() - started
            except (OSError, TimeoutError):
                pass
            time.sleep(5)
        raise RuntimeError(f"{label}: readiness timeout")

    def idle():
        for _ in range(30):
            text = fetch("/metrics")
            active = [float(match.group(1)) for match in re.finditer(
                r"^vllm:num_requests_(?:running|waiting)(?:\{[^}]*\})?\s+([0-9.eE+-]+)",
                text, re.MULTILINE)]
            if active and max(active) == 0:
                return
            time.sleep(2)
        raise RuntimeError("Service did not become idle between benchmark windows")

    def snapshot(directory):
        run(["nvidia-smi", "--query-gpu=index,name,power.limit,clocks.current.graphics,"
             "clocks.current.memory,temperature.gpu,memory.used,pcie.link.gen.current,"
             "pcie.link.width.current", "--format=csv"], directory / "gpu.csv")
        inspection = json.loads(run(["docker", "inspect", CONTAINER]))[0]
        allowed = ("VLLM_", "B12X_", "NCCL_", "OMP_", "TP=", "MODEL=", "MAX_",
                   "GPU_MEMORY_", "SERVED_", "PROFILE=", "HARDWARE_PROFILE=")
        evidence = {"image": inspection["Image"], "state": inspection["State"],
                    "restart_count": inspection["RestartCount"],
                    "command": inspection["Config"]["Cmd"],
                    "environment": [entry for entry in inspection["Config"]["Env"]
                                    if entry.startswith(allowed)]}
        (directory / "container.json").write_text(json.dumps(evidence, indent=2) + "\n")
        if inspection["Image"] != IMAGE or inspection["RestartCount"] != 0:
            raise RuntimeError("Unexpected image or container restart")

    restored = False
    switched = False
    try:
        event("saving hardware and deployment evidence")
        run(["nvidia-smi", "topo", "-m"], result_dir / "topology.txt")
        run(["lscpu"], result_dir / "cpu.txt")
        state["compose_sha256"] = hashlib.sha256(original).hexdigest()
        run(["docker", "logs", "ds41-flash-nvfp4-tp8"],
            result_dir / "nvfp4-before-stop.log")
        event("stopping NVFP4 to release GPU memory")
        run(["docker", "compose", "-f", str(NVFP4 / "compose.yaml"),
             "stop", "-t", "60", "model"])
        switched = True

        for arm, limit in [("on", 98304), ("off", 0)]:
            directory = result_dir / arm
            directory.mkdir()
            override = directory / "override.yaml"
            override.write_text(
                'services:\n  model:\n    environment:\n'
                f'      VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE: "{limit}"\n'
                f'      VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE: "{limit}"\n')
            run(compose(override) + ["config"], directory / "compose-resolved.yaml")
            event(f"{arm}: starting original checkpoint, both oneshot limits={limit}")
            run(compose(override) + ["up", "-d", "--no-deps", "model"])
            startup_seconds = wait_ready(arm)
            logs = run(["docker", "logs", CONTAINER], directory / "startup.log")
            expected = f"one-shot max={limit}, fused max={limit}"
            if expected not in logs:
                raise RuntimeError(f"Startup did not confirm {expected}")
            for expected_setting in ["'draft_sample_method': 'probabilistic'",
                                     "'adaptive_verification_cost_scale': 0.5"]:
                if expected_setting not in logs:
                    raise RuntimeError(f"Startup did not confirm {expected_setting}")
            budgets = re.findall(r"GPU KV cache size:\s*([\d,]+) tokens", logs)
            if not budgets:
                raise RuntimeError("No KV budget found in startup log")
            budget = int(budgets[-1].replace(",", ""))
            snapshot(directory)
            run(["python3", str(BASE / "smoke.py")], directory / "smoke.log", timeout=300)
            idle()
            arm_state = {"startup_seconds": startup_seconds, "kv_budget": budget,
                         "limit_bytes": limit, "samples": []}
            state["arms"][arm] = arm_state
            cache = f"/cache/{result_dir.name}/{arm}"
            run(["docker", "exec", CONTAINER, "mkdir", "-p", cache])
            for round_id in range(1, args.rounds + 1):
                event(f"{arm}: benchmark round {round_id}/{args.rounds}, C1/C2/C8")
                filename = f"decode-{round_id}.json"
                command = [
                    "docker", "exec", CONTAINER, "/opt/venv/bin/python",
                    "/opt/lil/bench/llm_decode_bench.py", "--host", "http://127.0.0.1:8000",
                    "--model", MODEL, "--display-mode", "plain", "--no-hw-monitor",
                    "--no-resume", "--respect-eos", "--temperature", "1",
                    "--token-targeting", "exact", "--max-tokens", "8192",
                    "--decode-warmup-seconds", "15", "--kv-budget", str(budget),
                    "--skip-prefill", "--concurrency", "1,2,8", "--contexts", "0",
                    "--duration", "30", "--output", f"{cache}/{filename}",
                ]
                run(command, directory / f"decode-{round_id}.log", timeout=900)
                run(["docker", "cp", f"{CONTAINER}:{cache}/{filename}",
                     str(directory / filename)])
                data = json.loads((directory / filename).read_text())
                if {cell["concurrency"] for cell in data["results"]} != {1, 2, 8}:
                    raise RuntimeError(f"Missing concurrency in {filename}")
                for cell in data["results"]:
                    if (cell.get("failure_reason") or cell.get("num_errors")
                            or cell.get("underfilled") or cell.get("warmup_timed_out")
                            or cell.get("capacity_limited") or cell.get("loop_detected")
                            or cell["aggregate_tps"] <= 0):
                        raise RuntimeError(f"Invalid benchmark cell: {cell}")
                    arm_state["samples"].append({
                        "round": round_id, "concurrency": cell["concurrency"],
                        "tps": cell["aggregate_tps"], "steps_per_s": cell["server_steps_per_s"],
                        "effective_accept_length": cell["server_accept_len_effective"],
                        "draft_depth": cell["server_spec_draft_tokens"] /
                        max(1, cell["server_spec_drafts"]),
                        "ttft_s": cell["ttft_p50"],
                        "effective_concurrency": cell["effective_concurrency"],
                        "avg_queue_reqs": cell["avg_queue_reqs"],
                    })
                idle()
                event(f"{arm}: round {round_id} complete: " + ", ".join(
                    f"C{cell['concurrency']}={cell['aggregate_tps']:.1f} tok/s"
                    for cell in data["results"]))
            run(["docker", "logs", CONTAINER], directory / "server.log")
            snapshot(directory)
            arm_state["medians"] = {
                str(c): {metric: statistics.median(
                    sample[metric] for sample in arm_state["samples"]
                    if sample["concurrency"] == c)
                    for metric in ["tps", "steps_per_s", "effective_accept_length",
                                   "draft_depth", "ttft_s"]}
                for c in [1, 2, 8]}
            save()

        event("restoring original Compose after comparison")
        run(compose() + ["up", "-d", "--no-deps", "model"])
        wait_ready("restored")
        run(["python3", str(BASE / "smoke.py")], result_dir / "restored-smoke.log", timeout=300)
        logs = run(["docker", "logs", CONTAINER], result_dir / "restored-server.log")
        if "one-shot max=98304, fused max=98304" not in logs:
            raise RuntimeError("Restored startup did not confirm original limits")
        snapshot(result_dir)
        idle()
        restored = True
        state["status"] = "complete"
        state["finished_utc"] = stamp()
        state["final_service"] = "original checkpoint, original Compose, oneshot 96 KiB"
        event("comparison complete; original configuration restored, NVFP4 stopped")
    except Exception as exc:
        state["status"] = "failed"
        state["error"] = str(exc)
        event(f"FAILED: {exc}")
        raise
    finally:
        if switched and not restored:
            try:
                event("recovering original deployment after failure")
                run(compose() + ["up", "-d", "--no-deps", "model"])
                wait_ready("recovered")
                state["recovery"] = "original deployment ready"
            except Exception as exc:
                state["recovery"] = str(exc)
            save()


if __name__ == "__main__":
    main()
