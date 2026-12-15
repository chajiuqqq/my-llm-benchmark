#!/usr/bin/env bash
set -uo pipefail

model='Qwen3.8-27B-AMD'
deployment='ghcr.io/asf0/strix-vllm:0.2.0，前缀缓存开启，MTP num_speculative_tokens=3，max-model-len=16384，max-num-seqs=64'

out=$(mktemp -d "amd-aiperf-$(date +%Y%m%d-%H%M%S)-XXXXXX") || exit 1
printf '结果目录：%s\n' "$out"
exec > >(tee "$out/run.log") 2>&1
printf 'AMD 服务模型 %s\nAMD 部署配置（按部署命令记录） %s\n' "$model" "$deployment"

{
  for c in 1 2 4 8 16 32; do printf 'short-c%s 77 256 %s 50\n' "$c" "$c"; done
  for c in 1 2 4 8; do printf 'long-1k-c%s 1024 1024 %s 20\n' "$c" "$c"; done
  for c in 8 16 64; do printf 'stable-c%s 9216 1024 %s 500\n' "$c" "$c"; done
} > "$out/cases.txt"

failed=0
while read -r name isl osl concurrency requests; do
  printf '\n开始 %s，输入 %s，输出 %s，并发 %s，请求 %s\n' "$name" "$isl" "$osl" "$concurrency" "$requests"
  aiperf profile \
    --url http://127.0.0.1:8000 \
    --model "$model" \
    --tokenizer /home/devv/models/Qwen3.8-27B-AMD \
    --endpoint-type chat --streaming --use-server-token-count --ui none \
    --prompt-corpus random --random-corpus-style vllm \
    --random-range-ratio 0 --random-seed 0 \
    --isl "$isl" --osl "$osl" \
    --num-dataset-entries "$requests" --dataset-sampling-strategy sequential \
    --concurrency "$concurrency" --request-count "$requests" \
    --extra-inputs '{"ignore_eos":true,"chat_template_kwargs":{"enable_thinking":true}}' \
    --request-timeout-seconds 900 --wait-for-model-timeout 30 \
    --server-metrics-formats json jsonl --export-level records \
    --artifact-dir "$out/$name" </dev/null 2>&1 | tee "$out/$name.log"
  rc=$?
  printf '%s\t%s\n' "$name" "$rc" >> "$out/exit-codes.tsv"
  (( rc == 0 )) || failed=$((failed + 1))
done < "$out/cases.txt"

# 汇总 AIPerf 的本轮结果与飞书截图里的 NV 实测参照
python3 - "$out" "$model" "$deployment" <<'PY'
import csv
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
model, deployment = sys.argv[2:]
# NV 成功数、实际输入、实际输出、整轮秒数、TTFT P50、TTFT P95
nv = {
    "short-c1": (50, 6470, 12800, 1135.08, None, None),
    "short-c32": (50, 6470, 12800, 65.60, 1054.11, 1556.32),
    "stable-c8": (500, 4634210, 512000, 8394.53, None, None),
    "long-1k-c1": (20, 21529, 20480, 1812.45, 502.72, 509.26),
}
exit_codes = dict(line.split() for line in (root / "exit-codes.tsv").read_text().splitlines())

with (root / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as file:
    report = csv.writer(file)
    report.writerow(["用例", "AMD并发", "请求数", "AMD成功", "AMD失败", "AMD输入tokens", "AMD输出tokens",
                     "AMD输出tok/s", "AMD TTFT P50 ms", "AMD TTFT P95 ms",
                     "NV成功", "NV输入tokens", "NV输出tokens", "NV输出tok/s",
                     "NV TTFT P50 ms", "NV TTFT P95 ms", "部署配置吞吐差%", "状态", "AMD 服务模型", "AMD 部署配置"])
    for line in (root / "cases.txt").read_text().splitlines():
        name, _, _, concurrency, requests = line.split()
        detail = root / name / "profile_export.jsonl"
        summary = root / name / "profile_export_aiperf.json"
        try:
            rows = [json.loads(line) for line in detail.read_text(encoding="utf-8").splitlines() if line.strip()]
            rows = [row for row in rows if (row.get("metadata") or {}).get("benchmark_phase") in (None, "profiling")]
            success = [row for row in rows if row.get("error") is None
                       and not (row.get("metadata") or {}).get("was_cancelled")]
            stats = json.loads(summary.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            print(f"{name}：{error}", file=sys.stderr)
            rows = success = []
            stats = {}

        totals = []
        for key in ("input_sequence_length", "output_token_count"):
            values = [((row.get("metrics") or {}).get(key) or {}).get("value") for row in success]
            totals.append(sum(values) if values and all(isinstance(n, (int, float)) for n in values) else None)

        amd_tps = stats.get("output_token_throughput", {}).get("avg")
        ttft = stats.get("time_to_first_token", {})
        n, n_in, n_out, seconds, n_p50, n_p95 = nv.get(name, (None,) * 6)
        nv_tps = n_out / seconds if seconds else None
        delta = None
        if exit_codes.get(name) != "0" or len(success) != int(requests) or None in totals or amd_tps is None:
            status = "AMD 用例失败或导出不完整"
        elif nv_tps is None:
            status = "仅 AMD 实测"
        elif (len(success), *totals) != (n, n_in, n_out):
            status = "实际请求数或 token 总量不同，仅并列"
        else:
            delta = round((amd_tps / nv_tps - 1) * 100, 2)
            status = "整档请求数与 token 总量对齐，按部署配置对比"
        report.writerow([name, concurrency, requests, len(success) if rows else None,
                         len(rows) - len(success) if rows else None, *totals, amd_tps,
                         ttft.get("p50"), ttft.get("p95"), n, n_in, n_out,
                         round(nv_tps, 2) if nv_tps is not None else None, n_p50, n_p95, delta, status,
                         model, deployment])

print(f"对比表：{root / 'comparison.csv'}")
PY
report_rc=$?

printf '\nAIPerf 命令失败 %s 档。结果目录：%s\n' "$failed" "$out"
(( failed == 0 && report_rc == 0 ))
