#!/usr/bin/env python3
"""Run the local decode benchmark against a model endpoint and retain raw artifacts."""
import argparse
from collections import deque
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import subprocess
import sys


BUNDLED_BENCH = Path(__file__).with_name("llm_decode_bench.py").resolve()
# v0.7.9 limits standalone prefill to 128K even on larger models.
BUNDLED_PREFILL_LIMIT = 131072


def parse_context(spec):
    label = spec.strip().lower()
    if not label:
        raise ValueError("empty context")
    if label.endswith("k"):
        value = int(label[:-1]) * 1024
    else:
        value = int(label)
    if value < 0:
        raise ValueError("negative context")
    return label, value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_dir", nargs="?", type=Path,
                        help="New local result directory (default: results/<UTC timestamp> beside run.py)")
    parser.add_argument("--model", default="DeepSeek-V4.1-Flash")
    parser.add_argument("--host", default="http://127.0.0.1:8000")
    parser.add_argument("--python", default=sys.executable, help="Local Python interpreter for the benchmark")
    parser.add_argument("--bench", type=Path, default=BUNDLED_BENCH,
                        help="Local benchmark script (default: llm_decode_bench.py beside run.py)")
    parser.add_argument("--kv-budget", type=int, required=True)
    parser.add_argument("--model-context-limit", type=int, default=131072)
    parser.add_argument("--max-tokens", type=int, default=8192)
    parser.add_argument("--context-margin", type=int, default=1024)
    parser.add_argument("--concurrency", default="1,2,4,8,16,32")
    parser.add_argument("--contexts", help="Optional comma-separated decode contexts (e.g. 0,4k,32k,128k,256k)")
    parser.add_argument("--prefill-contexts", default="8k,32k", help="Comma-separated cold prefill contexts")
    parser.add_argument("--prefill-duration", type=float, help="Cold prefill window seconds (defaults to --duration)")
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--duration", type=float, default=30)
    parser.add_argument("--warmup", type=float, default=15)
    parser.add_argument("--cell-warmup-timeout", type=float, default=600)
    parser.add_argument("--suite", choices=("full", "legacy", "tuned"), default="full")
    parser.add_argument("--local-dir", type=Path, help="Override the local result directory")
    parser.add_argument("--phase-file", type=Path, help="Optional file updated with current job filename")
    parser.add_argument("--strict-contexts", action="store_true", help="Reject rather than reduce context input")
    parser.add_argument("--dry-run", action="store_true", help="Print plan without running jobs or writing files")
    args = parser.parse_args()
    prefill_duration = args.duration if args.prefill_duration is None else args.prefill_duration
    if min(args.kv_budget, args.model_context_limit, args.max_tokens, args.rounds) <= 0:
        parser.error("budgets, max-tokens and rounds must be positive")
    timings = (args.duration, prefill_duration, args.warmup, args.cell_warmup_timeout)
    if (not all(map(math.isfinite, timings)) or args.context_margin < 0 or args.duration <= 0
            or prefill_duration <= 0 or args.warmup < 0 or args.cell_warmup_timeout <= 0):
        parser.error("invalid margin or timing")
    try:
        concurrency = [int(item) for item in args.concurrency.split(",")]
        if not concurrency or min(concurrency) <= 0 or len(set(concurrency)) != len(concurrency):
            raise ValueError
    except ValueError:
        parser.error("concurrency must contain unique positive integers")
    bench = args.bench.resolve()
    if not bench.is_file():
        parser.error(f"local benchmark script not found: {bench}")
    try:
        prefill_contexts = [parse_context(item)[1] for item in args.prefill_contexts.split(",")]
        if min(prefill_contexts) <= 0 or len(set(prefill_contexts)) != len(prefill_contexts):
            raise ValueError
    except ValueError:
        parser.error("prefill contexts must contain unique positive token counts")
    # Upstream v0.7.9 drops inputs above the model limit minus 64 tokens.
    prefill_limit = args.model_context_limit - 64
    if bench == BUNDLED_BENCH:
        prefill_limit = min(prefill_limit, BUNDLED_PREFILL_LIMIT)
    if max(prefill_contexts) > prefill_limit:
        parser.error(f"prefill context exceeds this benchmark's limit of {prefill_limit} tokens")
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    local_dir = (args.local_dir or args.result_dir or Path(__file__).parent / "results" / timestamp).resolve()
    common = [args.python, str(bench), "--host", args.host, "--model", args.model,
              "--display-mode", "plain", "--no-hw-monitor", "--no-resume", "--respect-eos",
              "--temperature", "1", "--token-targeting", "exact", "--max-tokens", str(args.max_tokens),
              "--decode-warmup-seconds", str(args.warmup), "--kv-budget", str(args.kv_budget)]
    available = args.model_context_limit - args.max_tokens - args.context_margin
    if args.contexts:
        try:
            parsed = [parse_context(item) for item in args.contexts.split(",")]
        except ValueError:
            parser.error("contexts must be non-negative integers or Nk labels")
        if len({tokens for _, tokens in parsed}) != len(parsed):
            parser.error("contexts must contain unique token counts")
        contexts = []
        for label, requested in parsed:
            if requested == 0:
                contexts.append(("0", 0))
            else:
                if available <= 0:
                    parser.error("model context limit cannot fit output and calibration margin")
                if args.strict_contexts and available < requested:
                    parser.error(f"{label} input cannot fit; raise model-context-limit or omit --strict-contexts")
                contexts.append((label, min(requested, available)))
        if any(tokens > 0 for _, tokens in contexts):
            common += ["--cell-warmup-timeout-seconds", str(args.cell_warmup_timeout)]
    else:
        contexts = [("0", 0)]
        if args.suite == "full":
            if available < 32768:
                parser.error("model context limit cannot fit 32K plus output and calibration margin")
            if args.strict_contexts and available < 131072:
                parser.error("128K input cannot fit; raise model-context-limit or omit --strict-contexts")
            contexts += [("4k", 4096), ("32k", 32768), ("128k", min(131072, available))]
            common += ["--cell-warmup-timeout-seconds", str(args.cell_warmup_timeout)]
    jobs = []
    cells = []
    for round_id in range(1, args.rounds + 1):
        suffix = "" if args.rounds == 1 else f"-{round_id}"
        def add(name, options, label=None, tokens=None, levels=None):
            filename = f"{name}{suffix}.json"
            command = [*common, *options, "--output", str(local_dir / filename)]
            jobs.append({"file": filename, "round": round_id, "label": label,
                         "context_tokens": tokens, "concurrency": levels, "command": command})
        for label, tokens in contexts:
            name = "decode" if tokens == 0 else f"decode-{label}"
            add(name, ["--skip-prefill", "--concurrency", args.concurrency, "--contexts", str(tokens),
                       "--duration", str(args.duration)], label, tokens, concurrency)
        if args.suite == "tuned":
            add("decode-repeat", ["--skip-prefill", "--concurrency", "1,4,8", "--contexts", "0",
                                  "--duration", str(args.duration)], "0", 0, [1, 4, 8])
        add("prefill", ["--prefill-only", "--contexts", "0", "--prefill-contexts", args.prefill_contexts,
                        "--prefill-duration", str(prefill_duration), "--prefill-metric", "client"])
        if args.suite == "tuned":
            add("decode-repeat-high", ["--skip-prefill", "--concurrency", "2,16,32", "--contexts", "0",
                                       "--duration", str(args.duration)], "0", 0, [2, 16, 32])
    for label, tokens in contexts:
        for level in concurrency:
            cells.append({"label": label, "context_tokens": tokens, "concurrency": level,
                          "kv_budget_exceeded": level * (tokens + args.max_tokens) > args.kv_budget})
    manifest = {"created_utc": timestamp, "suite": args.suite, "rounds": args.rounds,
                "settings": {key: str(value) if isinstance(value, Path) else value
                             for key, value in vars(args).items()}, "contexts": dict(contexts),
                "prefill_contexts": prefill_contexts,
                "planned_cells": cells, "jobs": jobs}
    print(json.dumps({"contexts": dict(contexts), "local_dir": str(local_dir), "rounds": args.rounds}, indent=2))
    for job in jobs:
        print(shlex.join(job["command"]), flush=True)
    if args.dry_run:
        return
    manifest["benchmark"] = {"local_path": str(bench), "sha256": hashlib.sha256(bench.read_bytes()).hexdigest()}
    # Exclusive directories: --no-resume must never replace an older run.
    local_dir.mkdir(parents=True, exist_ok=False)
    (local_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    # Preserve the fingerprinted client version across every job.
    bench_env = {**os.environ, "LLM_BENCH_NO_UPDATE_CHECK": "1"}
    failure = None
    for job in jobs:
        if args.phase_file:
            args.phase_file.write_text(job["file"] + "\n")
        output = local_dir / job["file"]
        log_path = output.with_suffix(".log")
        with log_path.open("w") as log:
            print(f"Running {job['file']}", flush=True)
            try:
                result = subprocess.run(job["command"], stdout=log, stderr=subprocess.STDOUT, env=bench_env)
            except OSError as exc:
                job["error"] = f"Could not start benchmark: {exc}"
                log.write(job["error"] + "\n")
            else:
                job["exit_code"] = result.returncode
                if result.returncode:
                    job["error"] = f"Benchmark exited with code {result.returncode}"
                elif not output.is_file():
                    job["error"] = "Benchmark exited without writing its result JSON"
        (local_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        if "error" in job:
            failure = (job["error"], log_path)
            break
    if args.phase_file:
        args.phase_file.write_text("done\n")
    summary = subprocess.run([sys.executable, str(Path(__file__).with_name("summarize.py")), str(local_dir)])
    print(f"Artifacts: {local_dir}", flush=True)
    if failure:
        reason, log_path = failure
        print(f"{log_path.stem}: {reason}. Log: {log_path}", file=sys.stderr)
        with log_path.open(encoding="utf-8", errors="replace") as log:
            sys.stderr.writelines(deque(log, maxlen=30))
    if failure or summary.returncode:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
