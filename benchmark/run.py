#!/usr/bin/env python3
"""Run smoke, quick and context benchmarks while retaining raw artifacts."""
import argparse
import base64
from collections import deque
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import struct
import subprocess
import sys
import time
import urllib.request
import zlib


BUNDLED_BENCH = Path(__file__).with_name("llm_decode_bench.py").resolve()
PROMPTS = {
    "prose": "Write a vivid 700-word short story about a coastal lighthouse keeper who discovers a weathered brass cylinder washed ashore after an autumn storm.",
    "code": "Write a thread-safe Python LRU cache class supporting get, put, delete, and TTL expiration in O(1) average time, with full type hints, docstrings, and five pytest unit tests.",
    "image": "Describe the colors and layout of this image, then write a concise 150-word essay about contrast in visual design.",
}
AGENT_TOOLS = [
    {"type": "function", "function": {"name": name, "description": description,
     "parameters": {"type": "object", "properties": properties, "required": required}}}
    for name, description, properties, required in [
        ("read_file", "Read a UTF-8 source file.", {"path": {"type": "string"}}, ["path"]),
        ("search_code", "Search repository files.", {"pattern": {"type": "string"}}, ["pattern"]),
        ("edit_file", "Replace an exact file snippet.", {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, ["path", "old_text", "new_text"]),
        ("run_command", "Run a shell command.", {"command": {"type": "string"}}, ["command"]),
        ("list_files", "List a directory.", {"directory": {"type": "string"}}, ["directory"]),
        ("git_diff", "Show uncommitted changes.", {}, []),
    ]
]
AGENT_SCENARIOS = [
    {"id": "agent_retry_bug", "prompt": "Our HTTP worker pool in src/http_pool.py hangs under 429 rate limits and leaks connections on retries. Inspect src/http_pool.py and search for Retry-After handling before proposing any edit.",
     "result": {"path": "src/http_pool.py", "content": "HTTPError 429 reads Retry-After; retry loop lacks timeout and closes no responses."},
     "followup": "Identify the retry bugs and write the complete fixed Python Pool class with clean context management and unit tests."},
    {"id": "agent_kv_allocator", "prompt": "Check tests/test_block_manager.py because our paged KV block allocator failed with refcount underflow after prefix eviction.",
     "result": {"path": "tests/test_block_manager.py", "content": "evict_lru removes p0 while s2 still holds a reference."},
     "followup": "Explain the root cause and write a self-contained Python BlockManager with LRU eviction of zero-refcount cached prefixes and edge-case tests."},
    {"id": "agent_sql_migration", "prompt": "List files under migrations/ so we can plan a zero-downtime Postgres migration that backfills tenant_id on a 90M-row events table.",
     "result": {"directory": "migrations", "files": ["001_init.sql", "002_events_partitioned.sql", "003_add_org_index.sql"]},
     "followup": "Provide a four-phase zero-downtime PostgreSQL migration plan with exact SQL, batched Python backfill, constraints, concurrent index creation and rollback."},
    {"id": "agent_cuda_align", "prompt": "Search the codebase for 'indexer_compress_ratio' to find where sparse attention prefill chunks split and why non-multiple-of-4 chunks assert.",
     "result": {"matches": ["scheduler.py: chunk_len = min(rem, max_batched_tokens)", "qsa.py: assert prefix_len % 4 == 0"]},
     "followup": "Design the scheduler and QSA alignment fix, including Python pseudocode and tests for prompt lengths 2047, 2048, 2051 and 2052."},
]


def parse_context(spec):
    label = spec.strip().lower()
    if not label:
        raise ValueError("empty context")
    value = int(label[:-1]) * 1024 if label.endswith("k") else int(label)
    if value < 0:
        raise ValueError("negative context")
    return label, value


def synthetic_image():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    row = b"\x00" + bytes((220, 30, 30)) * 256 + bytes((30, 60, 220)) * 256
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 512, 512, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(row * 512)) + chunk(b"IEND", b"")


def image_data_url():
    return "data:image/png;base64," + base64.b64encode(synthetic_image()).decode("ascii")


def repeated(text):
    lines = [line.strip().lower() for line in text.splitlines() if line.strip()]
    return any(len(lines[index]) >= 6 and lines[index] == lines[index - 1] == lines[index - 2] == lines[index - 3]
               for index in range(3, len(lines)))


