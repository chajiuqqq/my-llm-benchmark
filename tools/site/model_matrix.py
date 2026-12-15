"""Select source-backed C1 and C8 throughput for each model and precision."""
from statistics import median

from hardware import positive

def matrix_rows(reports, performance, archived_runs, supplemental, requested_models, report_rounds):
    runs = []
    indexed = {report['id']: report for report in reports}
    for report in reports:
        metadata = performance.get(report['id'], {})
        runs.append({
            **report,
            'precision': metadata.get('precision', ''),
            'source': metadata.get('source', report['docs'][0]),
            'rounds': metadata.get('rounds', {}),
        })
    for archived in archived_runs:
        report = indexed[archived['report']]
        runs.append({
            **report,
            **archived,
            'precision': performance.get(report['id'], {}).get('precision', ''),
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
                'rounds': run['rounds'].get(concurrency, report_rounds.get(run['id'], len(samples))),
            }
            key = (run['family'], concurrency)
            current = row['cells'].get(key)
            if current is None or (candidate['tps'], -candidate['tp']) > (current['tps'], -current['tp']):
                row['cells'][key] = candidate
    for entry in supplemental:
        row = grouped.setdefault((entry['model'], entry['precision']), {
            'model': entry['model'], 'precision': entry['precision'], 'sources': [], 'cells': {},
        })
        row['note'] = '；'.join(filter(None, (row.get('note'), entry['note'])))
        if not entry.get('values'):
            row.setdefault('supplemental_sources', {})[entry['family']] = entry['source']
        for concurrency, tps in entry.get('values', {}).items():
            key = (entry['family'], concurrency)
            if key in row['cells'] and row['cells'][key]['tps'] >= tps:
                continue
            row['cells'][key] = {
                'tps': tps, 'tp': entry.get('matrix_tp', entry.get('tp')),
                'source': entry['source'], 'variant': entry['note'], 'date': entry.get('date', ''), 'rounds': entry.get('rounds', {}).get(concurrency, 1),
            }
        if entry['source'] not in row['sources']:
            row['sources'].append(entry['source'])
    for model in requested_models:
        if not any(name.casefold() == model.casefold() for name, _ in grouped):
            grouped[(model, '')] = {'model': model, 'precision': '', 'sources': [], 'cells': {}}
    return sorted(grouped.values(), key=lambda row: (row['model'].casefold(), row['precision'].casefold()))
