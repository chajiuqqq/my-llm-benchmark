#!/usr/bin/env python3
"""Build the per-context decode table from the isolated per-cell results.

Reads every `ctx-*.json` under the given cell directories (default `cells`,
`cells2`, `cells-repeat`, `cells3`), plus the ctx=0 cells of the standard
sweep, and prints a median-per-cell matrix with the raw samples so the
run-to-run spread is visible instead of hidden.

    python3 ctx-table.py [cell_dir ...]
"""

from __future__ import annotations

import glob
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "v10" / "experiments"
DEFAULT_DIRS = ("context/cells", "context/cells2", "context/cells-repeat",
                "context/cells3")
CONCURRENCIES = (1, 2, 4, 8)
INVALID = ("capacity_limited", "underfilled", "warmup_timed_out", "loop_detected")


def flags_of(cell) -> list[str]:
    marked = [key for key in INVALID if cell.get(key)]
    if cell.get("num_errors"):
        marked.append(f"errors={cell['num_errors']}")
    return marked


def add(samples, cell, tag):
    cell = dict(cell)
    cell["_tag"] = tag
    samples[(cell["context_tokens"], cell["concurrency"])].append(cell)


def collect(dirs):
    samples: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for name in dirs:
        for path in sorted(glob.glob(str(ROOT / name / "ctx-*.json"))):
            tag = Path(path).parent.name
            for cell in json.loads(Path(path).read_text())["results"]:
                add(samples, cell, tag)
    for path in sorted(glob.glob(str(ROOT / "standard" / "reruns" / "*.json"))):
        for cell in json.loads(Path(path).read_text())["results"]:
            if cell["context_tokens"] == 0:
                add(samples, cell, "sweep-rerun")
    sweep = ROOT / "standard" / "decode.json"
    if sweep.exists():
        for cell in json.loads(sweep.read_text())["results"]:
            if cell["context_tokens"] == 0:
                add(samples, cell, "sweep")
    return samples


def label(context: int) -> str:
    return "0" if context == 0 else f"{context // 1024}K"


def median(samples, context, concurrency, key):
    # Cells the client itself marked as invalid (queue never drained, warmup
    # timed out, ...) must not move the median; they are listed separately.
    cells = [cell for cell in samples.get((context, concurrency), [])
             if not flags_of(cell)]
    if not cells:
        return None
    return statistics.median(cell[key] for cell in cells)


def main() -> int:
    dirs = tuple(sys.argv[1:]) or DEFAULT_DIRS
    samples = collect(dirs)
    contexts = sorted({key[0] for key in samples})

    print("## 原始样本 (aggregate tok/s)")
    print()
    for context in contexts:
        parts = []
        for concurrency in CONCURRENCIES:
            cells = samples.get((context, concurrency))
            if not cells:
                continue
            values = ", ".join(f"{c['aggregate_tps']:.1f}"
                               for c in sorted(cells, key=lambda c: c["aggregate_tps"]))
            parts.append(f"C{concurrency} n={len(cells)} [{values}]")
        print(f"- {label(context):>4}: " + "   ".join(parts))

    def matrix(title, key, digits):
        print()
        print(f"## {title}")
        print()
        # Counts differ per cell, so they live in the raw-sample list above
        # rather than in one row-level column that would misread as per-cell.
        print("| 上下文 | " + " | ".join(f"C{c}" for c in CONCURRENCIES) + " |")
        print("|---:|" + "---:|" * len(CONCURRENCIES))
        for context in contexts:
            cells = []
            for concurrency in CONCURRENCIES:
                value = median(samples, context, concurrency, key)
                cells.append("—" if value is None else f"{value:.{digits}f}")
            print(f"| {label(context)} | " + " | ".join(cells) + " |")

    matrix("合计输出 TPS (tok/s)，中位数", "aggregate_tps", 1)
    matrix("engine steps/s，中位数", "server_steps_per_s", 2)
    matrix("接受长度 tokens/step，中位数", "server_accept_len_effective", 2)
    matrix("TTFT p50 (s)，中位数", "ttft_p50", 3)

    print()
    print("## 每路均摊 tok/s（合计中位数 ÷ 并发）")
    print()
    print("| 上下文 | C2 | C4 | C8 |")
    print("|---:|---:|---:|---:|")
    for context in contexts:
        cells = []
        for concurrency in (2, 4, 8):
            value = median(samples, context, concurrency, "aggregate_tps")
            cells.append("—" if value is None else f"{value / concurrency:.1f}")
        print(f"| {label(context)} | " + " | ".join(cells) + " |")

    bad = [
        (label(ctx), concurrency, cell["_tag"], ",".join(flags_of(cell)))
        for (ctx, concurrency), cells in sorted(samples.items()) for cell in cells
        if flags_of(cell)
    ]
    print()
    print(f"## 有效性标志：{'无' if not bad else ''}")
    for ctx, concurrency, tag, flags in bad:
        print(f"- {ctx} C{concurrency} [{tag}] {flags}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
