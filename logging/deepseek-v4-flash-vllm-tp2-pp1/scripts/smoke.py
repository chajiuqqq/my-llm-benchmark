#!/usr/bin/env python3
"""End-to-end smoke test for a served DeepSeek endpoint.

Answers a few trivial prompts and checks that the output is coherent: the
expected fact appears, the stream is not a repetition loop, and usage/token
counts are sane. Exits non-zero on the first failure so it can gate a sweep.

    smoke.py --host http://10.10.80.30:48000 [--model DeepSeek-V4-Flash-0731]
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

CASES = (
    {
        "name": "capital",
        "prompt": "法国的首都是哪里？只回答城市名，不要解释。",
        "expect": ("巴黎", "Paris"),
    },
    {
        "name": "arithmetic",
        "prompt": "17 乘 23 等于多少？只回答数字。",
        "expect": ("391",),
    },
    {
        "name": "instruction",
        "prompt": "用一句话给出水在标准大气压下的沸点摄氏温度。",
        "expect": ("100",),
    },
)


def _chat(host: str, model: str, prompt: str, max_tokens: int, timeout: float):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 1.0,
        "max_tokens": max_tokens,
    }
    request = urllib.request.Request(
        host.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def _longest_repeat(text: str) -> tuple[int, str]:
    """Largest count of any repeated 24-character window (loop detector)."""
    window = 24
    if len(text) < window:
        return 0, ""
    counts: dict[str, int] = {}
    for start in range(0, len(text) - window + 1, 6):
        chunk = text[start : start + window]
        counts[chunk] = counts.get(chunk, 0) + 1
    worst = max(counts.items(), key=lambda item: item[1], default=("", 0))
    return worst[1], worst[0]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True)
    parser.add_argument("--model", default="DeepSeek-V4-Flash-0731")
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    failures: list[str] = []
    for case in CASES:
        try:
            body = _chat(
                args.host, args.model, case["prompt"], args.max_tokens, args.timeout
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            failures.append(f"{case['name']}: request failed ({exc})")
            print(f"[smoke] FAIL {case['name']}: request failed: {exc}")
            continue

        choice = (body.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        content = (message.get("content") or "").strip()
        reasoning = (message.get("reasoning_content") or "").strip()
        answer = content or reasoning
        usage = body.get("usage") or {}
        completion = usage.get("completion_tokens") or 0
        finish = choice.get("finish_reason")

        hit = next((token for token in case["expect"] if token in answer), None)
        repeats, chunk = _longest_repeat(answer)
        problems = []
        if not answer:
            problems.append("empty answer")
        if hit is None:
            problems.append(f"missing any of {list(case['expect'])}")
        if completion <= 0:
            problems.append("usage.completion_tokens not reported")
        if repeats >= 4:
            problems.append(f"repetition loop ({repeats}x {chunk!r})")

        if not args.quiet:
            shown = answer.replace("\n", " ")
            if len(shown) > 200:
                shown = shown[:200] + "…"
            print(
                f"[smoke] {case['name']}: finish={finish} completion_tokens={completion} "
                f"expect_hit={hit!r} content={shown!r}"
            )
        if problems:
            failures.append(f"{case['name']}: " + "; ".join(problems))

    if failures:
        for item in failures:
            print(f"[smoke] FAIL {item}", file=sys.stderr)
        print(f"[smoke] RESULT: FAIL ({len(failures)}/{len(CASES)} cases)")
        return 1
    print(f"[smoke] RESULT: PASS ({len(CASES)}/{len(CASES)} cases)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
