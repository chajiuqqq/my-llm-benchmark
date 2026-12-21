"""Build the Station summary from existing deployment pairs and result CSVs."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import re
import csv
import json

out = Path(__file__).resolve().parent
root = out.parents[1]
logs = root / 'logging'
a = logs / 'deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300'
b = logs / 'gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1'
tp6 = logs / 'pro6000-deepseek-v4.1-flash-vllm-tp6-pp1'
tp8 = logs / 'pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1'
tp2 = logs / 'pro6000-deepseek-v4-flash-vllm-tp2-pp1'
sources = {}
runs = {}

def check(path, name='deployment'):
    assert (path / (name+'.md')).read_text().strip()
    assert json.loads((path / (name+'.json')).read_text())
    return str((path / (name+'.md')).relative_to(root))

def collect(key, path, folder='results', suffix=''):
    deployment = check(path, 'deployment'+suffix)
    source = path / folder / 'samples.csv'
    sources[key] = [deployment, str(source.relative_to(root))]
    runs[key] = csv_grid(source)
    return runs[key]

def csv_grid(source):
    groups = defaultdict(list)
    with source.open() as f:
        for r in csv.DictReader(f):
            groups[r['label'],int(r['concurrency'])].append(r)
    grid = {}
    for (ctx,c), rows in groups.items():
        def mid(field):
            if any(not r[field] for r in rows): return None
            return round(median(float(r[field]) for r in rows),2)
        flags = sorted({r['status'] for r in rows} - {'ok'})
        grid.setdefault(ctx,{})[c] = dict(context=int(rows[0]['context_tokens']),total=mid('aggregate_tps'),user=mid('per_user_tps'),
            rounds=len(rows),flags=flags,valid=sum(r['status']=='ok' for r in rows))
    return grid

collect('A0',a/'full-20261205')
for n in [2,4,6]:
    collect('A'+str(n),a/'dspark-20261207',f'results-mtp{n}')
for mode in ['perf','peak']:
    collect('A3-'+mode,a/'dspark3-20261214','results-'+mode,'-'+mode)
    collect('B0-'+mode,b/'baseline-20261214','results-'+mode,'-'+mode)
for day, widths in [('dspark-20261214',[1,2,3]),('dspark-scan-20261215',[2,3,4,6])]:
    for n in widths:
        collect(f'B{n}-{day[-2:]}',b/day,f'results-mtp{n}',f'-mtp{n}')
collect('B64',b/'dspark-scan-20261215','results-peak-mtp3','-peak-mtp3')
for ctx in ['0','1k','4k','8k','32k']:
    collect('B256-'+ctx,b/'ctx-scan-20261215','results-peak-3-ctx'+ctx,'-peak-ctx'+ctx)
collect('gb300-peak',logs/'gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261208')
for gpu,day in [('gb300','08'),('pro6000','07-gpu2-mtp3-nopc'),('gb10','06')]:
    collect(gpu,logs/(gpu+'-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1')/('full-202612'+day))
for gpu, suffix in [('gb10',''), ('pro6000','-gpu2-mtp3-nopc')]:
    collect(gpu+'-peak',logs/(gpu+'-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1')/('peak-20261207'+suffix))
sources['TP8']=[check(tp8/'evidence/oneshot-off'),str(tp8.relative_to(root)/'reports/performance-oneshot-off-20261013.md')]
sources['TP2']=[check(tp2/'v10'),str(tp2.relative_to(root)/'v10/README.md')]
for key,values in [('TP8',[203.04,644.93]),('TP2',[182.1,270.6,396.1,598.3])]:
    report=(root/sources[key][1]).read_text()
    assert all(str(v) in report for v in values)
# Keep earlier reports' valid-sample convention for the two legacy JSON datasets.
def legacy_grid(key, files):
    cells = defaultdict(list)
    for path in sorted(files):
        for row in json.loads(path.read_text()).get('results', []):
            cells[row['context_tokens'], row['concurrency']].append(row)
    grid = runs[key] = {}
    for (ctx,c), rows in sorted(cells.items()):
        valid = [r for r in rows if not any(r.get(flag) for flag in
                 ['failure_reason','capacity_limited','underfilled','warmup_timed_out'])]
        if not valid:
            continue
        def mid(field):
            return round(median(r[field] for r in valid),2)
        label = str(ctx//1024)+'k' if ctx else '0'
        grid.setdefault(label,{})[c] = dict(context=ctx,total=mid('aggregate_tps'),
            user=mid('output_tps_per_user_avg'), rounds=len(rows),valid=len(valid),flags=[])
    return grid

pair = tp2/'v10/experiments'
legacy_grid('TP2', [pair/'standard/decode.json', *pair.glob('standard/reruns/*.json'),
                    *pair.glob('context/cells*/*.json')])
legacy_grid('TP8', tp8.glob('benchmarks/bench-nvfp4-oneshot-off-ctx-20261013/decode*.json'))
collect('TP6',tp6/'peak-20261204')
assert 'quantization=deepseek_v41_fp8' in (tp6/'peak-20261204/server.log').read_text()
assert [round(runs['TP2']['0'][n]['total'],1) for n in (1,2,4,8)] == [182.1,270.6,396.1,598.3]
assert [runs['TP8']['0'][n]['total'] for n in (1,8)] == [203.04,644.93]
threshold = 20
sla = {}
speed_limit = {}
for model,keys in [('gb300',['gb300','gb300-peak']),('B256-0',['B256-4k','B256-32k']),('A0',['A0'])]:
    sla[model] = {ctx:max((c for k in keys for c,v in runs[k].get(ctx,{}).items()
                           if not v['flags'] and v['user'] is not None and v['user'] >= threshold),default=None)
                  for ctx in ['4k','32k']}
    speed_limit[model] = {ctx:max((c for k in keys for c,v in runs[k].get(ctx,{}).items()
                                   if v['user'] is not None and v['user'] >= threshold),default=None)
                          for ctx in ['4k','32k']}
data=dict(speedLimit=speed_limit,sla=sla,threshold=threshold,theme='minimal',title='DGX Station 单机推理实测',date='2026.12.15',runs=runs,sources=sources,
          tp8=[203.04,644.93],tp2=[182.1,270.6,396.1,598.3])
# External GB300 runs are only used in comparison rows.
catid = root/'reference/catid-deepseek-v4-flash-0731-gb300-2026-08-20/data/throughput.csv'
jm = root/'reference/J-M-Recipes-deepseek-v4.1-flash-gb300-vllm-uva-dspark-2026-10-29/results/2026-10-06-lib-t2t3-v21/t3-perf-matrix.json'
with catid.open() as stream:
    rows = list(csv.DictReader(stream))
community = {}
for mode in ('autoregressive','dspark'):
    totals = {int(x['concurrency']):float(x['aggregate_tps']) for x in rows
              if x['mode']==mode and x['thinking']=='low' and x['context_tokens']=='8192'
              and x['max_tokens']=='1024' and x['errors']=='0' and x['capacity_limited_flag']=='False'}
    community[mode] = [totals[c] for c in (1,2,4)]
matrix = json.loads(jm.read_text())
assert matrix['metadata']['duration_per_test']==30
totals = {x['concurrency']:x['aggregate_tps'] for x in matrix['results']
          if x['context_tokens']==0 and x['benchmark_mode']=='duration' and not x['failure_reason']}
community['v21'] = [totals[c] for c in (1,8,24)]
data['community'] = community
def memory(key):
    deploy = root/sources[key][0]
    folder = deploy.parent
    if key=='A2':
        doc = json.loads(deploy.with_suffix('.json').read_text())
        params = doc['serve_params_common']
        config = next(c for c in doc['speculative_decoding']['configs'] if c['num_speculative_tokens']==2)
        assert config['result_dir']=='results-mtp2' and params['engram_config']['cpu_offload']
        total,used = [int(n)/1024 for n in re.search(
            r'DSpark=2 服务就绪后.*?NVIDIA GB300, (\d+) MiB, (\d+) MiB',
            (folder/'gpu-memory.log').read_text(), re.S).groups()]
        budget = float(config['available_kv_cache'].split()[0])
        assert 0 < budget < used < total
        return dict(used=used,tokens=config['kv_cache_tokens'],kvDtype=params['kv_cache_dtype'],
                    parts=[used-budget,budget,total-used],host=None,uva=params['cpu_offload_gb'])
    server = (folder/('server.log' if key=='gb300' else 'evidence/server.log')).read_text()
    gpu = (folder/'gpu-memory.log').read_text()
    total,used = [int(n)/1024 for n in re.search(
        r'服务就绪后.*?NVIDIA GB300, (\d+) MiB, (\d+) MiB', gpu, re.S).groups()]
    model = float(re.search(r'Model loading took ([\d.]+) GiB',server)[1])
    budget = float(re.search(r'Available KV cache memory: ([\d.]+) GiB',server)[1])
    tokens = int(re.search(r'GPU KV cache size: ([\d,]+) tokens',server)[1].replace(',',''))
    assert int(re.search(r'"kv_cache_tokens":\s*(\d+)',deploy.with_suffix('.json').read_text())[1]) == tokens
    host = sum(map(float,re.findall(r'Engram table offloaded .*?, ([\d.]+) GiB per rank',server)))
    assert 0 < model+budget < used < total
    if key in ('A0','A3-peak'):
        assert host==97.28 and '140' in deploy.read_text()
    dtype = re.search(r'"kv_cache_dtype":\s*"([^"]+)"',deploy.with_suffix('.json').read_text())[1]
    assert dtype in deploy.read_text()
    return dict(used=used,tokens=tokens,kvDtype=dtype,parts=[model,budget,used-model-budget,total-used],
                host=host,uva=140 if key in ('A0','A3-peak') else 0)
data['spec'] = dict(hbm=252,ram=496,source='https://docs.nvidia.com/dgx/dgx-station-development-guide/overview.html')
data['memory'] = {k:memory(k) for k in ('gb300','B256-0','A0','A2','A3-peak')}
# Each column uses the highest tested target meeting the per-user threshold.
def jm_cells(ctx):
    return {x['concurrency']:dict(user=x['output_tps_per_user_avg'],flags=[])
       for x in matrix['results'] if x['context_tokens']==ctx and not x['failure_reason']
       and not any(x.get(k) for k in ('capacity_limited','underfilled','warmup_timed_out'))}

def levels(cells):
    if not cells:
        return ['—']*3
    result = []
    for limit in (20,50,100):
        c = max((c for c,v in cells.items() if (v['user'] or 0)>=limit),default=0)
        result.append(str(c)+('†' if cells[c]['flags'] else '') if c else '0')
    return result

data['capacityContexts'] = dict(q='4k', b='4k', a='32k')

def capacity_rows(extra=None):
    extra = extra or {}
    def row(name,short,long=None,model='q'):
        return [name,*levels(short.get('0')),*levels((long or short).get(data['capacityContexts'][model]))]
    def ds41(name,short,long=None):
        return row(name,short,long,'a')
    return dict(q=[row(name,runs[k+'-peak'],runs[k]) for name,k in [
                    ('GB300','gb300'),('Polaris · PRO 6000','pro6000'),('Spark GB10','gb10')]],
                b=[row('GB300 · MTP 3',runs['B256-0'],runs['B256-4k'],'b'),
                   row('Polaris · 2 × PRO 6000',runs['TP2'],model='b')],
                a=[ds41('GB300 · MTP 2',runs['A2']),ds41('GB300 · MTP 3',runs['A3-peak']),
                   ds41('GB300 · 关闭 MTP',runs['A0']),ds41('社区 J-M-Recipes · v21',{'0':jm_cells(0),'32k':jm_cells(32768)}),
                   *([ds41('Polaris · 4 × PRO 6000 ‡',extra['TP4peak'],extra['TP4'])] if extra else []),
                   ds41('Polaris · 6 × PRO 6000'+(' ‡' if extra else ''),runs['TP6'],extra.get('TP6')),
                   ds41('Polaris · 8 × PRO 5000',runs['TP8'])])
data['capacityRows'] = capacity_rows()
(out/'card.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
lines=['# DGX Station 测量明细','', '每格为整机 / 单路 tok/s，取各轮中位数。† 表示至少一轮未通过检查，仅留作诊断。空档用 — 表示。C 为目标并发。','',
       'A 表示 DeepSeek-V4.1-Flash，B 表示 DeepSeek-V4-Flash-0731。数字通常为 MTP 长度，0 表示关闭。B64 和 B256 分别代表 MTP=3 的 64、256 槽阶梯。B 后缀 14、15 表示 12 月的测试日期。gb300、pro6000、gb10 是 Qwen3.6，gb300-peak 为三轮并发阶梯。']
for name,grid in runs.items():
    deployment,source=sources[name]
    if name == 'TP2':
        lines.append('\nTP2 和 TP8 两组旧版 JSON按原报告取通过检查的样本中位数，分母包含剔除的样本。')
    lines.extend(['',f'## {name}','','[部署](../../'+deployment+') · [样本](../../'+source+')','',
                  '| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |','|---|---:|---:|---:|---|'])
    for ctx,cells in grid.items():
        for c,v in cells.items():
            status=', '.join(v['flags']) or 'ok'
            tag=' †' if v['flags'] else ''
            pair = " / ".join("—" if v[k] is None else format(v[k],".2f") for k in ("total","user"))
            lines.append(f"| {ctx.upper()} | {c} | {pair}{tag} | {v['valid']} / {v['rounds']} | {status} |")
(out/'measurements.md').write_text('\n'.join(lines)+'\n')

# The old TP4 draft has no deployment pair. Keep it out of the site dataset.
legacy = root / 'reports/gb300-vs-pro6000-tp4-20261207/card-data.json'
draft = json.loads(legacy.read_text())
tp4 = next(row for row in draft['configs'] if row['devices'] == 4)
assert draft['warning'] and tp4['decode'][draft['levels'].index(24)]['state'] == 'untested'
# The full TP6 deployment pair predates execution. Isolate the provisional rows.
full = tp6/'full-20261204'
check(full)
log = (full/'server.log').read_text()
assert all(x in log for x in ['tensor_parallel_size=6','pipeline_parallel_size=1','quantization=deepseek_v41_fp8'])
full_grid = csv_grid(full/'results/samples.csv')
draft_grid = csv_grid(logs/'pro6000-deepseek-v4.1-flash-vllm-tp4-pp1/full/samples.csv')
assert [draft_grid['0'][c]['total'] for c in (1,8)] == [209.04,620.54]
tp4_peak = csv_grid(logs/'pro6000-deepseek-v4.1-flash-vllm-tp4-pp1/peak/samples.csv')
preview = dict(data, capacityRows=capacity_rows(dict(TP4peak=tp4_peak,TP4=draft_grid,TP6=full_grid)), previewGrids={'TP4':draft_grid,'TP6':full_grid},
               tp6Source=str(full.relative_to(root)),tp6Note='部署文件仍记未执行，五轮数据仅供核查。', previewTP4=[tp4['decode'][draft['levels'].index(c)]['value'] for c in (1,8)],
               previewSource=str(legacy.relative_to(root)), warning=draft['warning'])
(out/'preview.json').write_text(json.dumps(preview,ensure_ascii=False,indent=2)+'\n')
