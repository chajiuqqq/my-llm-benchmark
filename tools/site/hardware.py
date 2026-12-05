"""Source-backed metadata and single-user performance for the hardware matrix."""
import csv
import json
from collections import defaultdict
from math import isfinite
from statistics import median

COUNTS = (1, 2, 3, 4, 8)
FAMILIES = {'pro5000': 'RTX PRO 5000', 'pro6000': 'RTX PRO 6000', 'gb10': 'NVIDIA GB10'}

PERFORMANCE = {
    'pro6000-tp2': {
        'engine': 'vLLM · B12X / DSpark K5',
        'prefill': 7799,
        'rounds': {1: 6, 2: 5, 4: 5, 8: 4},
        'source': 'ds4-flash-0731/v10/reports/performance-20261011-tp2-u965.md',
    },
    'pro6000-tp3': {
        'engine': 'vLLM · r27 / DSpark K5',
        'prefill': 10218,
        'source': 'ds4-flash-0731/v1/reports/performance-20261010.md',
        'samples': 'ds4-flash-0731/v1/experiments/baseline/decode.json',
    },
    'pro6000-tp4': {
        'engine': 'vLLM · PYNCCL / DSpark K5',
        'source': 'ds4-flash-0731/v5/README.md',
        'samples': 'ds4-flash-0731/v5/experiments/tp-scan/decode.json',
    },
    'pro5000-original': {
        'engine': 'vLLM · B12X / DSpark K7',
        'prefill': 10574,
        'source': 'ds41-flash-pro5000-tp8/performance-oneshot-off-tp8-20261013.md',
        'samples': 'ds41-flash-pro5000-tp8/bench-oneshot-off-ctx-20261013/samples.csv',
    },
    'pro5000-nvfp4': {
        'precision': 'NVFP4',
        'engine': 'vLLM · B12X / DSpark K7',
        'prefill': 10884,
        'source': 'ds41-flash-nvfp4-pro5000-tp8/reports/performance-oneshot-off-20261013.md',
        'samples': 'ds41-flash-nvfp4-pro5000-tp8/benchmarks/bench-nvfp4-oneshot-off-ctx-20261013/samples.csv',
    },
    'pro5000-1017': {
        'precision': 'FP8',
        'engine': 'vLLM · B12X / DSpark',
        'prefill': 9971,
        'source': 'ds41-flash-tp8/REPORT.md',
        'tpot_ms': {1: (5.51, 5.41), 8: (17.04, 16.60), 32: (34.53, 33.89)},
    },
    'vision-numa0': {
        'engine': 'vLLM · B12X / DSpark K3',
        'prefill': 8830,
        'source': 'ds4-vision-gpu01/README.md',
        'samples': 'ds4-vision-gpu01/results/quick-20261103/samples.csv',
    },
    'vision-gpu45': {
        'engine': 'vLLM · B12X / DSpark K3',
        'prefill': 8787,
        'source': 'ds4-vision-gpu45/README.md',
        'samples': 'ds4-vision-gpu45/results/quick-20261103/samples.csv',
    },
    'gb10': {
        'precision': 'NVFP4-Fast',
        'engine': 'NVIDIA NIM / vLLM 0.24.0 · MTP2',
        'prefill': 4880,
        'source': 'qwen36-gb10/REPORT.md',
        'samples': 'qwen36-gb10/results/run-20261118-seq16/samples.csv',
    },
}


def positive(value):
    return isinstance(value, (int, float)) and isfinite(value) and value > 0


def best_decode(report, metadata, evidence):
    groups = defaultdict(list)
    basis = '单请求 TPS'
    if metadata.get('samples'):
        path = evidence / metadata['samples']
        if path.suffix == '.csv':
            with path.open(encoding='utf-8', newline='') as source:
                rows = list(csv.DictReader(source))
            for row in rows:
                concurrency = int(row['concurrency'])
                if row['context_tokens'] != '0' or row['status'] != 'ok' or concurrency in report.get('flagged', []):
                    continue
                value = float(row['per_user_tps']) if row['per_user_tps'] else None
                if positive(value):
                    groups[concurrency].append(value)
        else:
            rows = json.loads(path.read_text(encoding='utf-8'))['results']
            for row in rows:
                if row.get('context_tokens') != 0 or any(row.get(key) for key in (
                    'num_errors', 'loop_detected', 'capacity_limited', 'underfilled', 'warmup_timed_out', 'failure_reason'
                )):
                    continue
                concurrency = row['concurrency']
                value = row.get('output_tps_per_user_avg')
                if concurrency not in report.get('flagged', []) and positive(value):
                    groups[concurrency].append(value)
    elif metadata.get('tpot_ms'):
        basis = '由 TPOT 推导 · 1000 / ms'
        for concurrency, timings in metadata['tpot_ms'].items():
            if concurrency not in report.get('flagged', []):
                groups[concurrency] = [1000 / timing for timing in timings if positive(timing)]
    else:
        basis = '合计 TPS ÷ 并发'
        for concurrency, values in report['values'].items():
            if concurrency in report.get('flagged', []):
                continue
            samples = values if isinstance(values, tuple) else (values,)
            groups[concurrency] = [value / concurrency for value in samples if positive(value)]
    candidates = [(median(values), concurrency, len(values)) for concurrency, values in groups.items() if values]
    if not candidates:
        return None
    speed, concurrency, rounds = max(candidates, key=lambda item: (item[0], -item[1]))
    return {'speed': speed, 'concurrency': concurrency,
            'rounds': metadata.get('rounds', {}).get(concurrency, rounds), 'basis': basis}


def hardware_reports(reports, family, count):
    return [report for report in reports if report['family'] == family and report['tp'] == count]
