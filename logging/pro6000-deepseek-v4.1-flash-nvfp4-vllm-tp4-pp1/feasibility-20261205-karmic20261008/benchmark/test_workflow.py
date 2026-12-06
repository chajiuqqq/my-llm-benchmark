"""Exercise context bounds and validity handling without model requests."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

import summarize


ROOT = Path(__file__).parent


class WorkflowTests(unittest.TestCase):
    def plan(self, *options):
        return subprocess.run([sys.executable, str(ROOT / "run.py"), "/cache/test-only",
                               "--kv-budget", "5722954", "--dry-run", *options],
                              capture_output=True, text=True)

    def test_128k_limit_and_true_128k(self):
        result = self.plan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"128k": 121856', result.stdout)
        self.assertIn("--contexts 4096", result.stdout)
        self.assertIn("--contexts 32768", result.stdout)
        self.assertEqual(result.stdout.count("--output"), 25)
        self.assertNotEqual(self.plan("--strict-contexts").returncode, 0)
        result = self.plan("--strict-contexts", "--model-context-limit", "262144")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"128k": 131072', result.stdout)
        result = self.plan("--model-context-limit", "262144", "--contexts", "0,4k,32k,128k,256k",
                           "--prefill-contexts", "4k,32k,128k", "--rounds", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"256k": 252928', result.stdout)
        self.assertIn("--prefill-only --contexts 0 --prefill-contexts 4k,32k,128k", result.stdout)
        result = self.plan("--model-context-limit", "262144", "--prefill-contexts", "32k,252928")
        self.assertEqual(result.returncode, 2)
        self.assertIn("prefill context exceeds", result.stderr)

    def test_local_client_and_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "results with spaces"
            alternate = root / "other-client.py"
            alternate.touch()
            result = self.plan("--suite", "legacy", "--rounds", "1", "--local-dir", str(output))
            self.assertEqual(result.returncode, 0, result.stderr)
            commands = [shlex.split(line) for line in result.stdout.splitlines()[-2:]]
            for command, filename in zip(commands, ("decode.json", "prefill.json")):
                self.assertEqual(command[:2], [sys.executable, str(ROOT / "llm_decode_bench.py")])
                self.assertEqual(command[-2:], ["--output", str(output / filename)])
            self.assertFalse(output.exists())

            result = self.plan("--suite", "legacy", "--rounds", "1", "--bench", str(alternate))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(shlex.split(result.stdout.splitlines()[-1])[:2], [sys.executable, str(alternate)])

    def test_legacy_and_tuned_jobs(self):
        for suite, names in (("legacy", ["decode.json", "prefill.json"]),
                             ("tuned", ["decode.json", "decode-repeat.json", "prefill.json", "decode-repeat-high.json"])):
            result = self.plan("--suite", suite, "--rounds", "1")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.count("--output"), len(names))
            for name in names:
                self.assertIn(f"/cache/test-only/{name}", result.stdout)

    def test_runner_prints_failed_benchmark_log(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "results"
            bench = root / "fails.py"
            bench.write_text('print("early startup line")\nprint("log line\\n" * 40)\n'
                             'raise SystemExit("model startup error")\n')
            result = subprocess.run([sys.executable, str(ROOT / "run.py"), str(output),
                                     "--bench", str(bench), "--suite", "legacy", "--rounds", "1",
                                     "--kv-budget", "2000000", "--concurrency", "1"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("model startup error", result.stderr)
            self.assertIn(str(output / "decode.log"), result.stderr)
            self.assertNotIn("early startup line", result.stderr)
            self.assertIn("early startup line", (output / "decode.log").read_text())
            self.assertIn("benchmark exited with code 1", result.stdout.lower())
            self.assertFalse((output / "prefill.log").exists())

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
