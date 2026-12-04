#!/usr/bin/env python3
"""Render the context-resolution sweep written by ctx-sweep.sh."""

from __future__ import annotations

import json
import sys
from pathlib import Path

INVALID = ("capacity_limited", "underfilled", "warmup_timed_out", "loop_detected")


def cells(path: Path):
    data = json.loads(path.read_text())
    out = []
    for cell in data.get("results", []):
        flags = [key for key in INVALID if cell.get(key)]
        if cell.get("num_errors"):
            flags.append(f"errors={cell['num_errors']}")
        out.append((cell, flags))
    return out


def fmt(value, digits=1):
    if value is None:
        return "n/a"
    if isinstance(value, float) and value < 0:
        return "invalid"
    return f"{value:.{digits}f}"


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")

    rows: dict[int, dict[int, tuple[dict, list[str]]]] = {}
    for name in ("decode-ctx-mid.json", "decode-ctx-long.json"):
        path = root / name
        if not path.exists():
            continue
        for cell, flags in cells(path):
            rows.setdefault(cell["context_tokens"], {})[cell["concurrency"]] = (cell, flags)
    if not rows:
        print(f"no decode-ctx-*.json under {root}", file=sys.stderr)
        return 1

    concurrencies = sorted({c for row in rows.values() for c in row})
    header = " | ".join(f"C{c} tok/s" for c in concurrencies)
    print(f"| 上下文 tokens | {header} | {header.replace('tok/s', 'steps/s')} | accept_len |")
    print("|---:|" + "---:|" * (2 * len(concurrencies)) + "---:|")
    for context in sorted(rows):
        tps, steps, accept = [], [], []
        for concurrency in concurrencies:
            cell, flags = rows[context].get(concurrency, (None, None))
            if cell is None:
                tps.append("n/a")
                steps.append("n/a")
                accept.append("n/a")
                continue
            mark = "" if not flags else f" ({','.join(flags)})"
            tps.append(fmt(cell["aggregate_tps"]) + mark)
            steps.append(fmt(cell["server_steps_per_s"], 2) + mark)
            accept.append(fmt(cell["server_accept_len_effective"], 2))
        joined_tps = " | ".join(tps)
        joined_steps = " | ".join(steps)
        joined_accept = " | ".join(accept)
        print(f"| {context:,} | {joined_tps} | {joined_steps} | {joined_accept} |")

    prefill_path = root / "prefill-ctx.json"
    if prefill_path.exists():
        prefill = json.loads(prefill_path.read_text())["prefill"]
        print()
        print("| 名义输入 | 实际 tokens | TTFT (s) | 输入 tok/s | 样本 |")
        print("|---:|---:|---:|---:|---:|")
        for key in sorted(prefill, key=lambda k: int(k)):
            entry = prefill[key]
            print(
                f"| {int(key)//1024}K | {entry['prompt_tokens']:,} "
                f"| {entry['client_ttft_seconds']:.3f} "
                f"| {entry['client_tok_per_sec']:.0f} | {entry['samples']} |"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
