#!/usr/bin/env python3
"""Summarize raw llm_decode_bench JSON without hiding invalid/missing cells."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics

from run import parse_context


FLAGS = ("num_errors", "warmup_timed_out", "loop_detected", "failure_reason")
METRICS = {"aggregate_tps": "aggregate_tps", "per_user_tps": "output_tps_per_user_avg",
           "tpot_avg_ms": "inter_token_latency_avg", "tpot_p50_ms": "inter_token_latency_p50",
           "tpot_p90_ms": "inter_token_latency_p90", "ttft_p50_ms": "ttft_p50",
           "input_tokens": "input_seq_len_avg", "effective_concurrency": "effective_concurrency",
           "cached_tokens": "cached_input_tokens_avg", "prefill_tok_s": "prefill_tok_s_p50",
           "queue": "avg_queue_reqs", "steps_per_s": "server_steps_per_s",
           "accepted_length": "server_accept_len_effective"}


def number(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def collect(root):
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    jobs = manifest["jobs"] if manifest else [{"file": p.name, "round": p.stem}
                                              for p in sorted(root.glob("decode*.json"))]
    rows = []
    for job in jobs:
        if not (job["file"].startswith("decode") or job["file"].startswith("baseline")
                or job["file"].startswith("peak")):
            continue
        path = root / job["file"]
        cells = {}
        error = None
        try:
            data = json.loads(path.read_text())
            for cell in data["results"]:
                key = (cell["context_tokens"], cell["concurrency"])
                if key in cells:
                    raise ValueError(f"duplicate cell {key}")
                cells[key] = cell
        except (OSError, ValueError, KeyError, TypeError) as exc:
            error = str(exc)
        expected = [(job["context_tokens"], c) for c in job["concurrency"]] if manifest else list(cells)
        if not expected:
            expected = [(None, None)]
        for context, concurrency in expected:
            cell = cells.get((context, concurrency), {})
            problems = [error] if error else []
            if not cell:
                problems.append("missing cell")
            problems += [f"{flag}={cell[flag]}" for flag in FLAGS if cell.get(flag)]
            if job.get("error"):
                problems.append(job["error"])
            elif job.get("exit_code", 0):
                problems.append(f"benchmark exited with code {job['exit_code']}")
            if job.get("copy_exit_code", 0):
                problems.append(f"artifact copy exited with code {job['copy_exit_code']}")
            row = {"file": job["file"], "round": job["round"], "label": job.get("label", str(context)),
                   "context_tokens": context, "concurrency": concurrency,
                   "aggregate_source": cell.get("aggregate_source")}
            for target, source in METRICS.items():
                value = cell.get(source)
                row[target] = value * 1000 if number(value) and target.endswith("_ms") else value
            if "cached_tokens" not in cell:
                cached = [sample.get("cached_tokens") for sample in cell.get("request_samples") or []
                          if number(sample.get("cached_tokens"))]
                row["cached_tokens"] = statistics.median(cached) if cached else 0
            if "prefill_tok_s" not in cell:
                prefill = [max(0, sample.get("input_tokens", 0) - sample.get("cached_tokens", 0))
                           / sample["ttft"] for sample in cell.get("request_samples") or []
                           if number(sample.get("ttft")) and sample["ttft"] > 0
                           and sample.get("input_tokens", 0) > sample.get("cached_tokens", 0)]
                row["prefill_tok_s"] = statistics.median(prefill) if prefill else None
            if not number(row["input_tokens"]) or row["input_tokens"] <= 0:
                problems.append("missing/nonpositive input_tokens")
            if manifest and number(row["input_tokens"]):
                settings = manifest["settings"]
                if row["input_tokens"] + settings["max_tokens"] > settings["model_context_limit"]:
                    problems.append("observed input plus output exceeds model limit")
                if context and abs(row["input_tokens"] - context) > max(64, context * .005):
                    problems.append("observed input outside exact-target tolerance")
            if (job["file"].startswith(("baseline", "peak"))
                    and number(row["cached_tokens"]) and row["cached_tokens"] > 0):
                problems.append("unique-prefix baseline reused cached prompt tokens")

            # TTFT describes requests that produced tokens, even if the
            # scheduler could not maintain the requested decode concurrency.
            ttft_problems = problems.copy()
            if not number(row["ttft_p50_ms"]) or row["ttft_p50_ms"] <= 0:
                ttft_problems.append("missing/nonpositive ttft_p50_ms")
            if cell.get("request_count") == 0:
                ttft_problems.append("no generated requests")
                problems.append("no generated requests")

            problems += [f"{flag}={cell[flag]}" for flag in ("capacity_limited", "underfilled")
                         if cell.get(flag)]
            for key in ("aggregate_tps", "per_user_tps", "tpot_avg_ms", "tpot_p50_ms", "tpot_p90_ms",
                        "effective_concurrency"):
                if not number(row[key]) or row[key] <= 0:
                    problems.append(f"missing/nonpositive {key}")
            # At C1 a scheduler scrape can fall between consecutive requests.
            if concurrency == 1:
                if any(number(cell.get(k)) and cell[k] > 0
                       for k in ("avg_queue_reqs", "max_queue_reqs", "queue_fraction")):
                    problems.append("queued requests at C1")
            elif (concurrency and concurrency > 1 and number(row["effective_concurrency"])
                  and row["effective_concurrency"] < concurrency * .95):
                problems.append("effective concurrency <95% of target")
            row["status"] = "; ".join(problems) if problems else "ok"
            row["ttft_status"] = "; ".join(ttft_problems) if ttft_problems else "ok"
            rows.append(row)
    return rows


def collect_quick(root):
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        return []
    manifest = json.loads(manifest_path.read_text())
    rows = []
    for job in manifest["jobs"]:
        if job.get("mode") != "quick":
            continue
        path = root / job["file"]
        try:
            data = json.loads(path.read_text())
            cells = data["cells"]
            if not isinstance(cells, list):
                raise ValueError("cells must be a list")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            cells = [{"name": "quick", "status": "invalid", "error": str(exc)}]
        if job.get("error"):
            cells = [{**cell, "status": "invalid", "error": job["error"]} for cell in cells]
        for cell in cells:
            samples = cell.get("samples") or []
            row = {"file": job["file"], "round": job["round"], "label": cell.get("name", "quick"),
                   "context_tokens": None, "concurrency": 1, "aggregate_source": "quick_finite_requests",
                   "aggregate_tps": cell.get("aggregate_decode_tok_s"),
                   "per_user_tps": cell.get("aggregate_decode_tok_s"),
                   "ttft_p50_ms": cell.get("ttft_s", 0) * 1000,
                   "input_tokens": cell.get("prompt_tokens"),
                   "output_tokens": cell.get("completion_tokens"),
                   "uncached_input_tokens": cell.get("uncached_prompt_tokens"),
                   "cached_tokens": cell.get("cached_tokens"),
                   "prefill_tok_s": statistics.median([s["prefill_tok_s"] for s in samples if number(s.get("prefill_tok_s"))])
                   if any(number(s.get("prefill_tok_s")) for s in samples) else None,
                   "tool_called": cell.get("tool_called"), "status": cell.get("status", "invalid")}
            if cell.get("error"):
                row["status"] = f"invalid: {cell['error']}"
            rows.append(row)
    return rows


def smoke_report(root):
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        return "", []
    errors = []
    lines = []
    for job in json.loads(manifest_path.read_text())["jobs"]:
        if job.get("mode") != "smoke":
            continue
        if job.get("error") or job.get("exit_code", 0):
            errors.append(f"{job['file']}: {job.get('error') or 'smoke failed'}")
        try:
            data = json.loads((root / job["file"]).read_text())
            if not data["cases"] or data.get("status", "ok") != "ok":
                errors.append(f"{job['file']}: smoke failed or missing cases")
            for case in data["cases"]:
                lines.append(f"- {case['name']}: {case.get('status', 'missing')}")
                if case.get("status") != "ok":
                    errors.append(f"{job['file']} / {case['name']}: {case.get('error') or case.get('checks')}")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"{job['file']}: {exc}")
    return ("## Smoke\n\n" + "\n".join(lines) + "\n\n" if lines else ""), errors


def quick_report(rows):
    if not rows:
        return ""
    groups = {}
    for row in rows:
        groups.setdefault(row["label"], []).append(row)
    lines = ["", "## Quick（C1，有限请求）", "",
             "每格为各轮中位数；Agent 为两轮合计有效输出 token / 两轮 decode 秒。不是 30 秒稳态窗口，不能与 baseline 合计 TPS 直接横比。",
             "", "| Workload | 轮数 | Decode tok/s | TTFT ms | 输入 tokens | 输出 tokens | 缓存 tokens | Prefill tok/s | 工具调用 | 状态 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|---|"]
    for label, samples in groups.items():
        valid = all(sample["status"] == "ok" for sample in samples)
        def median(key):
            values = [sample[key] for sample in samples if number(sample.get(key))]
            return statistics.median(values) if values else None
        def fmt(value):
            return f"{value:.2f}" if number(value) else "—"
        lines.append(f"| {label} | {len(samples)} | {fmt(median('aggregate_tps'))} | {fmt(median('ttft_p50_ms'))} | "
                     f"{fmt(median('input_tokens'))} | {fmt(median('output_tokens'))} | {fmt(median('cached_tokens'))} | "
                     f"{fmt(median('prefill_tok_s'))} | "
                     f"{median('tool_called') if label.startswith('agent_') else '—'} | {'ok' if valid else 'INVALID'} |")
    return "\n".join(lines) + "\n"


def prefill_errors(root):
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        return []
    manifest = json.loads(manifest_path.read_text())
    targets = manifest.get("prefill_contexts")
    if targets is None:
        recorded = manifest.get("settings", {}).get("prefill_contexts", "")
        targets = [parse_context(item)[1] for item in recorded.split(",") if item.strip()]
    errors = []
    for job in manifest["jobs"]:
        filename = job["file"]
        if not filename.startswith("prefill"):
            continue
        if job.get("error"):
            errors.append(f"{filename}: {job['error']}")
        elif job.get("exit_code", 0):
            errors.append(f"{filename}: benchmark exited with code {job['exit_code']}")
        if job.get("copy_exit_code", 0):
            errors.append(f"{filename}: artifact copy exited with code {job['copy_exit_code']}")
        try:
            cells = json.loads((root / filename).read_text())["prefill"]
            if not isinstance(cells, dict):
                raise ValueError("prefill must be an object")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"{filename}: {exc}")
            continue
        for target in targets:
            cell = cells.get(str(target))
            if not isinstance(cell, dict):
                errors.append(f"{filename} / ctx={target}: missing prefill cell")
                continue
            for field in ("samples", "prompt_tokens", "client_ttft_seconds", "client_tok_per_sec"):
                value = cell.get(field)
                if not number(value) or value <= 0:
                    errors.append(f"{filename} / ctx={target}: missing/nonpositive {field}")
            tokens = cell.get("prompt_tokens")
            if number(tokens) and abs(tokens - target) > max(64, target * .005):
                errors.append(f"{filename} / ctx={target}: observed input outside exact-target tolerance")
    return errors


def report(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["label"], row["context_tokens"], row["concurrency"]), []).append(row)
    medians = {}
    for key, samples in groups.items():
        # Any failed round invalidates the group; do not select successful runs.
        if all(s["status"] == "ok" for s in samples):
            medians[key] = {metric: statistics.median([s[metric] for s in samples if number(s[metric])])
                            for metric in METRICS if any(number(s[metric]) for s in samples)}
    lines = ["# Decode 上下文基准", "", "Decode 与 TTFT 分别取各轮中位数，各自要求全部轮次有效。C1 不应用 95% 并发门槛。原始值见 samples.csv。",
             "TPOT 来自 inter_token_latency（排除 TTFT），单请求 TPS 来自 output_tps_per_user；合计 TPS 使用稳态窗口。",
             "Prefill tok/s 为请求未缓存输入 tokens / TTFT 的中位数，包含排队与网络开销，不是纯服务端 prefill 内核速率。",
             "TPOT p50/p90 是请求平均 TPOT 的分位数，再跨轮取中位数；不是所有 token 间隔的分位数。", "",
             "| 场景 | 目标输入 | 并发 | 样本数 | 实际输入 | 缓存 tokens | Prefill tok/s | 合计 TPS | 单请求 TPS | TPOT avg ms | TPOT p50 ms | TPOT p90 ms | TPS vs 0 | TPOT vs 0 | 状态 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    def fmt(value):
        return f"{value:.2f}" if number(value) else "—"
    for key, samples in groups.items():
        label, context, concurrency = key
        values = medians.get(key, {})
        baseline = medians.get(("0", 0, concurrency), {})
        tps_delta = tpot_delta = "—"
        if context and values and baseline:
            tps_delta = f"{(values['aggregate_tps'] / baseline['aggregate_tps'] - 1) * 100:+.1f}%"
            tpot_delta = f"{(values['tpot_avg_ms'] / baseline['tpot_avg_ms'] - 1) * 100:+.1f}%"
        metrics = [fmt(values.get(k)) for k in ("input_tokens", "cached_tokens", "prefill_tok_s", "aggregate_tps",
                                                "per_user_tps", "tpot_avg_ms", "tpot_p50_ms", "tpot_p90_ms")]
        lines.append(f"| {label} | {context} | {concurrency} | {len(samples)} | " + " | ".join(metrics)
                     + f" | {tps_delta} | {tpot_delta} | {'ok' if values else 'INVALID'} |")
    lines += ["", "## 首字延迟", "",
              "TTFT 统计已生成 token 的请求，包含排队时间。Decode 未通过时，仅供观察，不能代表目标并发下的稳态表现。", "",
              "| 场景 | 目标输入 | 并发 | 有效轮次 | TTFT p50 ms | TTFT 状态 | Decode 状态 |",
              "|---|---:|---:|---:|---:|---|---|"]
    for key, samples in groups.items():
        label, context, concurrency = key
        times = [s["ttft_p50_ms"] for s in samples if s["ttft_status"] == "ok"]
        valid = len(times) == len(samples)
        value = fmt(statistics.median(times)) if valid else "—"
        lines.append(f"| {label} | {context} | {concurrency} | {len(times)}/{len(samples)} | {value} | "
                     f"{'ok' if valid else '缺失或无效'} | {'ok' if key in medians else 'INVALID'} |")
    invalid = [row for row in rows if row["status"] != "ok"]
    reduced = []
    for label, ctx in sorted({(row["label"], row["context_tokens"]) for row in rows
                              if isinstance(row["label"], str) and row["label"].lower().endswith("k")
                              and row["label"][:-1].isdigit() and isinstance(row["context_tokens"], int)}):
        nominal = int(label[:-1]) * 1024
        if ctx != nominal:
            reduced.append((label.upper(), nominal, ctx))
    for upper, nominal, ctx in reduced:
        lines += ["", f"{upper} 为总上下文上限场景，已为输出预留空间；输入目标为 {ctx} tokens，"
                  f"不是完整 {nominal}-token 输入。实际输入见表中 usage 统计。"]
    if invalid:
        lines += ["", "无效／缺失样本：", ""]
        lines += [f"- {row['file']} / ctx={row['context_tokens']} / C{row['concurrency']}: {row['status']}" for row in invalid]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output-dir", type=Path, help="Write samples.csv and summary.md here instead of the input directory")
    args = parser.parse_args()
    output = args.output_dir or args.directory
    rows = collect(args.directory)
    quick_rows = collect_quick(args.directory)
    smoke_summary, smoke_failures = smoke_report(args.directory)
    if not rows and not quick_rows and not smoke_summary and not smoke_failures:
        parser.error("no decode results found")
    all_rows = rows + quick_rows
    fieldnames = list(dict.fromkeys(key for row in all_rows for key in row))
    output.mkdir(parents=True, exist_ok=True)
    with (output / "samples.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)
    summary = smoke_summary + (report(rows) if rows else "")
    summary += quick_report(quick_rows)
    errors = prefill_errors(args.directory)
    errors += smoke_failures
    errors += [f"{row['file']} / {row['label']} / r{row['round']}: {row['status']}"
               for row in quick_rows if row["status"] != "ok"]
    if errors:
        summary += "\n## 无效／缺失样本\n\n" + "\n".join(f"- {error}" for error in errors) + "\n"
    (output / "summary.md").write_text(summary)
    print(summary)
    if errors or any(row["status"] != "ok" for row in all_rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
