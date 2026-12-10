#!/usr/bin/env python3
"""从 three-way-data.json 生成三方对照 markdown。

口径：
  - decode 全部取跨轮中位数，只用 samples.csv 全轮 ok 的格子
  - step 耗时 = 1000 / server_steps_per_s（server_steps_per_s 已用
    engine_steps / measurement_seconds 独立校验，偏差 < 1%）
  - 非 MTP 换算 = 合计 TPS / 接受长度（换算值，不是实测）
  - prefill 取 client 口径跨轮中位数（各记录 README 用的是单轮值，见下方标注）
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "three-way-data.json"), encoding="utf-8"))

KEYS = ["spark", "pro6000", "gb300"]
NAMES = {"spark": "Spark GB10", "pro6000": "Pro 6000", "gb300": "GB300"}
CTX = [(0, "0K（77 tok）"), (4096, "4K"), (32768, "32K"), (131072, "128K"), (252928, "256K")]
CONC = [1, 2, 4, 8, 16, 32]


def cell(key, rk, ctx, conc):
    v = DATA[key][rk].get(f"{ctx}|{conc}")
    return v if v and v["status"] == "ok" else None


def fmt(v, field, digits=2, scale=1.0):
    if v is None:
        return "INVALID"
    return f"{v[field] * scale:.{digits}f}"


def table(title, field, rk, digits=2, scale=1.0, unit="tok/s", note=""):
    lines = [f"### {title}", "", f"单位：{unit}。`INVALID` = 该格存在无效轮次，按流程整格不计入。", ""]
    head = "| 上下文 | 并发 | " + " | ".join(NAMES[k] for k in KEYS) + " |"
    lines += [head, "|---|---:|" + "---:|" * len(KEYS)]
    for ctx, clabel in CTX:
        for conc in CONC:
            vals = [cell(k, rk, ctx, conc) for k in KEYS]
            if all(v is None for v in vals):
                continue
            row = [f"| {clabel} | {conc} "]
            for v in vals:
                row.append("| " + (fmt(v, field, digits, scale) if v else "INVALID") + " ")
            lines.append("".join(row) + "|")
    if note:
        lines += ["", note]
    return "\n".join(lines)


def step_table():
    lines = [
        "### step 耗时（毫秒/引擎步，越小越快）",
        "",
        "`step 耗时 = 1000 / server_steps_per_s`。`server_steps_per_s` 已与",
        "`server_engine_steps / measurement_seconds` 独立比对，全部格子偏差 < 1%。",
        "MTP 一次前向产出一个引擎步，接受长度决定该步能吐出几个 token；",
        "所以 step 耗时是**剥离接受长度后的纯硬件速度**，而合计 TPS 还含接受长度的贡献。",
        "",
        "| 上下文 | 并发 | " + " | ".join(NAMES[k] for k in KEYS) + " |",
        "|---|---:|" + "---:|" * len(KEYS),
    ]
    for ctx, clabel in CTX:
        for conc in CONC:
            vals = [cell(k, "full", ctx, conc) for k in KEYS]
            if all(v is None for v in vals):
                continue
            row = [f"| {clabel} | {conc} "]
            for v in vals:
                row.append("| " + (f"{v['step_ms']:.3f}" if v else "INVALID") + " ")
            lines.append("".join(row) + "|")
    return "\n".join(lines)


def ratio_table():
    lines = [
        "### 相对倍数（以 Spark GB10 = 1.00×）",
        "",
        "| 上下文 | 并发 | " + " | ".join(NAMES[k] for k in KEYS[1:]) + " |",
        "|---|---:|" + "---:|" * (len(KEYS) - 1),
    ]
    for ctx, clabel in CTX:
        for conc in CONC:
            base = cell("spark", "full", ctx, conc)
            if base is None:
                continue
            row = [f"| {clabel} | {conc} "]
            for k in KEYS[1:]:
                v = cell(k, "full", ctx, conc)
                row.append("| " + (f"{v['aggregate_tps'] / base['aggregate_tps']:.2f}×" if v else "INVALID") + " ")
            lines.append("".join(row) + "|")
    return "\n".join(lines)


def peak_table():
    lines = [
        "### 峰值吞吐（peak 轮，3 轮中位数）",
        "",
        "| 上下文 | 并发 | " + " | ".join(NAMES[k] for k in KEYS) + " |",
        "|---|---:|" + "---:|" * len(KEYS),
    ]
    for ctx, clabel in [(0, "0K（77 tok）"), (32768, "32K")]:
        for conc in [1, 2, 4, 8, 16, 32, 48, 64, 96, 128]:
            vals = [cell(k, "peak", ctx, conc) for k in KEYS]
            if all(v is None for v in vals):
                continue
            row = [f"| {clabel} | {conc} "]
            for v in vals:
                row.append("| " + (f"{v['aggregate_tps']:.2f}" if v else "INVALID") + " ")
            lines.append("".join(row) + "|")
    return "\n".join(lines)


def prefill_table():
    lines = [
        "### 冷 prefill（client 口径，5 轮中位数）",
        "",
        "| 指标 | " + " | ".join(NAMES[k] for k in KEYS) + " |",
        "|---|" + "---:|" * len(KEYS),
    ]
    for prompt_len, label in [(8192, "8K"), (32768, "32K")]:
        row_ttft = [f"| {label} TTFT (s) "]
        row_tps = [f"| {label} 吞吐 (tok/s) "]
        for k in KEYS:
            v = DATA[k]["prefill"].get(str(prompt_len))
            row_ttft.append("| " + (f"{v['ttft_seconds']:.3f}" if v else "-") + " ")
            row_tps.append("| " + (f"{v['tok_per_sec']:,.0f}" if v else "-") + " ")
        lines.append("".join(row_ttft) + "|")
        lines.append("".join(row_tps) + "|")
    lines += [
        "",
        "> 口径说明：本表取 5 轮中位数。各记录 `README.md` 里的 prefill 数字是 `prefill-1.json`",
        "> 的单轮值，两者会有小幅差异（例如 GB300 32K：README 写 57138，本表中位数 57428）。",
        "> 本报告全表统一用中位数，不混用单轮值。",
    ]
    return "\n".join(lines)


def non_mtp_table():
    lines = [
        "### 非 MTP 换算（合计 TPS ÷ 接受长度）",
        "",
        "**这是换算值，不是实测**：三条记录都没有真正关掉 MTP 复测。",
        "接受长度取自 vLLM 独立的 draft / accepted 计数器。",
        "",
        "| 上下文 | 并发 | " + " | ".join(NAMES[k] for k in KEYS) + " |",
        "|---|---:|" + "---:|" * len(KEYS),
    ]
    for ctx, clabel in CTX:
        for conc in CONC:
            vals = [cell(k, "full", ctx, conc) for k in KEYS]
            if all(v is None for v in vals):
                continue
            row = [f"| {clabel} | {conc} "]
            for v in vals:
                row.append("| " + (f"{v['non_mtp_tps']:.2f}" if v else "INVALID") + " ")
            lines.append("".join(row) + "|")
    return "\n".join(lines)


def accept_table():
    lines = [
        "### 接受长度（tok/step）",
        "",
        "三条记录都是 MTP-3，接受长度在同一区间，**接受长度不是三者差异的来源**。",
        "",
        "| 上下文 | 并发 | " + " | ".join(NAMES[k] for k in KEYS) + " |",
        "|---|---:|" + "---:|" * len(KEYS),
    ]
    for ctx, clabel in CTX:
        for conc in CONC:
            vals = [cell(k, "full", ctx, conc) for k in KEYS]
            if all(v is None for v in vals):
                continue
            row = [f"| {clabel} | {conc} "]
            for v in vals:
                row.append("| " + (f"{v['accept_len']:.3f}" if v else "INVALID") + " ")
            lines.append("".join(row) + "|")
    return "\n".join(lines)


def main():
    parts = [
        "# Qwen3.6-35B-A3B-NVFP4 三方实测对照（原始提取）",
        "",
        "由 `build/extract_three.py` 从三条记录的原始 `decode*.json` / `prefill*.json` / `samples.csv` 提取，",
        "由 `build/make_tables.py` 排版。**所有数字均为跨轮中位数**，无效格子记 `INVALID`，不补 0、不估算。",
        "",
        "| 记录 | 目录 | 轮次 |",
        "|---|---|---|",
    ]
    for k in KEYS:
        parts.append(
            f"| {NAMES[k]} | `{DATA[k]['dir']}` | "
            f"full / peak（见各记录 `README.md`） |"
        )
    parts += [
        "",
        table("合计吞吐（full 轮，5 轮中位数）", "aggregate_tps", "full"),
        "",
        table("单请求吞吐（full 轮，5 轮中位数）", "per_user_tps", "full"),
        "",
        peak_table(),
        "",
        step_table(),
        "",
        prefill_table(),
        "",
        non_mtp_table(),
        "",
        accept_table(),
        "",
        ratio_table(),
        "",
    ]
    dest = os.path.join(os.path.dirname(HERE), "three-way-extract.md")
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts))
    print("written", dest)


if __name__ == "__main__":
    main()
