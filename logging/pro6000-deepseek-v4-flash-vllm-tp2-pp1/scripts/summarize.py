#!/usr/bin/env python3
"""Compare the TP sweep cells without hiding invalid ones."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
experiments = (
    ("v1 TP3 r27", "v1/experiments/baseline"),
    ("v2 TP2 B12X", "v2/experiments/tp-scan"),
    ("v3 TP3 KK (failed)", None),
    ("v4 TP4 B12X run1", "v4/experiments/run1"),
    ("v4 TP4 B12X run2", "v4/experiments/run2"),
    ("v5 TP4 PYNCCL", "v5/experiments/tp-scan"),
    ("v6 TP4 NUMA1 util .975 (failed)", None),
    ("v7 TP4 NUMA1 util .96", "v7/experiments/tp-scan"),
    ("v8 TP2 allreduce off (failed)", None),
    ("v9 TP2 band0", "v9/experiments/band0"),
    ("v10 TP2 util .965", "v10/experiments/standard"),
)
rows = []
for label, directory in experiments:
    if directory is None:
        rows.append((label, None, None))
        continue
    decode_path = root / directory / "decode.json"
    if not decode_path.exists():
        rows.append((label, None, None))
        continue
    decode = json.loads(decode_path.read_text())
    cells = {cell["concurrency"]: cell for cell in decode["results"]}
    prefill_path = root / directory / "prefill.json"
    prefill = None
    if prefill_path.exists():
        prefill = json.loads(prefill_path.read_text())["prefill"]["32768"]
    rows.append((label, cells, prefill))


def fmt(value, digits=1):
    return "n/a" if value is None else f"{value:.{digits}f}"


print("| TP | C1 tok/s | C2 | C4 | C8 | C1 steps/s | C8 steps/s | 32K prefill |")
print("|---|---:|---:|---:|---:|---:|---:|---:|")
for label, cells, prefill in rows:
    if cells is None:
        print(f"| {label.upper()} | not runnable | | | | | | |")
        continue
    def tps(c):
        return fmt(cells[c]["aggregate_tps"]) if c in cells else "n/a"
    def steps(c):
        return fmt(cells[c]["server_steps_per_s"], 2) if c in cells else "n/a"
    pre = fmt(prefill["client_tok_per_sec"], 0) if prefill else "n/a"
    print(
        f"| {label.upper()} | {tps(1)} | {tps(2)} | {tps(4)} | {tps(8)} "
        f"| {steps(1)} | {steps(8)} | {pre} |"
    )

print()
for label, cells, prefill in rows:
    if cells is None:
        continue
    for concurrency in sorted(cells):
        cell = cells[concurrency]
        flags = {
            key: cell.get(key)
            for key in ("num_errors", "capacity_limited", "underfilled", "warmup_timed_out", "loop_detected")
            if cell.get(key)
        }
        print(
            f"{label.upper()} C{concurrency}: tps={cell['aggregate_tps']:.1f} "
            f"steps={cell['server_steps_per_s']:.2f} "
            f"accept_len={cell['server_accept_len_effective']:.3f} "
            f"ttft_p50={cell['ttft_p50']:.3f} flags={flags or 'clean'}"
        )
