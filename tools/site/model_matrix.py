"""Select source-backed C1 and C8 throughput for each model and precision."""
from statistics import median

from hardware import PERFORMANCE, positive

GPUS = {'gb10': 'GB10', 'pro5000': 'Pro5000', 'pro6000': 'Pro6000'}
REQUESTED_MODELS = ('Qwen3.6-35B-A3B', 'Qwen3.8-27B')
KNOWLEDGE_GROUP = 'knowledge-benchmarks'
TEST_ARCHIVE_GROUP = 'test-archive'
SCREENING = f'{KNOWLEDGE_GROUP}/model-screening.md'
KNOWLEDGE_MODELS = (
    {
        'model': 'DeepSeek-R1-0528', 'precision': 'NVFP4', 'tp': 8, 'source': SCREENING,
        'note': 'GPU 型号未注明 · 实际平均输出约 1.70K',
    },
    {
        'model': 'DeepSeek-V4-Flash', 'precision': '',
        'source': f'{KNOWLEDGE_GROUP}/deepseek-v4-flash.md',
        'note': '仅收录 C64 · v4 B12X，MTP 开启',
    },
    {
        'model': 'GLM-5', 'precision': 'NVFP4', 'tp': 8, 'source': SCREENING,
        'note': 'C8 88.32 tok/s · GPU 型号未注明',
    },
    {
        'model': 'Kimi-K2.5', 'precision': 'NVFP4', 'tp': 8, 'source': f'{KNOWLEDGE_GROUP}/kimi-k2.5.md',
        'note': 'C8 195.30 tok/s · GPU 型号未注明',
    },
    {
        'model': 'MiMo-V2.5', 'precision': 'NVFP4',
        'source': f'{KNOWLEDGE_GROUP}/mimo-v2.5.md',
        'note': '32K 输出重复 · 缺 C1 / C8 吞吐',
    },
    {
        'model': 'MiniMax-M2.5', 'precision': 'NVFP4', 'tp': 2, 'source': SCREENING,
        'note': 'C8 230.80 tok/s · GPU 型号未注明',
    },
    {
        'model': 'Qwen3-8B', 'precision': '',
        'source': f'{KNOWLEDGE_GROUP}/qwen3-8b.md',
        'note': '有单卡和多卡实测 · GPU 型号未注明',
    },
    {
        'model': 'Qwen3-32B', 'precision': '',
        'source': f'{KNOWLEDGE_GROUP}/qwen3-32b.md',
        'note': '已收录 C32 · GPU 型号未注明',
    },
    {
        'model': 'Qwen3.5-397B-A17B', 'precision': 'NVFP4', 'tp': 4, 'source': SCREENING,
        'note': 'C8 300.50 tok/s · GPU 型号未注明',
    },
)
TEST_ARCHIVE_MODELS = (
    {
        'model': 'Gemma 4 31B', 'precision': '',
        'source': f'{TEST_ARCHIVE_GROUP}/gemma-4-31b.md',
        'note': '并发测试 · GPU 型号未注明',
    },
    {
        'model': 'MiniMax-M2.5', 'precision': 'FP8',
        'source': f'{TEST_ARCHIVE_GROUP}/minimax-m2.5.md',
        'note': 'FP8 来自 v3 启动日志 · GPU 型号未注明',
    },
    {
        'model': 'MiniMax-M2.7', 'precision': 'FP8',
        'source': f'{TEST_ARCHIVE_GROUP}/minimax-m2.7.md',
        'note': 'FP8 来自 PP/TP 对照 · GPU 型号未注明',
    },
    {
        'model': 'Qwen3.6-35B-A3B', 'precision': '',
        'source': f'{TEST_ARCHIVE_GROUP}/qwen3.6-35b.md',
        'note': '并发测试 · GPU 型号未注明',
    },
)
REPORT_ROUNDS = {'pro5000-original': 5, 'pro5000-nvfp4': 5}
ARCHIVE_RUNS = (
    {
        'report': 'pro6000-tp4',
        'source': 'ds4-flash-0731/v7/README.md',
        'variant': 'v7 · TP4 B12X · NUMA1 · util 0.96',
        'values': {1: 101.9, 8: 723.7},
        'rounds': 1,
    },
    {
        'report': 'pro5000-original',
        'source': 'ds41-flash-pro5000-tp8/performance-oneshot-ab-20261013.md',
        'variant': 'v6 · oneshot off · 独立 A/B 批次',
        'values': {1: 186.08, 8: 634.63},
        'rounds': 5,
    },
)


def matrix_rows(reports):
    runs = []
    indexed = {report['id']: report for report in reports}
    for report in reports:
        metadata = PERFORMANCE.get(report['id'], {})
        runs.append({
            **report,
            'precision': metadata.get('precision', ''),
            'source': metadata.get('source', report['docs'][0]),
            'rounds': metadata.get('rounds', {}),
        })
    for archived in ARCHIVE_RUNS:
        report = indexed[archived['report']]
        runs.append({
            **report,
            **archived,
            'precision': PERFORMANCE.get(report['id'], {}).get('precision', ''),
            'rounds': {concurrency: archived['rounds'] for concurrency in archived['values']},
        })
    grouped = {}
    for run in runs:
        row = grouped.setdefault((run['model'], run['precision']), {
            'model': run['model'], 'precision': run['precision'], 'sources': [], 'cells': {},
        })
        if run['source'] not in row['sources']:
            row['sources'].append(run['source'])
        for concurrency in (1, 8):
            if concurrency in run.get('flagged', []):
                continue
            value = run['values'].get(concurrency)
            samples = value if isinstance(value, tuple) else (value,)
            if not samples or not all(positive(sample) for sample in samples):
                continue
            candidate = {
                'tps': median(samples), 'tp': run['tp'], 'source': run['source'],
                'variant': run['variant'], 'date': run['date'],
                'rounds': run['rounds'].get(concurrency, REPORT_ROUNDS.get(run['id'], len(samples))),
            }
            key = (run['family'], concurrency)
            current = row['cells'].get(key)
            if current is None or (candidate['tps'], -candidate['tp']) > (current['tps'], -current['tp']):
                row['cells'][key] = candidate
    for entry in (*KNOWLEDGE_MODELS, *TEST_ARCHIVE_MODELS):
        row = grouped.setdefault((entry['model'], entry['precision']), {
            'model': entry['model'], 'precision': entry['precision'], 'sources': [], 'cells': {},
        })
        row['note'] = entry['note']
        if entry['source'] not in row['sources']:
            row['sources'].append(entry['source'])
    for model in REQUESTED_MODELS:
        if not any(name.casefold() == model.casefold() for name, _ in grouped):
            grouped[(model, '')] = {'model': model, 'precision': '', 'sources': [], 'cells': {}}
    return sorted(grouped.values(), key=lambda row: (row['model'].casefold(), row['precision'].casefold()))