def chat(host, model, messages, max_tokens, timeout, tools=None, greedy=False, seed=0,
         reasoning_effort="high"):
    body = {"model": model, "messages": messages, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, "reasoning_effort": reasoning_effort,
            "chat_template_kwargs": {"reasoning_effort": reasoning_effort}}
    if greedy:
        body.update(temperature=0.0, seed=seed)
    else:
        body.update(temperature=1.0, top_p=0.95, top_k=20, seed=seed)
    if tools:
        body.update(tools=tools, tool_choice="auto")
    request = urllib.request.Request(host.rstrip("/") + "/v1/chat/completions",
                                     data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    start, first, last = time.perf_counter(), None, None
    content, reasoning, calls = [], [], {}
    usage, finish, error = {}, None, None
    with urllib.request.urlopen(request, timeout=timeout) as response:
        for raw in response:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            event = json.loads(data)
            if event.get("error"):
                error = str(event["error"])
                break
            usage = event.get("usage") or usage
            for choice in event.get("choices") or []:
                finish = choice.get("finish_reason") or finish
                delta = choice.get("delta") or {}
                fragments = [delta.get("reasoning_content") or delta.get("reasoning") or "",
                             delta.get("content") or ""]
                if delta.get("tool_calls"):
                    fragments.append("tool")
                if not any(fragments):
                    continue
                now = time.perf_counter()
                first = first or now
                last = now
                reasoning.append(fragments[0] or "")
                content.append(fragments[1] or "")
                for call in delta.get("tool_calls") or []:
                    slot = calls.setdefault(call.get("index", 0), {"id": call.get("id") or "", "function": {"name": "", "arguments": ""}})
                    slot["id"] = call.get("id") or slot["id"]
                    function = call.get("function") or {}
                    slot["function"]["name"] += function.get("name") or ""
                    slot["function"]["arguments"] += function.get("arguments") or ""
    if error:
        raise RuntimeError(error)
    end = time.perf_counter()
    prompt_tokens = int(usage.get("prompt_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or 0)
    cached_tokens = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    ttft = first - start if first else end - start
    decode_s = last - first if first and last and last > first else 0
    text, thought = "".join(content), "".join(reasoning)
    return {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
            "cached_tokens": cached_tokens, "ttft_s": ttft,
            "uncached_prompt_tokens": max(0, prompt_tokens - cached_tokens),
            "prefill_tok_s": (prompt_tokens - cached_tokens) / ttft
            if ttft > 0 and prompt_tokens > cached_tokens else 0,
            "decode_tok_s": (completion_tokens - 1) / decode_s if completion_tokens > 1 and decode_s > 0 else 0,
            "decode_s": decode_s,
            "wall_s": end - start, "finish_reason": finish, "tool_calls": list(calls.values()),
            "content": text, "reasoning": thought, "degenerated": repeated(text) or repeated(thought)}


def valid_tool_calls(sample, tools):
    """Keep calls matching the benchmark's function schemas (string parameters)."""
    schemas = {tool["function"]["name"]: tool["function"]["parameters"] for tool in tools or []}
    valid = []
    for call in sample.get("tool_calls") or []:
        function = call.get("function") if isinstance(call, dict) else None
        if not isinstance(function, dict) or not isinstance(function.get("name"), str):
            continue
        schema = schemas.get(function["name"])
        if schema is None:
            continue
        try:
            arguments = json.loads(function.get("arguments"))
        except (TypeError, ValueError):
            continue
        if not isinstance(arguments, dict) or not set(schema["required"]).issubset(arguments):
            continue
        if all(isinstance(arguments[key], str) for key in arguments.keys() & schema["properties"].keys()):
            valid.append(call)
    return valid


def run_smoke(args):
    weather_tool = [{"type": "function", "function": {"name": "get_weather", "description": "Get weather",
        "parameters": {"type": "object", "properties": {"city": {"type": "string"}, "unit": {"type": "string"}},
                       "required": ["city"]}}}]
    cases = [("text", "Reply with exactly OK and nothing else.", None, 8, "none"),
             ("arithmetic", "17 * 23. Reply with only the integer.", None, 256, "high"),
             ("tool", "Call get_weather for Atlanta in fahrenheit.", weather_tool, 128, "high")]
    rows, failures = [], []
    for name, prompt, tools, limit, reasoning_effort in cases:
        row = {"name": name, "status": "ok"}
        try:
            result = chat(args.host, args.model, [{"role": "user", "content": prompt}],
                          min(limit, args.max_tokens), args.request_timeout, tools=tools,
                          reasoning_effort=reasoning_effort)
            answer = result["content"] + result["reasoning"]
            calls = valid_tool_calls(result, tools)
            checks = {"nonempty": bool(answer.strip() or calls), "usage": result["completion_tokens"] > 0,
                      "no_loop": not result["degenerated"]}
            if name == "text":
                checks["expected_ok"] = result["content"].strip() == "OK"
            elif name == "arithmetic":
                checks["expected_391"] = "391" in answer
            else:
                checks["expected_tool"] = bool(calls)
            row.update(checks=checks, sample=result)
            row["status"] = "ok" if all(checks.values()) else "failed"
        except Exception as exc:
            row.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        if row["status"] != "ok":
            failures.append(name)
        rows.append(row)
        print(f"smoke {name}: {row['status']}", flush=True)
    return {"mode": "smoke", "model": args.model, "rounds": 1, "max_tokens": args.max_tokens,
            "cases": rows, "status": "ok" if not failures else "failed"}


def quick_cells():
    image = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": image_data_url()}},
                                           {"type": "text", "text": PROMPTS["image"]}]}]
    cells = []
    for workload in ("prose", "code", "image"):
        messages = image if workload == "image" else [{"role": "user", "content": PROMPTS[workload]}]
        for greedy in (True, False):
            cells.append({"name": f"{workload}_{'t0' if greedy else 't1'}", "workload": workload,
                          "messages": messages, "greedy": greedy, "agent": False})
    for scenario in AGENT_SCENARIOS:
        cells.append({"name": scenario["id"], "workload": "agent", "greedy": False, "agent": True, **scenario})
    return cells


