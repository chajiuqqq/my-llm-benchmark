#!/usr/bin/env python3
"""从三条 qwen3.6-35b-a3b-nvfp4 记录的原始 decode JSON 提取三方对照数据。

产出：
  three-way-data.json   机器可读的完整提取结果（含每轮原始值）
  three-way-extract.md  人可读的核对表

step 耗时 = 1000 / server_steps_per_s（毫秒/引擎步）。
server_steps_per_s 与 server_engine_steps / measurement_seconds 互为独立来源，
本脚本会同时打印两者比值供核对。
"""
import json
import os
import statistics
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

RECORDS = {
    "spark": {
        "dir": "logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1",
        "rounds": {"full": "full-20261206", "peak": "peak-20261207"},
        "label": "Spark GB10",
        "prefill_round": "full-20261206",
    },
    "pro6000": {
        "dir": "logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1",
        "rounds": {"full": "full-20261207-gpu2-mtp3-nopc", "peak": "peak-20261207-gpu2-mtp3-nopc"},
        "label": "RTX PRO 6000",
        "prefill_round": "full-20261207-gpu2-mtp3-nopc",
    },
    "gb300": {
        "dir": "logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1",
        "rounds": {"full": "full-20261208", "peak": "peak-20261208"},
        "label": "GB300",
        "prefill_round": "full-20261208",
    },
}

CTX_LABEL = {0: "0K", 4096: "4K", 32768: "32K", 131072: "128K", 252928: "256K"}


def load_round(rel_dir, round_dir):
    """读取一个轮次目录下所有 decode*.json，返回 {(ctx, C): [每轮 dict]}。"""
    base = os.path.join(REPO, rel_dir, round_dir, "results")
    cells = {}
    for name in sorted(os.listdir(base)):
        if not (name.startswith("decode") and name.endswith(".json")):
            continue
        data = json.load(open(os.path.join(base, name), encoding="utf-8"))
        for r in data["results"]:
            key = (r["context_tokens"], r["concurrency"])
            cells.setdefault(key, []).append(
                {
                    "file": name,
                    "aggregate_tps": r.get("aggregate_tps", 0.0),
                    "per_user_tps": r.get("output_tps_per_user_avg", 0.0),
                    "steps_per_s": r.get("server_steps_per_s", 0.0),
                    "engine_steps": r.get("server_engine_steps", 0.0),
                    "measurement_seconds": r.get("measurement_seconds", 0.0),
                    "accept_len": r.get("server_accept_len_effective", 0.0),
                    "spec_drafts": r.get("server_spec_drafts", 0),
                    "spec_draft_tokens": r.get("server_spec_draft_tokens", 0),
                    "spec_accepted_tokens": r.get("server_spec_accepted_tokens", 0),
                    "tpot_avg_ms": r.get("inter_token_latency_avg", 0.0) * 1000.0,
                    "ttft_p50_ms": r.get("ttft_p50", 0.0) * 1000.0,
                    "effective_concurrency": r.get("effective_concurrency", 0),
                    "num_errors": r.get("num_errors", 0),
                    "underfilled": bool(r.get("underfilled", False)),
                    "capacity_limited": bool(r.get("capacity_limited", False)),
                    "loop_detected": bool(r.get("loop_detected", False)),
                }
            )
    return cells


def read_status(rel_dir, round_dir):
    """读取 samples.csv 的状态列，返回 {(ctx, C): 全部轮次的状态列表}。

    每格在 samples.csv 里有多轮行，必须所有轮次都 ok 才算有效；
    只看最后一行会把「某一轮无效」的格子误判成有效。
    """
    import csv

    path = os.path.join(REPO, rel_dir, round_dir, "results", "samples.csv")
    out = {}
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = (int(row["context_tokens"]), int(row["concurrency"]))
            out.setdefault(key, []).append(row["status"])
    return out


def load_prefill(rel_dir, round_dir):
    """读取一个轮次目录下的 prefill*.json，返回 {prompt_len: [每轮 dict]}。"""
    base = os.path.join(REPO, rel_dir, round_dir, "results")
    cells = {}
    for name in sorted(os.listdir(base)):
        if not (name.startswith("prefill") and name.endswith(".json")):
            continue
        data = json.load(open(os.path.join(base, name), encoding="utf-8"))
        for prompt_len, rec in (data.get("prefill") or {}).items():
            cells.setdefault(int(prompt_len), []).append(
                {
                    "file": name,
                    "ttft_seconds": rec.get("client_ttft_seconds", 0.0),
                    "tok_per_sec": rec.get("client_tok_per_sec", 0.0),
                    "prompt_tokens": rec.get("prompt_tokens", 0),
                    "method": rec.get("method", ""),
                }
            )
    return cells


