#!/usr/bin/env python3
"""Collect matched medians for the three-way oneshot comparison card.

Reads three shared-runner result directories (before = original checkpoint with
B12X oneshot enabled, after = original checkpoint with oneshot disabled, and
nvfp4 = NVFP4 checkpoint with oneshot disabled) and prints JSON with
throughput/steps/accept by concurrency at context 0, throughput by context
(0/4k/32k/128k) at C1 and C32, and cold prefill rate.
"""
import argparse
import json
import statistics as st
from pathlib import Path

CONCURRENCY = [1, 2, 4, 8, 16, 32]
CONTEXTS = [("0", "decode"), ("4k", "decode-4k"), ("32k", "decode-32k"), ("128k", "decode-128k")]


def load_cell(run, name, concurrency, round_ids):
    rows = []
    for round_id in round_ids:
        path = run / f"{name}-{round_id}.json"
        if path.is_file():
            data = json.loads(path.read_text())
            rows.append(next(x for x in data["results"] if x["concurrency"] == concurrency))
    if not rows:
        return {}
    return {
        "rounds": len(rows),
        "tps": st.median(x["aggregate_tps"] for x in rows),
        "steps_s": st.median(x.get("server_steps_per_s", 0) for x in rows),
        "accept": st.median(x.get("server_accept_len_effective", 0) for x in rows),
        "ttft_p50": st.median(x.get("ttft_p50", 0) for x in rows),
        "tpot_p50": st.median(x.get("inter_token_latency_p50", 0) for x in rows),
        "draft_tokens": st.median(x.get("server_spec_draft_tokens", 0) for x in rows),
        "drafts": st.median(x.get("server_spec_drafts", 1) for x in rows),
        "ok": all(x.get("num_errors") in (0, None) and not x.get("capacity_limited")
                  and not x.get("underfilled") and not x.get("failure_reason") for x in rows),
    }


def load_prefill(run, round_ids):
    out = {}
    for key in ["8192", "32768"]:
        per = []
        for round_id in round_ids:
            path = run / f"prefill-{round_id}.json"
            if path.is_file():
                per.append(json.loads(path.read_text())["prefill"][key])
        if per:
            out[key] = {
                "tokens": per[0]["prompt_tokens"],
                "ttft_s": st.median(x["ttft_seconds"] for x in per),
                "tps": st.median(x["tok_per_sec"] for x in per),
            }
    return out


def summarize(label, run, rounds):
    round_ids = list(range(1, rounds + 1))
    return {
        "label": label,
        "dir": str(run),
        "by_concurrency": {str(c): load_cell(run, "decode", c, round_ids) for c in CONCURRENCY},
        "by_context": {
            f"c{c}": {ctx: load_cell(run, name, c, round_ids) for ctx, name in CONTEXTS}
            for c in (1, 32)
        },
        "prefill": load_prefill(run, round_ids),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--nvfp4", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = {
        "before": summarize("before", args.before, args.rounds),
        "after": summarize("after", args.after, args.rounds),
        "nvfp4": summarize("nvfp4", args.nvfp4, args.rounds),
    }
    payload = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(payload)
    print(payload)


if __name__ == "__main__":
    main()
