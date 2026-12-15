"""Summarize the archived Qwen3.8 vLLM bench serve JSON files.

The script reads the original result files without changing them and writes a
compact CSV that can accompany the Markdown report.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path


SOURCE = Path(r"C:\Users\01260094\Desktop\vllm-bench\vllm-bench\bench-results")
OUTPUT = Path(__file__).parent.parent / "data" / "qwen38-bench-matrix.csv"
PATTERN = re.compile(r"qwen38-(\d+k|\d+)-(\d+k|\d+)-c(\d+)\.json$")


def target_tokens(value: str) -> int:
    return int(value[:-1]) * 1024 if value.endswith("k") else int(value)


def main() -> None:
    rows = []
    for path in sorted(SOURCE.rglob("*.json")):
        match = PATTERN.fullmatch(path.name)
        if not match:
            raise ValueError(f"Unexpected result filename: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        target_input, target_output, concurrency = match.groups()
        if data["max_concurrency"] != int(concurrency):
            raise ValueError(f"Concurrency mismatch: {path}")
        if data["completed"] + data["failed"] != data["num_prompts"]:
            raise ValueError(f"Request count mismatch: {path}")
        row = {
            "group": path.parent.name,
            "file": path.name,
            "result_timestamp_raw": data["date"],
            "target_input_tokens_from_filename": target_tokens(target_input),
            "target_output_tokens_from_filename": target_tokens(target_output),
            "concurrency_limit": int(concurrency),
            "requests": data["num_prompts"],
            "completed": data["completed"],
            "failed": data["failed"],
            "duration_s": data["duration"],
            "mean_actual_input_tokens": data["total_input_tokens"] / data["completed"],
            "mean_actual_output_tokens": data["total_output_tokens"] / data["completed"],
            "output_throughput_tok_s": data["output_throughput"],
            "total_token_throughput_tok_s": data["total_token_throughput"],
            "request_throughput_req_s": data["request_throughput"],
            "mean_ttft_ms": data["mean_ttft_ms"],
            "p95_ttft_ms": data["p95_ttft_ms"],
            "mean_itl_ms": data["mean_itl_ms"],
            "p95_itl_ms": data["p95_itl_ms"],
            "mean_e2el_ms": data["mean_e2el_ms"],
            "p95_e2el_ms": data["p95_e2el_ms"],
        }
        rows.append(row)
    if len(rows) != 27:
        raise ValueError(f"Expected 27 result files, found {len(rows)}")
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {OUTPUT}")
    for row in rows:
        print(
            f"{row['group']}/{row['file']} | {row['result_timestamp_raw']} | "
            f"{row['completed']}/{row['requests']} | {row['duration_s']:.1f}s | "
            f"in {row['mean_actual_input_tokens']:.1f} out {row['mean_actual_output_tokens']:.1f} | "
            f"{row['output_throughput_tok_s']:.2f} tok/s | "
            f"TTFT {row['mean_ttft_ms']:.0f}/{row['p95_ttft_ms']:.0f}ms | "
            f"ITL {row['mean_itl_ms']:.1f}ms | E2E {row['mean_e2el_ms']/1000:.1f}s"
        )


if __name__ == "__main__":
    main()
