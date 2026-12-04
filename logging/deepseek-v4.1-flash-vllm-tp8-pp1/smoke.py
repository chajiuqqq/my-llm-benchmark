"""Stream two short requests against the deployed OpenAI-compatible API."""
import json
import sys
import time
import urllib.request

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
for endpoint in ("/health", "/v1/models"):
    with urllib.request.urlopen(base + endpoint, timeout=10) as response:
        print(endpoint, response.status, response.read().decode(), flush=True)

for thinking, prompt in (
    (False, "用不超过100个汉字解释为什么天空是蓝色的。"),
    (True, "计算 17×23，简要说明计算过程。"),
):
    payload = {
        "model": "DeepSeek-V4.1-Flash",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 256,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"thinking": thinking},
    }
    request = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = time.perf_counter()
    first = None
    content, reasoning = [], []
    usage, finish = None, None
    with urllib.request.urlopen(request, timeout=600) as response:
        for line in response:
            if not line.startswith(b"data: "):
                continue
            data = line[6:].strip()
            if data == b"[DONE]":
                break
            event = json.loads(data)
            if "error" in event:
                raise RuntimeError(event["error"])
            if event.get("usage"):
                usage = event["usage"]
            for choice in event.get("choices", []):
                delta = choice.get("delta", {})
                text = delta.get("content") or ""
                thought = delta.get("reasoning") or delta.get("reasoning_content") or ""
                if (text or thought) and first is None:
                    first = time.perf_counter()
                content.append(text)
                reasoning.append(thought)
                finish = choice.get("finish_reason") or finish
    end = time.perf_counter()
    assert first is not None and "".join(content), "No answer returned"
    assert finish == "stop", f"Answer did not finish: {finish}"
    print(json.dumps({
        "thinking": thinking,
        "ttft_s": round(first - start, 3),
        "elapsed_s": round(end - start, 3),
        "usage": usage,
        "finish_reason": finish,
        "content": "".join(content),
        "reasoning": "".join(reasoning),
    }, ensure_ascii=False), flush=True)
