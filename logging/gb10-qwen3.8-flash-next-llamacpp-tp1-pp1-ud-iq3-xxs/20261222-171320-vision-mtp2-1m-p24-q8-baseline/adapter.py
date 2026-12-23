"""Apply run-local compatibility changes to the pinned public benchmark client."""
from pathlib import Path
import hashlib
client=Path(__file__).resolve().parents[2]/'bench-256k-p24/benchmark/llm_decode_bench.py'
assert hashlib.sha256(client.read_bytes()).hexdigest()=='429043bd439eb1ae955e585a3bdcea8710647bb3c337bb35d37d2f115d69f5a2'
src=client.read_text()
def patch(old,new,n=1):
    global src
    assert src.count(old)==n, (old,src.count(old))
    src=src.replace(old,new)
patch('(?:sglang|vllm):','(?:sglang|vllm|llamacpp):')
patch('        ENGINE_OPENAI_PROXY: {},','''        "llamacpp": {
            "running_reqs": "llamacpp:requests_processing",
            "queue_reqs": "llamacpp:requests_deferred",
            "gen_tokens_total": "llamacpp:tokens_predicted_total",
            "prompt_tokens_total": "llamacpp:prompt_tokens_total",
        },
        ENGINE_OPENAI_PROXY: {},''')
patch('engine not in (ENGINE_SGLANG, ENGINE_VLLM)', 'engine not in (ENGINE_SGLANG, ENGINE_VLLM, "llamacpp")',2)
key='                    if resp.status_code < 400 and "vllm:" in metrics_head:'
patch(key,'''                    if resp.status_code < 400 and "llamacpp:requests_processing" in resp.text:
                        engine = "llamacpp"
                        server_context_length = int(model_data[0]["meta"]["n_ctx"])
                        max_running = len((await check_client.get(f"{base_url}/slots")).json())
                        assert max_running == 24 and server_context_length == 262144
                        console.print("Engine: llama.cpp (server scheduling metrics and per-token timings)")
                        remember_startup("engine llama.cpp via /metrics and /slots")
                    elif resp.status_code < 400 and "vllm:" in metrics_head:''')
key='        async def tokenize_context_text(client: httpx.AsyncClient, ctx: int, text: str) -> int:'
patch(key,key+'''
            if engine == "llamacpp":
                chat = await client.post(f"{base_url}/apply-template", json={"messages":build_messages(ctx,text)},timeout=120)
                chat.raise_for_status()
                tok = await client.post(f"{base_url}/tokenize",json={"content":chat.json()["prompt"],"parse_special":True,"add_special":True},timeout=120)
                tok.raise_for_status()
                return len(tok.json()["tokens"])''')
key='        "stream_options": stream_options,\n    }\n    if ignore_eos:'
patch(key,'''        "stream_options": stream_options,
        "timings_per_token": True,
    }
    if ignore_eos:''')
key='                    # Check for usage in final chunk (stream_options.include_usage)\n                    usage = data.get("usage")'
patch(key,key+'''
                    timing = data.get("timings") or {}
                    if not usage and "predicted_n" in timing:
                        usage = {"completion_tokens":timing["predicted_n"],
                                 "prompt_tokens":timing["prompt_n"] + timing["cache_n"],
                                 "prompt_tokens_details":{"cached_tokens":timing["cache_n"]}}''')
patch('aggregate_source = "openai_continuous_usage"', 'aggregate_source = "llamacpp_timings_per_token"')
# Keep all 30s in the denominator, including any idle time during a subsequent prefill.
patch('        measure_duration = usage_measure_duration\n        avg_gen_throughput = measurement_usage_tokens / measure_duration','        measure_duration = measurement_wall_duration\n        avg_gen_throughput = measurement_usage_tokens / measure_duration')
exec(compile(src,str(client),'exec'),globals())
