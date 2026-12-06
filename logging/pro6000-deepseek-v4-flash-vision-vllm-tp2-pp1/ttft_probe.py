#!/usr/bin/env python3
"""Measure C=1 TTFT (time to first streamed token) for very long prompts.

The shared llm_decode_bench caps its standalone prefill profile at 128k, so
200k/500k prompts are measured here instead. Every request carries a unique
random prefix, so prefix caching cannot turn the prefill into a cache hit and
TTFT stays a real cold-prefill number.

Run inside the inference container (needs httpx):
  /opt/venv/bin/python /opt/lil/bench/ttft_probe.py --contexts 8192,200000,500000
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import string
import time

import httpx

BLOCK = (
    "The quick brown fox jumps over the lazy dog while the harbour crane lifts a "
    "container onto the freighter and the tide gauge records another quiet hour. "
)


def tokenize(client: httpx.Client, base: str, text: str) -> int:
    r = client.post(f"{base}/tokenize", json={"model": MODEL, "prompt": text})
    r.raise_for_status()
    return int(r.json()["count"])


def build_prompt(client: httpx.Client, base: str, target: int) -> tuple[str, int]:
    """Build a filler prompt of roughly `target` tokens, then report the exact count.

    Tokenizing a multi-megabyte body is the expensive part, so the loop scales
    the repeat count proportionally instead of stepping one block at a time.
    """
    per_block = tokenize(client, base, BLOCK)
    blocks = max(1, round(target / per_block))
    text = BLOCK * blocks
    got = tokenize(client, base, text)
    for _ in range(4):
        if abs(got - target) <= max(1, target // 500):  # within 0.2%
            break
        blocks = max(1, round(blocks * target / max(got, 1)))
        text = BLOCK * blocks
        got = tokenize(client, base, text)
    return text, got


def measure(client: httpx.Client, base: str, body: str, timeout: float) -> dict:
    nonce = "".join(random.choices(string.ascii_letters, k=24))
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": f"[{nonce}]\n\n{body}\n\nReply with the single word OK."}],
        "max_tokens": 8,
        "temperature": 0.0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    started = time.perf_counter()
    ttft = None
    usage = {}
    first_delta = None
    with client.stream("POST", f"{base}/v1/chat/completions", json=payload, timeout=timeout) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line.startswith("data: "):
                continue
            data = line[6:].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            if chunk.get("usage"):
                usage = chunk["usage"]
            for choice in chunk.get("choices") or []:
                delta = choice.get("delta") or {}
                # thinking=true streams reasoning_content first; either field
                # means the model produced its first token.
                piece = delta.get("content") or delta.get("reasoning_content") or delta.get("reasoning")
                if piece and ttft is None:
                    ttft = time.perf_counter() - started
                    first_delta = "reasoning_content" if delta.get("reasoning_content") else "content"
    total = time.perf_counter() - started
    return {
        "ttft_s": round(ttft, 3) if ttft else None,
        "first_token_field": first_delta,
        "total_s": round(total, 3),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="http://127.0.0.1:48000")
    ap.add_argument("--model", default="DeepSeek-V4-Flash-Vision-Exp")
    ap.add_argument("--contexts", default="8192,200000,500000")
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--timeout", type=float, default=1800.0)
    ap.add_argument("--output", default="/cache/ttft-c1-long.json")
    args = ap.parse_args()

    global MODEL
    MODEL = args.model
    base = args.host.rstrip("/")
    targets = [int(x) for x in args.contexts.split(",")]
    results = []
    with httpx.Client(timeout=httpx.Timeout(args.timeout, connect=30.0)) as client:
        for target in targets:
            body, approx = build_prompt(client, base, target)
            print(f"target={target} built~{approx} tokens ({len(body)} chars)", flush=True)
            runs = []
            for i in range(args.repeats):
                m = measure(client, base, body, args.timeout)
                runs.append(m)
                print(
                    f"  run{i+1}: prompt={m['prompt_tokens']} ttft={m['ttft_s']}s "
                    f"client_tok/s={round((m['prompt_tokens'] or 0) / m['ttft_s']) if m['ttft_s'] else None}",
                    flush=True,
                )
            ttfts = [r["ttft_s"] for r in runs if r["ttft_s"]]
            prompt_tokens = runs[-1]["prompt_tokens"]
            results.append(
                {
                    "target_tokens": target,
                    "prompt_tokens": prompt_tokens,
                    "ttft_median_s": round(statistics.median(ttfts), 3) if ttfts else None,
                    "ttft_runs_s": ttfts,
                    "client_tok_per_s": round(prompt_tokens / statistics.median(ttfts)) if ttfts else None,
                    "runs": runs,
                }
            )

    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump({"concurrency": 1, "metric": "client_ttft_stream", "results": results}, fh, indent=2)

    print("\nctx        prompt_tokens   TTFT(s)   client tok/s")
    for r in results:
        print(f"{r['target_tokens']:>9} {r['prompt_tokens']:>15} {r['ttft_median_s']:>9} {r['client_tok_per_s']:>14}")
    print(f"\nsaved -> {args.output}")


if __name__ == "__main__":
    main()
