#!/usr/bin/env python3
"""Validate the staged NVFP4 API using text, tools, images, and concurrent calls."""
import argparse
import base64
import concurrent.futures
import datetime as dt
import json
from pathlib import Path
import re
import struct
import time
import urllib.request
import zlib


def red_image():
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))
    size = 128
    pixels = (b"\x00" + b"\xff\x00\x00" * size) * size
    image = (b"\x89PNG\r\n\x1a\n"
             + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
             + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(image).decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="http://127.0.0.1:8000")
    parser.add_argument("--model", default="DeepSeek-V4.1-Flash-NVFP4")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = []

    def get(endpoint):
        with urllib.request.urlopen(args.host + endpoint, timeout=15) as response:
            return response.status, response.read().decode()

    def chat(messages, thinking=False, stream=False, **extra):
        payload = {"model": args.model, "messages": messages, "max_tokens": 1024,
                   "temperature": 0, "stream": stream,
                   "chat_template_kwargs": {"thinking": thinking}}
        payload.update(extra)
        if stream:
            payload["stream_options"] = {"include_usage": True}
        request = urllib.request.Request(
            args.host + "/v1/chat/completions", data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"})
        start = time.perf_counter()
        with urllib.request.urlopen(request, timeout=600) as response:
            if not stream:
                data = json.load(response)
                choice = data["choices"][0]
                return {"message": choice["message"], "usage": data.get("usage"),
                        "finish_reason": choice["finish_reason"],
                        "elapsed_s": time.perf_counter() - start}
            first = None
            content, reasoning = [], []
            usage, finish, done = None, None, False
            for line in response:
                if not line.startswith(b"data: "):
                    continue
                body = line[6:].strip()
                if body == b"[DONE]":
                    done = True
                    break
                event = json.loads(body)
                if event.get("error"):
                    raise RuntimeError(event["error"])
                usage = event.get("usage") or usage
                for choice in event.get("choices", []):
                    delta = choice.get("delta", {})
                    text = delta.get("content") or ""
                    thought = delta.get("reasoning") or delta.get("reasoning_content") or ""
                    if (text or thought) and first is None:
                        first = time.perf_counter()
                    content.append(text)
                    reasoning.append(thought)
                    finish = choice.get("finish_reason") or finish
            assert done and first is not None, "Incomplete SSE response"
            return {"message": {"content": "".join(content),
                                "reasoning": "".join(reasoning)},
                    "usage": usage, "finish_reason": finish,
                    "ttft_s": first - start, "elapsed_s": time.perf_counter() - start}

    def verify(result, expected=None):
        assert result["finish_reason"] == "stop", result
        content = result["message"].get("content") or ""
        assert content.strip(), "Empty answer"
        assert result["usage"] and result["usage"]["completion_tokens"] > 0, result
        if expected:
            assert re.search(expected, content, re.IGNORECASE), content
        return result

    def record(name, action):
        try:
            value = action()
            result = {"name": name, "passed": True, "result": value}
        except Exception as error:
            result = {"name": name, "passed": False, "error": repr(error)}
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)

    def discovery():
        status, body = get("/health")
        assert status == 200
        status, body = get("/v1/models")
        models = json.loads(body)
        assert args.model in [item["id"] for item in models["data"]], models
        return models

    record("health_and_models", discovery)
    record("nonstream_arithmetic", lambda: verify(chat([
        {"role": "user", "content": "Compute 17 * 23. Reply only with the integer."}
    ]), r"\b391\b"))
    record("stream_no_thinking", lambda: verify(chat([
        {"role": "user", "content": "Explain why the sky is blue in two short sentences."}
    ], stream=True)))

    def thinking():
        result = verify(chat([{"role": "user", "content":
                              "Compute 17 * 23 and briefly explain the calculation."}],
                             thinking=True, stream=True), r"\b391\b")
        assert result["message"]["reasoning"].strip(), "No reasoning returned"
        return result

    record("stream_thinking_arithmetic", thinking)

    def tools():
        tool = {"type": "function", "function": {
            "name": "multiply", "description": "Multiply two integers.",
            "parameters": {"type": "object", "properties": {
                "a": {"type": "integer"}, "b": {"type": "integer"}},
                "required": ["a", "b"], "additionalProperties": False}}}
        result = chat([{"role": "user", "content":
                        "Call the multiply tool with a=17 and b=23."}],
                      tools=[tool], tool_choice="auto")
        calls = result["message"].get("tool_calls") or []
        assert result["finish_reason"] == "tool_calls" and calls, result
        function = calls[0]["function"]
        assert function["name"] == "multiply", function
        assert json.loads(function["arguments"]) == {"a": 17, "b": 23}, function
        return result

    record("tool_call", tools)
    record("image_red", lambda: verify(chat([{"role": "user", "content": [
        {"type": "text", "text": "What is the dominant color in this image? Reply with one color word."},
        {"type": "image_url", "image_url": {"url": red_image()}}]}]), r"\bred\b"))

    def concurrent_requests():
        def request(index):
            return verify(chat([{"role": "user", "content":
                                  f"Compute {100 + index} + 202. Reply only with the integer."}]),
                          rf"\b{302 + index}\b")
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            return list(pool.map(request, range(4)))

    record("four_concurrent_requests", concurrent_requests)
    record("health_after", lambda: get("/health"))
    report = {"created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "host": args.host, "model": args.model,
              "passed": all(item["passed"] for item in results), "tests": results}
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
