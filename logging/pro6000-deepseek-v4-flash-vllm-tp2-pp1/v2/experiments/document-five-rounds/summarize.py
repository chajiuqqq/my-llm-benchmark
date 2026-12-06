#!/usr/bin/env python3
"""Print all five rounds and medians without discarding invalid cells."""
import json
import statistics
from pathlib import Path

root = Path(__file__).resolve().parent
rows = {1: [], 8: []}
prefill = []
for round_id in range(1, 6):
    decode = json.loads((root / f"decode-{round_id}.json").read_text())
    for cell in decode["results"]:
        concurrency = cell["concurrency"]
        if concurrency not in rows:
            continue
        invalid = {
            key: cell.get(key)
            for key in ("num_errors", "capacity_limited", "underfilled", "warmup_timed_out", "loop_detected")
            if cell.get(key)
        }
        if cell["aggregate_tps"] <= 0:
            invalid["aggregate_tps"] = cell["aggregate_tps"]
        if invalid:
            raise RuntimeError(f"Invalid round {round_id}, C{concurrency}: {invalid}")
        rows[concurrency].append(cell)
    data = json.loads((root / f"prefill-{round_id}.json").read_text())
    prefill.append(data["prefill"]["32768"])

print("| 指标 | 五轮样本 | 中位数 | 文档 | 差异 |")
print("|---|---|---:|---:|---:|")
for concurrency, reference in ((1, 212.5), (8, 667.5)):
    values = [cell["aggregate_tps"] for cell in rows[concurrency]]
    if len(values) != 5:
        raise RuntimeError(f"Expected five C{concurrency} samples, got {len(values)}")
    median = statistics.median(values)
    samples = ", ".join(f"{value:.1f}" for value in values)
    print(f"| C{concurrency} 输出 TPS | {samples} | {median:.1f} | {reference:.1f} | {(median/reference-1)*100:+.1f}% |")
values = [cell["client_tok_per_sec"] for cell in prefill]
median = statistics.median(values)
samples = ", ".join(f"{value:.0f}" for value in values)
print(f"| 32K prefill tok/s | {samples} | {median:.0f} | 11392 | {(median/11392-1)*100:+.1f}% |")
for concurrency, cells in rows.items():
    print(f"C{concurrency} verifier steps/s: " + ", ".join(f"{cell['server_steps_per_s']:.2f}" for cell in cells))
    print(f"C{concurrency} effective tokens/step: " + ", ".join(f"{cell['server_accept_len_effective']:.3f}" for cell in cells))
print("32K sample counts: " + ", ".join(str(cell["samples"]) for cell in prefill))
