#!/usr/bin/env python3
"""Emit cross-round medians for the oneshot-off context validation run."""
import json
import statistics as st
import sys
from pathlib import Path

RUN = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("bench-oneshot-off-ctx-20261013")
CONTEXTS = [("0", "decode"), ("4k", "decode-4k"), ("32k", "decode-32k"), ("128k", "decode-128k")]
CONCURRENCY = [1, 2, 4, 8, 16, 32]
METRICS = [
    ("tps", "aggregate_tps"),
    ("steps_s", "server_steps_per_s"),
    ("accept", "server_accept_len_effective"),
    ("draft", "server_spec_draft_tokens"),
    ("drafts", "server_spec_drafts"),
    ("ttft_p50", "ttft_p50"),
    ("tpot_p50", "inter_token_latency_p50"),
]


def median_cell(name, concurrency, field):
    values = []
    for round_id in range(1, 6):
        data = json.loads((RUN / f"{name}-{round_id}.json").read_text())
        cell = next(x for x in data["results"] if x["concurrency"] == concurrency)
        values.append(cell.get(field))
    return st.median(values)


print("context concurrency " + " ".join(metric for metric, _ in METRICS) + " depth")
for label, name in CONTEXTS:
    for concurrency in CONCURRENCY:
        parts = [f"{median_cell(name, concurrency, field):.4g}" for _, field in METRICS]
        depth = median_cell(name, concurrency, "server_spec_draft_tokens") / max(
            1, median_cell(name, concurrency, "server_spec_drafts"))
        print(f"{label} {concurrency} " + " ".join(parts) + f" {depth:.2f}")

print("=== prefill ===")
for key in ["8192", "32768"]:
    rows = [json.loads((RUN / f"prefill-{r}.json").read_text())["prefill"][key] for r in range(1, 6)]
    print(key, "tokens", rows[0]["prompt_tokens"],
          "ttft_med", round(st.median(x["ttft_seconds"] for x in rows), 3),
          "tps_med", round(st.median(x["tok_per_sec"] for x in rows), 1),
          "samples", rows[0]["samples"])