def summarize(samples):
    """跨轮取中位数。无效轮（errors/underfilled/capacity/loop/非正 tps）先剔除。"""
    valid = [
        s
        for s in samples
        if s["aggregate_tps"] > 0
        and s["num_errors"] == 0
        and not s["underfilled"]
        and not s["capacity_limited"]
        and not s["loop_detected"]
        and s["steps_per_s"] > 0
    ]
    if not valid:
        return None
    med = lambda key: statistics.median([s[key] for s in valid])
    steps_per_s = med("steps_per_s")
    return {
        "rounds_valid": len(valid),
        "rounds_total": len(samples),
        "aggregate_tps": med("aggregate_tps"),
        "per_user_tps": med("per_user_tps"),
        "steps_per_s": steps_per_s,
        "step_ms": 1000.0 / steps_per_s,
        "accept_len": med("accept_len"),
        "tpot_avg_ms": med("tpot_avg_ms"),
        "ttft_p50_ms": med("ttft_p50_ms"),
        "non_mtp_tps": med("aggregate_tps") / med("accept_len"),
    }


def main():
    out = {}
    report = []
    for key, cfg in RECORDS.items():
        out[key] = {"label": cfg["label"], "dir": cfg["dir"], "full": {}, "peak": {}}
        for round_key, round_dir in cfg["rounds"].items():
            cells = load_round(cfg["dir"], round_dir)
            status = read_status(cfg["dir"], round_dir)
            for (ctx, conc), samples in sorted(cells.items()):
                summary = summarize(samples)
                cell_statuses = status.get((ctx, conc), ["missing"])
                cell_status = "ok" if set(cell_statuses) == {"ok"} else ";".join(
                    sorted({s for s in cell_statuses if s != "ok"})
                ) or "missing"
                if summary is None or cell_status != "ok":
                    out[key][round_key][f"{ctx}|{conc}"] = {
                        "context_tokens": ctx,
                        "concurrency": conc,
                        "status": "INVALID" if summary is None or cell_status != "ok" else cell_status,
                        "csv_status": cell_status,
                        "rounds_valid": summary["rounds_valid"] if summary else 0,
                        "rounds_total": len(samples),
                    }
                    continue
                out[key][round_key][f"{ctx}|{conc}"] = {
                    "context_tokens": ctx,
                    "context_label": CTX_LABEL.get(ctx, str(ctx)),
                    "concurrency": conc,
                    "status": "ok",
                    **{k: round(v, 4) for k, v in summary.items()},
                }
            # prefill（冷启动，client 口径）
            prefill_cells = load_prefill(cfg["dir"], cfg["prefill_round"])
            out[key]["prefill"] = {}
            for prompt_len, samples in sorted(prefill_cells.items()):
                valid = [x for x in samples if x["tok_per_sec"] > 0]
                if not valid:
                    continue
                out[key]["prefill"][str(prompt_len)] = {
                    "prompt_len": prompt_len,
                    "rounds": len(valid),
                    "ttft_seconds": round(statistics.median([x["ttft_seconds"] for x in valid]), 4),
                    "tok_per_sec": round(statistics.median([x["tok_per_sec"] for x in valid]), 1),
                    "method": valid[0]["method"],
                }
            # 独立校验：server_steps_per_s vs engine_steps / measurement_seconds
            for (ctx, conc), samples in sorted(cells.items()):
                for s in samples:
                    if s["steps_per_s"] <= 0 or s["measurement_seconds"] <= 0:
                        continue
                    derived = s["engine_steps"] / s["measurement_seconds"]
                    if abs(derived - s["steps_per_s"]) / s["steps_per_s"] > 0.01:
                        report.append(
                            f"!! {key}/{round_dir} ctx={ctx} C={conc} {s['file']}: "
                            f"steps_per_s={s['steps_per_s']:.3f} vs engine_steps/meas={derived:.3f}"
                        )
    dest = os.path.join(os.path.dirname(__file__), "three-way-data.json")
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("written", dest)
    for line in report:
        print(line)
    if not report:
        print("steps_per_s 独立校验：全部一致（偏差 < 1%）")


if __name__ == "__main__":
    sys.exit(main())
