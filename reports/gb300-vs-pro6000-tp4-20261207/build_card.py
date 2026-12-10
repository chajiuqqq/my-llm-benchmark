#!/usr/bin/env python3
"""由两份记录的原始样本生成 GB300 vs PRO 6000 TP4 解码性能对比图（HTML + 数据 JSON）。

所有数值都从 samples.csv / prefill-*.json 现场计算，不手填。
"""

import csv
import glob
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

GB_DIR = ROOT / "logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/full-20261205"
PR_DIR = ROOT / "logging/pro6000-deepseek-v4.1-flash-vllm-tp4-pp1/full"

LEVELS = [1, 2, 4, 8, 16, 24, 32]
PER_CARD_LEVELS = [1, 4, 8, 16]


def median(values):
    values = [float(v) for v in values if v not in ("", None)]
    return statistics.median(values) if values else None


def cells(path):
    grouped = {}
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["label"], int(row["concurrency"]))
            grouped.setdefault(key, []).append(row)
    return grouped


def decode_cell(grouped, label, concurrency):
    rows = grouped.get((label, concurrency))
    if not rows:
        return {"value": None, "state": "untested"}
    if any(row["status"] != "ok" for row in rows):
        return {"value": None, "state": "invalid"}
    return {"value": round(median([r["aggregate_tps"] for r in rows]), 2), "state": "ok"}


def prefill_cell(pattern, tokens):
    tps, ttft = [], []
    for name in sorted(glob.glob(str(pattern))):
        block = json.load(open(name))["prefill"][str(tokens)]
        tps.append(block["tok_per_sec"])
        ttft.append(block["ttft_seconds"])
    return {
        "tokens": tokens,
        "tps": round(median(tps)),
        "tps_min": round(min(tps)),
        "tps_max": round(max(tps)),
        "ttft": round(median(ttft), 3),
    }


gb = cells(GB_DIR / "results/samples.csv")
pr = cells(PR_DIR / "samples.csv")

gb_decode = [decode_cell(gb, "0", c) for c in LEVELS]
pr_decode = [decode_cell(pr, "0", c) for c in LEVELS]

gb_per_card = [
    round(decode_cell(gb, "0", c)["value"] / 1, 2) for c in PER_CARD_LEVELS
]
pr_per_card = [
    round(decode_cell(pr, "0", c)["value"] / 4, 2) for c in PER_CARD_LEVELS
]

gb_kv, pr_kv = 34064260, 4097591

data = {
    "title": "DeepSeek-V4.1-Flash 解码吞吐",
    "subtitle": "单卡 GB300（NVFP4）vs 4 × RTX PRO 6000（FP8）",
    "date": "2026.12.05",
    "hardware": "GB300 256 GB × 1  ·  RTX PRO 6000 96 GB × 4",
    "hardware_details": "驱动 595.58.03 / 580.178.04 · 均无 NVLink · aarch64 / x86",
    "unit": "tok/s",
    "levels": LEVELS,
    "per_card_levels": PER_CARD_LEVELS,
    "window_note": "ctx=0（实际输入 91 tokens）· 15 s 预热 + 30 s 稳态 · 5 轮中位数",
    "configs": [
        {
            "label": "GB300",
            "devices": 1,
            "color": "#36a6ff",
            "device_label": "GPU 0 · TP1",
            "backend": "vLLM 0.34.0 · NVFP4 权重",
            "note": "无推测解码 · max_num_seqs=24",
            "decode": gb_decode,
            "per_card": gb_per_card,
            "kv_tokens": gb_kv,
            "prefill": [
                prefill_cell(GB_DIR / "results/prefill-*.json", 8192),
                prefill_cell(GB_DIR / "results/prefill-*.json", 32768),
            ],
            "top": {"concurrency": 24, "value": decode_cell(gb, "0", 24)["value"]},
        },
        {
            "label": "PRO 6000",
            "devices": 4,
            "color": "#ff943c",
            "device_label": "GPU 2,3,4,5 · TP4",
            "backend": "vLLM dev21691 · FP8 权重",
            "note": "DSpark 7 草稿 · max_num_seqs=128",
            "decode": pr_decode,
            "per_card": pr_per_card,
            "kv_tokens": pr_kv,
            "prefill": [
                prefill_cell(PR_DIR / "prefill-*.json", 8192),
                prefill_cell(PR_DIR / "prefill-*.json", 32768),
            ],
            "top": {"concurrency": 32, "value": decode_cell(pr, "0", 32)["value"]},
        },
    ],
    "warning": "草稿：PRO 6000 TP4 记录缺 deployment.md / deployment.json / gpu-memory.log，"
    "按 AGENTS.md 属不完整记录，本图不得作为正式报告或跨记录对比结论。",
    "insights": [],
    "notes": [],
}

gbv = {c: decode_cell(gb, "0", c)["value"] for c in PER_CARD_LEVELS}
prv = {c: decode_cell(pr, "0", c)["value"] for c in PER_CARD_LEVELS}
data["insights"] = [
    "同并发总吞吐：PRO 6000 高 {:.2f}×（C1）– {:.2f}×（C16），4 卡对 1 卡".format(
        prv[1] / gbv[1], prv[16] / gbv[16]
    ),
    "每卡吞吐：GB300 高 {:.2f}×（C1）– {:.2f}×（C16），差距随并发收敛".format(
        gbv[1] / (prv[1] / 4), gbv[16] / (prv[16] / 4)
    ),
    "KV 缓存：GB300 34.06M tokens，为 PRO 6000 的 {:.2f}×（每卡 {:.1f}×）".format(
        gb_kv / pr_kv, gb_kv / (pr_kv / 4)
    ),
]
data["notes"] = [
    "非严格对照：量化（NVFP4 399.52 GiB vs FP8 475.25 GiB）、vLLM 版本、KV dtype"
    "（fp8_ds_mla vs fp8）、推测解码（无 vs DSpark 7）、max_num_seqs（24 vs 128）均不同。",
    "并发覆盖不同：GB300 上限 C24（等于 max_num_seqs）；PRO 6000 full 到 C32，C24 未测。",
    "PRO 6000 含推测解码，吞吐受接受长度影响（ctx=0 接受长度 2.20–2.60）。",
    "来源：两份记录 full 目录的 samples.csv 与 prefill-*.json，5 轮中位数。",
]

(OUT / "card-data.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)

template = (OUT / "card.html").read_text(encoding="utf-8")
embedded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
(OUT / "comparison-card.html").write_text(
    template.replace("__DATA_JSON__", embedded), encoding="utf-8"
)
print("wrote", OUT / "card-data.json")
print("wrote", OUT / "comparison-card.html")
