#!/usr/bin/env python3
"""Send one real ~1M-token-context request and report what the server accepted.

The reported max_model_len is only a config number; this actually builds a
long prompt, calibrates it against /tokenize, sends it, and prints the usage
the server returns (prompt_tokens) plus the answer, so "1M context" is
demonstrated rather than asserted.

    longctx_check.py --host http://10.10.80.30:48000 --target-tokens 1000000
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

PARAGRAPH = (
    "The quick brown fox jumps over the lazy dog near the riverbank at dawn. "
    "Calibration filler text used only to reach a target prompt length; it "
    "carries no semantic payload and must be ignored. "
)


def _post(host: str, path: str, payload: dict, timeout: float):
    request = urllib.request.Request(
        host.rstrip("/") + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def _token_count(host: str, model: str, text: str, timeout: float) -> int:
    body = _post(host, "/tokenize", {"model": model, "prompt": text}, timeout)
    return len(body.get("tokens", []))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True)
    parser.add_argument("--model", default="DeepSeek-V4-Flash-0731")
    parser.add_argument("--target-tokens", type=int, default=1_000_000)
    # This server defaults to thinking mode (`thinking: True`,
    # `reasoning_effort: high`), so a tiny budget is spent entirely on the
    # reasoning channel and `content` comes back empty -- that is a checker
    # artifact, not a server failure. Keep the budget large enough to finish
    # the thought and emit the answer.
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--timeout", type=float, default=900.0)
    args = parser.parse_args()

    question = "\n\nQuestion: reply with exactly one word: OK"

    # Calibrate: paragraphs per token is ~constant, so scale from a small probe.
    probe = PARAGRAPH * 200
    probe_tokens = _token_count(args.host, args.model, probe, args.timeout)
    chars_per_token = len(probe) / probe_tokens
    print(f"[longctx] probe: {len(probe)} chars -> {probe_tokens} tokens "
          f"({chars_per_token:.2f} chars/token)")

    # Repeating whole paragraphs keeps the token/char ratio stable.
    repeats = max(1, round(args.target_tokens / probe_tokens * 200))
    prompt = PARAGRAPH * repeats + question
    prompt_tokens = _token_count(args.host, args.model, prompt, args.timeout)
    print(f"[longctx] prompt: {len(prompt):,} chars -> {prompt_tokens:,} tokens "
          f"(target {args.target_tokens:,})")

    payload = {
        "model": args.model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": args.max_tokens,
    }
    started = time.perf_counter()
    try:
        body = _post(args.host, "/v1/chat/completions", payload, args.timeout)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:600]
        print(f"[longctx] FAIL http {exc.code}: {detail}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"[longctx] FAIL request error: {exc}", file=sys.stderr)
        return 1
    elapsed = time.perf_counter() - started

    choice = (body.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    content = (message.get("content") or "").strip()
    reasoning = (message.get("reasoning_content") or "").strip()
    usage = body.get("usage") or {}
    accepted = usage.get("prompt_tokens")
    print(f"[longctx] served in {elapsed:.1f}s  prompt_tokens={accepted} "
          f"completion_tokens={usage.get('completion_tokens')} "
          f"finish={choice.get('finish_reason')}")
    print(f"[longctx] answer={content[:120]!r}")
    if not content and reasoning:
        print(f"[longctx] note: content empty, reasoning channel carried the "
              f"output ({len(reasoning)} chars) -- thinking mode")

    if not accepted or accepted < args.target_tokens * 0.95:
        print("[longctx] FAIL server did not accept the long prompt", file=sys.stderr)
        return 1
    if not content and not reasoning:
        print("[longctx] FAIL empty answer (both content and reasoning empty)",
              file=sys.stderr)
        return 1
    print(f"[longctx] RESULT: PASS ({accepted:,} token prompt answered)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
