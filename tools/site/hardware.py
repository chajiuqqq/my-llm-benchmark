"""Source-backed metadata and single-user performance for the hardware matrix."""
import csv
import json
from collections import defaultdict
from math import isfinite
from statistics import median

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
