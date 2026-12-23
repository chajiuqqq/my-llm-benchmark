"""Exercise context bounds and validity handling without model requests."""
import asyncio
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import summarize


ROOT = Path(__file__).parent


class WorkflowTests(unittest.TestCase):
    def plan(self, *options):
        return subprocess.run([sys.executable, str(ROOT / "run.py"), "/cache/test-only",
                               "--kv-budget", "5722954", "--dry-run", *options],
                              capture_output=True, text=True)

    def test_128k_limit_and_true_128k(self):
        result = self.plan("--mode", "baseline")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"128k": 129536', result.stdout)
        self.assertIn("--contexts 4096", result.stdout)
        self.assertIn("--contexts 32768", result.stdout)
        self.assertEqual(result.stdout.count("--output"), 12)
        self.assertNotIn("--prefill-only", result.stdout)
        self.assertNotEqual(self.plan("--mode", "baseline", "--strict-contexts").returncode, 0)
        result = self.plan("--mode", "baseline", "--strict-contexts", "--model-context-limit", "262144")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"128k": 131072', result.stdout)
        result = self.plan("--mode", "baseline", "--model-context-limit", "262144",
                           "--contexts", "0,4k,32k,128k,256k", "--rounds", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"256k": 260608', result.stdout)
        self.assertIn("--unique-request-prefix", result.stdout)

    def test_local_client_and_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "results with spaces"
            alternate = root / "other-client.py"
            alternate.touch()
            result = self.plan("--suite", "legacy", "--rounds", "1", "--local-dir", str(output), "--contexts", "0")
            self.assertEqual(result.returncode, 0, result.stderr)
            commands = [shlex.split(line) for line in result.stdout.splitlines()[-1:]]
            for command, filename in zip(commands, ("peak.json",)):
                self.assertEqual(command[:2], [sys.executable, str(ROOT / "llm_decode_bench.py")])
                self.assertEqual(command[-2:], ["--output", str(output / filename)])
            self.assertFalse(output.exists())

            result = self.plan("--suite", "legacy", "--rounds", "1", "--bench", str(alternate), "--contexts", "0")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(shlex.split(result.stdout.splitlines()[-1])[:2], [sys.executable, str(alternate)])

    def test_default_workflow_quick_and_peak(self):
        result = self.plan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"modes": [\n    "smoke",\n    "quick",\n    "baseline"\n  ]', result.stdout)
        self.assertIn('"rounds": 3', result.stdout)
        self.assertIn("[smoke] smoke.json", result.stdout)
        self.assertEqual(result.stdout.count("[quick] quick-"), 3)
        self.assertNotIn("--prefill-only", result.stdout)
        for line in result.stdout.splitlines():
            if line.startswith("[quick]"):
                self.assertIn("quick-", line)

        result = self.plan("--mode", "peak", "--rounds", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"8k": 8192', result.stdout)
        self.assertIn("peak-8k.json", result.stdout)
        self.assertNotIn("[quick]", result.stdout)

        result = self.plan("--mode", "quick")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("[quick] quick-1.json", result.stdout)
        self.assertNotIn("--output", result.stdout)

        result = self.plan("--include-peak", "--rounds", "1")
        self.assertIn('"peak"', result.stdout)
        self.assertIn("peak-8k.json", result.stdout)

        result = self.plan("--mode", "smoke")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"modes": [\n    "smoke"\n  ]', result.stdout)
        self.assertIn("[smoke] smoke.json", result.stdout)
        self.assertNotIn("[quick]", result.stdout)
        self.assertNotIn("--output", result.stdout)

    def test_runner_prints_failed_benchmark_log(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "results"
            bench = root / "fails.py"
            bench.write_text('print("early startup line")\nprint("log line\\n" * 40)\n'
                             'raise SystemExit("model startup error")\n')
            result = subprocess.run([sys.executable, str(ROOT / "run.py"), str(output),
                                     "--bench", str(bench), "--suite", "legacy", "--rounds", "1",
                                     "--kv-budget", "2000000", "--concurrency", "1", "--contexts", "0"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("model startup error", result.stderr)
            self.assertIn(str(output / "peak.log"), result.stderr)
            self.assertNotIn("early startup line", result.stderr)
            self.assertIn("early startup line", (output / "peak.log").read_text())
            self.assertIn("benchmark exited with code 1", result.stdout.lower())
            self.assertFalse((output / "smoke.json").exists())

    def test_invalid_benchmark_job_does_not_skip_later_jobs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "results"
            bench = root / "invalid.py"
            bench.write_text(
                "import json\n"
                "import sys\n"
                "path = sys.argv[sys.argv.index('--output') + 1]\n"
                "context = int(sys.argv[sys.argv.index('--contexts') + 1])\n"
                "with open(path, 'w') as handle:\n"
                "    json.dump({'results': [{'context_tokens': context, 'concurrency': 1,\n"
                "        'effective_concurrency': 1, 'aggregate_tps': 1, 'output_tps_per_user_avg': 1,\n"
                "        'input_seq_len_avg': context or 1, 'inter_token_latency_avg': 1,\n"
                "        'inter_token_latency_p50': 1, 'inter_token_latency_p90': 1}]}, handle)\n"
                "raise SystemExit(1)\n"
            )
            result = subprocess.run([sys.executable, str(ROOT / "run.py"), str(output),
                                     "--bench", str(bench), "--mode", "baseline", "--rounds", "1",
                                     "--kv-budget", "2000000", "--concurrency", "1",
                                     "--contexts", "0,4k"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual([job["file"] for job in manifest["jobs"]], ["baseline.json", "baseline-4k.json"])
            self.assertTrue(all(job["exit_code"] == 1 for job in manifest["jobs"]))
            self.assertTrue((output / "baseline.json").is_file())
            self.assertTrue((output / "baseline-4k.json").is_file())
            self.assertIn("baseline: Benchmark exited with code 1", result.stderr)
            self.assertIn("baseline-4k: Benchmark exited with code 1", result.stderr)

    def test_request_prefix_is_unique_and_opt_in(self):
        import llm_decode_bench as bench

        payload = {"messages": [{"role": "system", "content": "system"},
                                {"role": "user", "content": "hello"},
                                {"role": "user", "content": "again"}]}
        first = bench.with_request_prefix(payload, "one")
        second = bench.with_request_prefix(payload, "two")
        self.assertNotEqual(first["messages"][1], second["messages"][1])
        self.assertIn("one", first["messages"][1]["content"])
        self.assertEqual(first["messages"][2], payload["messages"][2])
        self.assertEqual(payload["messages"][1]["content"], "hello")

        class FakeResponse:
            status_code = 200

            async def aiter_lines(self):
                yield 'data: {"id":"r1","choices":[{"delta":{"content":"ok"}}]}'
                yield 'data: {"choices":[],"usage":{"prompt_tokens":3,"completion_tokens":1}}'
                yield "data: [DONE]"

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

        class FakeClient:
            def __init__(self):
                self.payloads = []

            def stream(self, method, url, **kwargs):
                self.payloads.append(kwargs["json"])
                return FakeResponse()

        async def exercise():
            client = FakeClient()
            shared_tokens = [0]
            started = [0]
            prefixes = []
            cancel = asyncio.Event()
            first_result = asyncio.create_task(bench.stream_one_request(
                client, "http://test", payload, 0, cancel, shared_tokens,
                shared_started_count=started, target_request_count=1,
                request_prefixes=prefixes,
                unique_request_prefix=True,
            ))
            await first_result
            started = [0]
            second_run = asyncio.create_task(bench.stream_one_request(
                client, "http://test", payload, 0, cancel, shared_tokens,
                shared_started_count=started, target_request_count=1,
            ))
            second_result = await second_run
            self.assertIn("request_nonce=", client.payloads[0]["messages"][1]["content"])
            self.assertEqual(client.payloads[1], payload)
            self.assertEqual(len(prefixes), 1)
            self.assertEqual(second_result.request_samples[0].request_nonce, "")

        asyncio.run(exercise())

    def test_quick_cells_cover_all_workloads(self):
        import run

        cells = run.quick_cells()
        self.assertEqual(len(cells), 10)
        self.assertEqual({cell["workload"] for cell in cells}, {"prose", "code", "image", "agent"})
        self.assertEqual(sum(cell["agent"] for cell in cells), 4)

    def test_smoke_only_summary_needs_no_decode_samples(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job = {"mode": "smoke", "file": "smoke.json", "exit_code": 0}
            (root / "manifest.json").write_text(json.dumps({"jobs": [job]}))
            for status, code in [("ok", 0), ("failed", 1)]:
                data = {"status": status, "cases": [{"name": "tool", "status": status}]}
                (root / "smoke.json").write_text(json.dumps(data))
                result = subprocess.run([sys.executable, str(ROOT / "summarize.py"), str(root)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIn(f"tool: {status}", (root / "summary.md").read_text())

    def test_smoke_text_check_disables_reasoning(self):
        from types import SimpleNamespace
        import run

        args = SimpleNamespace(host="http://unused", model="test", max_tokens=512, request_timeout=1)
        requests = []

        def fake_chat(host, model, messages, max_tokens, timeout, tools=None, greedy=False,
                      seed=0, reasoning_effort="high"):
            requests.append({"max_tokens": max_tokens, "tools": tools, "reasoning_effort": reasoning_effort})
            calls = [{"id": "call-1", "function": {"name": "get_weather",
                      "arguments": '{"city":"Atlanta","unit":"fahrenheit"}'}}] if tools else []
            reasoning = "" if tools else "391"
            return {"content": "" if tools else "OK", "reasoning": reasoning,
                    "tool_calls": calls, "completion_tokens": 2,
                    "degenerated": False}

        original_chat = run.chat
        run.chat = fake_chat
        try:
            result = run.run_smoke(args)
        finally:
            run.chat = original_chat
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["cases"][2]["checks"]["nonempty"])
        self.assertEqual([request["reasoning_effort"] for request in requests], ["none", "high", "high"])
        self.assertEqual([request["max_tokens"] for request in requests], [8, 256, 128])
        self.assertIsNone(requests[0]["tools"])
        self.assertEqual(requests[2]["tools"][0]["function"]["name"], "get_weather")

    def test_smoke_rejects_empty_or_malformed_tool_responses(self):
        from types import SimpleNamespace
        import run

        args = SimpleNamespace(host="http://unused", model="test", max_tokens=512, request_timeout=1)
        sample = dict(content="", reasoning="", tool_calls=[], completion_tokens=1, degenerated=False)
        for name, arguments in [(None, None), ("unknown", '{"city":"Atlanta"}'),
                                ("get_weather", "{"), ("get_weather", "[]"),
                                ("get_weather", "{}"), ("get_weather", '{"city":42}')]:
            calls = [{"id": "call-1", "function": {"name": name, "arguments": arguments}}] if name else []
            replies = [dict(sample, content="OK"), dict(sample, content="391"), dict(sample, tool_calls=calls)]
            with self.subTest(name=name, arguments=arguments), patch.object(run, "chat", side_effect=replies):
                result = run.run_smoke(args)
                self.assertEqual(result["status"], "failed")
                checks = result["cases"][2]["checks"]
                self.assertFalse(checks["nonempty"])
                self.assertFalse(checks["expected_tool"])

    def test_quick_agent_accepts_tool_only_output_but_not_empty_or_malformed_calls(self):
        from types import SimpleNamespace
        import run

        args = SimpleNamespace(host="http://unused", model="test", max_tokens=512, request_timeout=1)
        cell = run.quick_cells()[-4]
        sample = dict(content="", reasoning="", tool_calls=[], prompt_tokens=10, completion_tokens=4,
                      cached_tokens=0, uncached_prompt_tokens=10, decode_s=.03, ttft_s=.1, degenerated=False)
        call = {"id": "call-1", "function": {"name": "git_diff", "arguments": "{}"}}
        valid = dict(sample, tool_calls=[call])
        malformed = dict(sample, tool_calls=[{"id": "bad", "function": {"name": "read_file", "arguments": "{"}}])
        no_id = dict(sample, tool_calls=[{"function": call["function"]}])
        for first, second, called, empty, status in [
            (valid, valid, True, False, "ok"), (sample, valid, False, False, "ok"),
            (no_id, sample, False, False, "ok"),
            (sample, sample, False, True, "invalid"), (malformed, malformed, False, True, "invalid"),
            (dict(valid, degenerated=True), valid, True, False, "invalid"),
        ]:
            with self.subTest(first=first, second=second), patch.object(run, "chat", side_effect=[first, second]):
                row = run.run_quick_cell(args, cell, 1, 0)
                self.assertEqual(row["status"], status)
                self.assertEqual(row["tool_called"], called)
                self.assertEqual(row["empty"], empty)

    def test_quick_job_runs_only_its_own_round(self):
        from types import SimpleNamespace
        import run

        args = SimpleNamespace(host="http://unused", model="test", max_tokens=512,
                               rounds=3, request_timeout=1)
        calls = []

        def fake_quick_cell(args, cell, round_id, index):
            calls.append((cell["name"], round_id, index))
            return {"name": cell["name"], "round": round_id, "status": "ok",
                    "aggregate_decode_tok_s": 1.0}

        original_quick_cell = run.run_quick_cell
        run.run_quick_cell = fake_quick_cell
        try:
            result = run.run_quick(args, 2)
        finally:
            run.run_quick_cell = original_quick_cell
        self.assertEqual(result["round"], 2)
        self.assertEqual(len(result["cells"]), 10)
        self.assertEqual({round_id for _, round_id, _ in calls}, {2})
        self.assertEqual(calls[0], ("prose_t0", 2, 10))
        self.assertEqual(calls[-1], ("agent_cuda_align", 2, 19))

    def test_quick_agent_flow_and_summary(self):
        from types import SimpleNamespace
        import run

        args = SimpleNamespace(host="http://unused", model="test", max_tokens=512, request_timeout=1)
        prompts = []

        def fake_chat(host, model, messages, max_tokens, timeout, tools=None, greedy=False, seed=0):
            prompts.append((messages, max_tokens))
            first = not any(message["role"] == "assistant" for message in messages)
            call = {"id": "call-1",
                    "function": {"name": "read_file", "arguments": '{"path":"src/http_pool.py"}'}}
            return {"content": "checking" if first else "fixed", "reasoning": "", "tool_calls": [call] if first else [],
                    "prompt_tokens": 10, "completion_tokens": 4, "cached_tokens": 2,
                    "uncached_prompt_tokens": 8, "prefill_tok_s": 80, "decode_s": .03,
                    "decode_tok_s": 100, "ttft_s": .1, "wall_s": .13, "finish_reason": "stop",
                    "degenerated": False}

        original_chat = run.chat
        run.chat = fake_chat
        try:
            cell = run.quick_cells()[-4]
            row = run.run_quick_cell(args, cell, 1, 0)
        finally:
            run.chat = original_chat
        self.assertEqual(row["status"], "ok")
        self.assertTrue(row["tool_called"])
        self.assertEqual(len(prompts), 2)
        self.assertEqual([max_tokens for _, max_tokens in prompts], [512, 512])
        self.assertEqual(prompts[1][0][2]["tool_calls"][0]["type"], "function")
        self.assertEqual(prompts[1][0][2]["tool_calls"], [prompts[1][0][2]["tool_calls"][0]])
        self.assertEqual(prompts[1][0][3]["role"], "tool")
        self.assertAlmostEqual(row["aggregate_decode_tok_s"], 100)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "quick-1.json").write_text(json.dumps({"cells": [row]}))
            (root / "manifest.json").write_text(json.dumps({"jobs": [
                {"mode": "quick", "file": "quick-1.json", "round": 1}
            ]}))
            quick_rows = summarize.collect_quick(root)
            self.assertEqual(quick_rows[0]["concurrency"], 1)
            self.assertEqual(quick_rows[0]["uncached_input_tokens"], 16)
            self.assertIn("| agent_retry_bug | 1 | 100.00 |", summarize.quick_report(quick_rows))
            command = [sys.executable, str(ROOT / "summarize.py"), str(root)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Quick（C1，有限请求）", result.stdout)

    def test_decode_and_ttft_validity(self):
        base = dict(context_tokens=8192, concurrency=1, effective_concurrency=.9,
                    aggregate_tps=42, output_tps_per_user_avg=45, input_seq_len_avg=8227,
                    inter_token_latency_avg=.022, inter_token_latency_p50=.021,
                    inter_token_latency_p90=.023, ttft_p50=1.002, request_count=3)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            def collect(**overrides):
                cell = dict(base, **overrides)
                (root / "decode.json").write_text(json.dumps({"results": [cell]}))
                return summarize.collect(root)[0]

            row = collect()
            self.assertEqual(row["status"], "ok")
            self.assertEqual(row["effective_concurrency"], .9)
            self.assertEqual(collect(concurrency=2, effective_concurrency=1.9)["status"], "ok")
            for changes in (dict(concurrency=2, effective_concurrency=1.89),
                            dict(avg_queue_reqs=.1), dict(capacity_limited=True),
                            dict(underfilled=True), dict(aggregate_tps=0)):
                with self.subTest(changes=changes):
                    sample = collect(**changes)
                    self.assertNotEqual(sample["status"], "ok")
                    self.assertEqual(sample["ttft_status"], "ok")
                    self.assertIn("| 1002.00 | ok | INVALID |", summarize.report([sample]))
            for changes in (dict(num_errors=1), dict(warmup_timed_out=True),
                            dict(request_count=0), dict(input_seq_len_avg=0)):
                with self.subTest(changes=changes):
                    sample = collect(**changes)
                    self.assertNotEqual(sample["status"], "ok")
                    self.assertNotEqual(sample["ttft_status"], "ok")
            bad_time = collect(ttft_p50=0)
            self.assertEqual(bad_time["status"], "ok")
            self.assertNotEqual(bad_time["ttft_status"], "ok")
            self.assertIn("| 1/2 | — | 缺失或无效 | ok |", summarize.report([row, bad_time]))

    def test_separate_summary_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "decode.json").write_text('{"results": []}')
            (root / "summary.md").write_text("original")
            output = root / "revised"
            result = subprocess.run([sys.executable, str(ROOT / "summarize.py"), str(root),
                                     "--output-dir", str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual((root / "summary.md").read_text(), "original")
            self.assertFalse((root / "samples.csv").exists())
            self.assertIn("missing cell", (output / "summary.md").read_text())
            self.assertIn("ttft_status", (output / "samples.csv").read_text())

    def test_real_result_tpot_and_invalid_round(self):
        # First C1 cell from ds41-flash-pro5000-tp8/decode.json, reduced to the fields used here.
        data = {"results": [{
            "context_tokens": 0, "concurrency": 1, "effective_concurrency": 1,
            "aggregate_tps": 45.14443423737381, "aggregate_source": "openai_continuous_usage",
            "output_tps_per_user_avg": 46.005324973112565, "input_seq_len_avg": 91.0,
            "inter_token_latency_avg": 0.021736614198126888,
            "inter_token_latency_p50": 0.021736614198126888,
            "inter_token_latency_p90": 0.021736614198126888,
        }]}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "decode-1.json").write_text(json.dumps(data))
            (root / "decode-2.json").write_text(json.dumps(data))
            jobs = [{"file": f"decode-{i}.json", "round": i, "label": "0",
                     "context_tokens": 0, "concurrency": [1]} for i in (1, 2)]
            manifest = {"jobs": jobs, "settings": {"max_tokens": 8192, "model_context_limit": 131072},
                        "prefill_contexts": [8192, 32768]}
            (root / "manifest.json").write_text(json.dumps(manifest))
            rows = summarize.collect(root)
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row["status"] == "ok" for row in rows))
            self.assertAlmostEqual(rows[0]["tpot_avg_ms"], 21.736614198126888)
            self.assertEqual(rows[0]["aggregate_source"], "openai_continuous_usage")
            self.assertNotIn("| INVALID |", summarize.report(rows))

            jobs.append({"file": "prefill.json", "round": 1})
            (root / "manifest.json").write_text(json.dumps(manifest))
            prefill = {"8192": {"samples": 29, "prompt_tokens": 8194, "client_ttft_seconds": .802,
                                "client_tok_per_sec": 10221.0}}
            (root / "prefill.json").write_text(json.dumps({"prefill": prefill}))
            command = [sys.executable, str(ROOT / "summarize.py"), str(root)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("ctx=32768: missing prefill cell", result.stdout)
            prefill["32768"] = {"samples": 10, "prompt_tokens": 32770, "client_ttft_seconds": 3.031,
                                "client_tok_per_sec": 10812.0}
            (root / "prefill.json").write_text(json.dumps({"prefill": prefill}))
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

            data["results"][0]["loop_detected"] = True
            (root / "decode-2.json").write_text(json.dumps(data))
            rows = summarize.collect(root)
            self.assertIn("| INVALID |", summarize.report(rows))
            self.assertIn("loop_detected", rows[1]["status"])
            (root / "decode-2.json").unlink()
            rows = summarize.collect(root)
            self.assertIn("missing cell", rows[1]["status"])


if __name__ == "__main__":
    unittest.main()
