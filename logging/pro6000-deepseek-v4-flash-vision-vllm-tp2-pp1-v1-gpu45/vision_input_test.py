#!/usr/bin/env python3
"""Dedicated image-input test for DeepSeek-V4-Flash-Vision-Exp.

Sends several real photos (the model's own example images) with different
queries — object naming, enumeration/detail, and a broader description — and
checks that the multimodal path returns coherent, non-looping answers with
usage reported. Raw responses are saved to a JSON file for the record.

    vision_input_test.py --host http://10.10.80.30:48010 \
        --out results/vision-input-20261103.json
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

CASES = (
    {"image": "assets/carrots.jpeg", "prompt": "这张图片里主要是什么？请用中文简要回答。",
     "expect": ("胡萝卜", "萝卜")},
    {"image": "assets/corn.jpeg", "prompt": "这张图片里主要是什么？请用中文简要回答。",
     "expect": ("玉米", "棒子", "corn")},
    {"image": "assets/carrots.jpeg", "prompt": "请描述这张图片：有哪些物品、大致颜色和数量。",
     "expect": ("胡", "橙", "四")},
    {"image": "assets/corn.jpeg", "prompt": "图片中有几根玉米？它们的颜色是什么？",
     "expect": ("玉米", "黄", "两")},
)


def _img_url(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode()
    return f"data:image/jpeg;base64,{data}"


def _chat(base: str, model: str, image: Path, prompt: str, max_tokens: int, timeout: float):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": _img_url(image)}},
        ]}],
        "max_tokens": max_tokens,
        "temperature": 1.0,
    }
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def _repeat(text: str) -> int:
    window = 24
    if len(text) < window:
        return 0
    counts = {}
    for start in range(0, len(text) - window + 1, 6):
        chunk = text[start:start + window]
        counts[chunk] = counts.get(chunk, 0) + 1
    return max(counts.values())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--model", default="DeepSeek-V4-Flash-Vision-Exp")
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--timeout", type=float, default=240.0)
    ap.add_argument("--out", default="results/vision-input-20261103.json")
    args = ap.parse_args()

    base = Path(__file__).resolve().parent
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    records = []
    failed = 0
    for case in CASES:
        image = base / case["image"]
        try:
            body = _chat(args.host, args.model, image, case["prompt"], args.max_tokens, args.timeout)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            records.append({"case": case["image"], "prompt": case["prompt"], "error": str(exc)})
            failed += 1
            print(f"[vision] FAIL {case['image']}: {exc}")
            continue
        choice = (body.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        answer = (message.get("content") or message.get("reasoning_content") or "").strip()
        usage = body.get("usage") or {}
        mm = ((usage.get("prompt_tokens_details") or {}).get("multimodal_tokens") or {})
        hit = next((t for t in case["expect"] if t in answer), None)
        problems = []
        if not answer:
            problems.append("empty")
        if hit is None:
            problems.append(f"missing {list(case['expect'])}")
        if (usage.get("completion_tokens") or 0) <= 0:
            problems.append("no usage")
        if _repeat(answer) >= 4:
            problems.append("loop")
        shown = answer.replace("\n", " ")
        print(f"[vision] {case['image'].split('/')[-1]} | hit={hit!r} | finish={choice.get('finish_reason')} "
              f"| tok={usage.get('completion_tokens')} | img_tokens={mm.get('image')} "
              f"| {'; '.join(problems) if problems else 'ok'}\n    {shown[:180]}")
        records.append({"case": case["image"], "prompt": case["prompt"], "answer": answer,
                        "usage": usage, "multimodal_tokens": mm, "hit": hit, "problems": problems})
        failed += 1 if problems else 0

    (out).write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n")
    print(f"[vision] RESULT: {'FAIL' if failed else 'PASS'} ({len(CASES)-failed}/{len(CASES)}), saved -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