def run_quick_cell(args, cell, round_id, index):
    row = {"name": cell["name"], "workload": cell["workload"], "round": round_id, "concurrency": 1, "samples": []}
    try:
        if cell["agent"]:
            messages = [{"role": "system", "content": "You are a senior systems engineer in a coding agent harness. Use the available tools and synthesize a concrete solution."},
                        {"role": "user", "content": cell["prompt"]}]
            first = chat(args.host, args.model, messages, args.max_tokens, args.request_timeout,
                         tools=AGENT_TOOLS, seed=1000 + index)
            first_calls = valid_tool_calls(first, AGENT_TOOLS)
            # Only a call with an ID can be paired with a tool result.
            selected = next((call for call in first_calls if call.get("id")), None)
            assistant = {"role": "assistant", "content": first["content"]}
            result_message = None
            if selected is not None:
                tool_call = {**selected, "type": "function"}
                assistant["tool_calls"] = [tool_call]
                result_message = {"role": "tool", "tool_call_id": tool_call["id"],
                                  "content": json.dumps(cell["result"])}
            messages = messages + [assistant] + ([result_message] if result_message else [])
            messages.append({"role": "user", "content": ("" if result_message else "Tool output:\n" + json.dumps(cell["result"]) + "\n\n") + cell["followup"]})
            second = chat(args.host, args.model, messages, args.max_tokens, args.request_timeout,
                          tools=AGENT_TOOLS, seed=1001 + index)
            samples = [first, second]
            total_tokens = sum(sample["completion_tokens"] - 1 for sample in samples)
            total_decode = sum(sample["decode_s"] for sample in samples)
            row.update(samples=samples, tool_called=selected is not None,
                       aggregate_decode_tok_s=total_tokens / total_decode if total_decode > 0 else 0,
                       ttft_s=sum(sample["ttft_s"] for sample in samples),
                       prompt_tokens=sum(sample["prompt_tokens"] for sample in samples),
                       completion_tokens=sum(sample["completion_tokens"] for sample in samples),
                       uncached_prompt_tokens=sum(sample["uncached_prompt_tokens"] for sample in samples),
                       cached_tokens=sum(sample["cached_tokens"] for sample in samples),
                       degenerated=any(sample["degenerated"] for sample in samples),
                       empty=not (first_calls or valid_tool_calls(second, AGENT_TOOLS)
                                  or any((sample["content"] + sample["reasoning"]).strip() for sample in samples)))
        else:
            sample = chat(args.host, args.model, cell["messages"], args.max_tokens, args.request_timeout,
                          greedy=cell["greedy"], seed=index)
            row.update(samples=[sample], aggregate_decode_tok_s=sample["decode_tok_s"], ttft_s=sample["ttft_s"],
                       prompt_tokens=sample["prompt_tokens"], completion_tokens=sample["completion_tokens"],
                       uncached_prompt_tokens=sample["uncached_prompt_tokens"],
                       cached_tokens=sample["cached_tokens"], degenerated=sample["degenerated"],
                       empty=not (sample["content"] + sample["reasoning"]).strip())
        row["status"] = "ok" if not row["degenerated"] and not row["empty"] else "invalid"
    except Exception as exc:
        row.update(status="failed", error=f"{type(exc).__name__}: {exc}")
    return row


def run_quick(args, round_id=1):
    cells = quick_cells()
    rows = [run_quick_cell(args, cell, round_id, (round_id - 1) * len(cells) + index)
            for index, cell in enumerate(cells)]
    for row in rows:
        print(f"quick {row['name']} r{round_id}: {row['status']} {row.get('aggregate_decode_tok_s', 0):.2f} tok/s", flush=True)
    return {"mode": "quick", "model": args.model, "round": round_id, "max_tokens": args.max_tokens,
            "concurrency": 1, "cells": rows, "status": "ok" if all(row["status"] == "ok" for row in rows) else "failed"}


def resolve_modes(args):
    aliases = {"full": "baseline", "legacy": "peak", "tuned": "peak"}
    if args.suite:
        selected = aliases[args.suite]
        print(f"warning: --suite {args.suite} is deprecated; use --mode {selected}", file=sys.stderr)
        return [selected]
    if args.mode is None:
        return ["smoke", "quick", "baseline"] + (["peak"] if args.include_peak else [])
    return [aliases.get(args.mode, args.mode)]


def resolve_contexts(args, mode):
    available = args.model_context_limit - args.max_tokens - args.context_margin
    if args.contexts:
        try:
            parsed = [parse_context(item) for item in args.contexts.split(",")]
        except ValueError:
            raise ValueError("contexts must be non-negative integers or Nk labels")
        if len({tokens for _, tokens in parsed}) != len(parsed):
            raise ValueError("contexts must contain unique token counts")
        contexts = []
        for label, requested in parsed:
            if requested and available <= 0:
                raise ValueError("model context limit cannot fit output and calibration margin")
            if requested and args.strict_contexts and available < requested:
                raise ValueError(f"{label} input cannot fit; raise model-context-limit or omit --strict-contexts")
            contexts.append((label, min(requested, available) if requested else 0))
        return contexts
    if mode == "peak":
        if available <= 0:
            raise ValueError("model context limit cannot fit output and calibration margin")
        if args.strict_contexts and available < 8192:
            raise ValueError("8k input cannot fit; raise model-context-limit or omit --strict-contexts")
        return [("8k", min(8192, available))]
    if available < 32768:
        raise ValueError("model context limit cannot fit 32K plus output and calibration margin")
    if args.strict_contexts and available < 131072:
        raise ValueError("128K input cannot fit; raise model-context-limit or omit --strict-contexts")
    return [("0", 0), ("4k", 4096), ("32k", 32768), ("128k", min(131072, available))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_dir", nargs="?", type=Path)
    parser.add_argument("--model", default="DeepSeek-V4.1-Flash")
    parser.add_argument("--host", default="http://127.0.0.1:8000")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--bench", type=Path, default=BUNDLED_BENCH)
    parser.add_argument("--kv-budget", type=int, required=True)
    parser.add_argument("--model-context-limit", type=int, default=131072)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--context-margin", type=int, default=1024)
    parser.add_argument("--concurrency", default="1,2,4,8,16,32")
    parser.add_argument("--contexts")
    parser.add_argument("--prefill-contexts", default="8k,32k", help="Deprecated; ignored")
    parser.add_argument("--prefill-duration", type=float, help="Deprecated; ignored")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--duration", type=float, default=30)
    parser.add_argument("--warmup", type=float, default=15)
    parser.add_argument("--cell-warmup-timeout", type=float, default=600)
    parser.add_argument("--request-timeout", type=float, default=600)
    parser.add_argument("--mode", choices=("smoke", "quick", "baseline", "full", "peak"),
                        help="Run one mode; default runs smoke -> quick -> baseline")
    parser.add_argument("--include-peak", action="store_true", help="Append peak to the default workflow")
    parser.add_argument("--suite", choices=("full", "legacy", "tuned"), help="Deprecated alias")
    parser.add_argument("--local-dir", type=Path)
    parser.add_argument("--phase-file", type=Path)
    parser.add_argument("--strict-contexts", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if min(args.kv_budget, args.model_context_limit, args.max_tokens, args.rounds) <= 0:
        parser.error("budgets, max-tokens and rounds must be positive")
    timings = (args.duration, args.warmup, args.cell_warmup_timeout, args.request_timeout)
    if not all(map(math.isfinite, timings)) or min(args.duration, args.cell_warmup_timeout, args.request_timeout) <= 0 or min(args.warmup, args.context_margin) < 0:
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
    modes = resolve_modes(args)
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    local_dir = (args.local_dir or args.result_dir or Path(__file__).parent / "results" / timestamp).resolve()
    manifest = {"created_utc": timestamp, "mode": args.mode, "suite": args.suite, "modes": modes,
                "rounds": args.rounds,
                "settings": {key: str(value) if isinstance(value, Path) else value
                             for key, value in vars(args).items()},
                "contexts": {}, "jobs": []}
    manifest["settings"]["bench"] = str(bench)
    manifest["settings"]["local_dir"] = str(local_dir)
    common = [args.python, str(bench), "--host", args.host, "--model", args.model,
              "--display-mode", "plain", "--no-hw-monitor", "--no-resume", "--respect-eos",
              "--temperature", "1", "--token-targeting", "exact", "--max-tokens", str(args.max_tokens),
              "--decode-warmup-seconds", str(args.warmup), "--kv-budget", str(args.kv_budget),
              "--cell-warmup-timeout-seconds", str(args.cell_warmup_timeout),
              "--stream-read-timeout-seconds", str(args.request_timeout),
              "--unique-request-prefix"]
    for mode in modes:
        if mode in ("smoke", "quick"):
            rounds = 1 if mode == "smoke" else args.rounds
            for round_id in range(1, rounds + 1):
                filename = f"{mode}.json" if rounds == 1 else f"{mode}-{round_id}.json"
                manifest["jobs"].append({"mode": mode, "file": filename, "round": round_id, "command": []})
            continue
        try:
            contexts = resolve_contexts(args, mode)
        except ValueError as exc:
            parser.error(str(exc))
        manifest["contexts"][mode] = dict(contexts)
        for round_id in range(1, args.rounds + 1):
            suffix = "" if args.rounds == 1 else f"-{round_id}"
            for label, tokens in contexts:
                filename = f"{mode}{'-' + label if tokens else ''}{suffix}.json"
                command = [*common, "--skip-prefill", "--concurrency", args.concurrency,
                           "--contexts", str(tokens), "--duration", str(args.duration), "--output", str(local_dir / filename)]
                manifest["jobs"].append({"mode": mode, "file": filename, "round": round_id, "label": label,
                                         "context_tokens": tokens, "concurrency": concurrency, "command": command})
    print(json.dumps({"modes": modes, "contexts": manifest["contexts"], "local_dir": str(local_dir), "rounds": args.rounds}, indent=2))
    for job in manifest["jobs"]:
        print(shlex.join(job["command"]) if job["command"] else f"[{job['mode']}] {job['file']}", flush=True)
    if args.dry_run:
        return
    if args.prefill_contexts != "8k,32k" or args.prefill_duration is not None:
        print("warning: standalone cold prefill removed; prefill options ignored", file=sys.stderr)
    manifest["benchmark"] = {"local_path": str(bench), "sha256": hashlib.sha256(bench.read_bytes()).hexdigest()}
    local_dir.mkdir(parents=True, exist_ok=False)
    (local_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    bench_env = {**os.environ, "LLM_BENCH_NO_UPDATE_CHECK": "1"}
    failures = []
    for job in manifest["jobs"]:
        if args.phase_file:
            args.phase_file.write_text(job["file"] + "\n")
        output = local_dir / job["file"]
        log_path = output.with_suffix(".log")
        with log_path.open("w") as log:
            print(f"Running {job['file']}", flush=True)
            try:
                if job["mode"] == "smoke":
                    result, code = run_smoke(args), 0
                elif job["mode"] == "quick":
                    result, code = run_quick(args, job["round"]), 0
                else:
                    process = subprocess.run(job["command"], stdout=log, stderr=subprocess.STDOUT, env=bench_env)
                    result, code = None, process.returncode
                if result is not None:
                    output.write_text(json.dumps(result, indent=2) + "\n")
                    if result["status"] != "ok":
                        code = 1
                job["exit_code"] = code
                if code:
                    job["error"] = f"Benchmark exited with code {code}"
                elif not output.is_file():
                    job["error"] = "Benchmark exited without writing its result JSON"
            except Exception as exc:
                job["error"] = f"Could not run benchmark: {type(exc).__name__}: {exc}"
                log.write(job["error"] + "\n")
        (local_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        if "error" in job:
            failures.append((job["error"], log_path))
            if job["mode"] == "smoke":
                break
    if args.phase_file:
        args.phase_file.write_text("done\n")
    summary = subprocess.run([sys.executable, str(Path(__file__).with_name("summarize.py")), str(local_dir)])
    print(f"Artifacts: {local_dir}", flush=True)
    for failure in failures:
        reason, log_path = failure
        print(f"{log_path.stem}: {reason}. Log: {log_path}", file=sys.stderr)
        with log_path.open(encoding="utf-8", errors="replace") as log:
            sys.stderr.writelines(deque(log, maxlen=30))
    if failures or summary.returncode:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
