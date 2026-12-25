"""Render the static reports from the checked-in evidence and performance catalog."""
import posixpath
import re
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from html import escape as e
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import markdown
from bs4 import BeautifulSoup
from markdown.extensions.toc import slugify_unicode

from site_db import DATABASE, ROOT, TOOLS, load
from publish import publish_html
from hardware import best_decode, hardware_reports
from model_matrix import matrix_rows
from profile_page import profile_page

PUBLIC: Path
EVIDENCE: Path
GITHUB = 'https://gitlab.pintechs.com/cgllm/ai-inference-performance-site'


def page(title, content, prefix='', script=''):
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>{e(title)} · AI 推理性能实测</title>
<link rel="stylesheet" href="{prefix}assets/site.css">
{script}
</head>
<body>
<a class="skip" href="#main">跳到内容</a>
<header class="site-header"><div class="wrap header-inner">
<a href="{prefix}index.html" class="brand"><span class="brand-mark" aria-hidden="true">▦</span>AI 推理性能实测</a>
<nav aria-label="主导航"><a href="{prefix}index.html#hardware-matrix">硬件矩阵</a><a href="{prefix}model-matrix.html">模型性能矩阵</a><a href="{prefix}profiles.html">Profile</a><a href="{prefix}index.html#reports">实测报告</a><a href="{prefix}gallery.html">性能图集</a></nav>
</div></header>
<main class="wrap" id="main">{content}</main>
<footer><div class="wrap footer-inner"><span>AI 推理性能实测</span><a href="{GITHUB}">GitLab 源码 ↗</a></div></footer>
</body>
</html>
'''


def save(path, html):
    target = PUBLIC / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding='utf-8')


def number(value):
    if value is None:
        return '未测'
    if isinstance(value, tuple):
        return ' / '.join(number(sample) for sample in value)
    return f'{value:,}'


def archive_doc(path):
    return 'evidence/' + quote(path.removesuffix('.md') + '.html')


def file_link(path, prefix=''):
    return prefix + ('evidence/' + quote(path) if not path.endswith('.md') else archive_doc(path))


def image_tile(title, path, caption, prefix='', entry=None):
    href = prefix + 'evidence/' + quote(path) if entry is None else prefix + f'cards/{entry}.png'
    html = f'<a class="subtle-link" href="{prefix}cards/{entry}.html">HTML 版 ↗</a>' if entry else ''
    return f'''<figure class="image-tile"><a class="image-frame" href="{href}" aria-label="查看原图 · {e(title)}">
<img src="{href}" alt="{e(title)}" loading="lazy" decoding="async"></a>
<figcaption><strong>{e(title)}</strong><span>{e(caption)}</span>{html}</figcaption></figure>'''


def original_tiles(names, prefix=''):
    return ''.join(image_tile(*IMAGES[name], prefix) for name in names)


def fallback_tile(report, prefix=''):
    return image_tile(report['model'] + ' · ' + report['variant'], '', '基于实测数据生成', prefix, report['id'])


def home_card(report):
    values = report.get('values', {})
    metrics = ''.join(
        f'<div><dt>C{concurrency} 合计输出</dt><dd>{number(values[concurrency]) if values.get(concurrency) is not None else "暂无有效读数"}</dd></div>'
        for concurrency in (1, 8)
    )
    outputs = f'<dl class="metrics">{metrics}</dl><p class="units">单位 tok/s · C 表示请求并发</p>'
    if 'source' in report:
        model = e(report['model'])
        tp = report.get('tp', '')
        badge = f'<span class="badge">TP{tp}</span>' if tp else ''
        family = report['family']
        date = report.get('date')
        timestamp = f'<time datetime="{date}">{date}</time>' if date else '<span>日期未记录</span>'
        return f'''<article class="report-card" data-family="{family}" data-tp="{tp}" data-model="{model}">
<div class="card-meta">{badge}{timestamp}</div><div class="hardware">{e(FAMILIES[family])}</div><h3>{model}</h3><p class="variant">{e(report["precision"])}</p>
<p>{e(report["note"])}</p>{outputs}<a class="card-link" href="{archive_doc(report["source"])}"
aria-label="查看 {model} {e(report["precision"])} 实测报告">查看实测报告 →</a></article>'''
    report_id = report['id']
    return f'''<article class="report-card" data-family="{report['family']}" data-tp="{report['tp']}" data-model="{e(report['model'])}">
<div class="card-meta"><span class="badge">TP{report['tp']}</span><time datetime="{report['date']}">{report['date']}</time></div>
<div class="hardware"><span aria-hidden="true">▦</span> {e(report['hardware'])}</div>
<h3>{e(report['model'])}</h3><p class="variant">{e(report['variant'])}</p><p class="topology">{e(report['topology'])}</p>
{outputs}
<a class="card-link" href="reports/{report_id}.html" aria-label="查看 {e(report['hardware'])} · {e(report['model'])} · {e(report['variant'])} 实测报告">查看实测报告 <span aria-hidden="true">→</span></a></article>'''


def supplemental_hardware(family, count):
    return [entry for entry in SUPPLEMENTAL if family == entry['family']
            and count in entry.get('counts', (entry.get('tp'),))]


def render_hardware_matrix():
    headings = ''.join(f'<th scope="col">{count} 张</th>' for count in COUNTS)
    rows = []
    for family, label in HARDWARE_FAMILIES.items():
        cells = []
        for count in COUNTS:
            reports = hardware_reports(REPORTS, family, count) + supplemental_hardware(family, count)
            models = len({report['model'] for report in reports})
            status = f'{models} 个模型 · {len(reports)} 组实测' if reports else '缺失 · 暂无实测'
            chips = ''.join('<span></span>' for _ in range(count))
            cells.append(f'''<td><a class="hardware-cell{' measured' if reports else ''}" href="hardware/{family}-{count}.html"
aria-label="{count} × {e(label)}：{status}"><span class="gpu-chips" aria-hidden="true">{chips}</span>
<strong>{count} × {e(label.replace('RTX ', '').replace('NVIDIA ', ''))}</strong><span>{status}</span></a></td>''')
        rows.append(f'<tr><th scope="row">{e(label)}</th>{"".join(cells)}</tr>')
    return f'''<section id="hardware-matrix"><div class="section-heading"><div><h2>硬件矩阵</h2>
<p>按 GPU 型号和数量查看测过的模型。点击配置，比较单用户速度及原始报告。</p></div><span class="matrix-legend">蓝色为已有实测</span></div>
<div class="table-scroll matrix-scroll" tabindex="0" role="region" aria-label="硬件配置矩阵，可横向滚动"><table class="hardware-matrix">
<caption class="visually-hidden">GPU 型号与数量对应的模型实测入口</caption><thead><tr><th scope="col">GPU / 数量</th>{headings}</tr></thead>
<tbody>{"".join(rows)}</tbody></table></div><p class="matrix-note">缺失表示本站尚未收录该配置的数据。</p></section>'''


def render_hardware(family, count):
    reports = hardware_reports(REPORTS, family, count)
    extra = supplemental_hardware(family, count)
    title = f'{count} × {HARDWARE_FAMILIES[family]}'
    headings = ('模型名称', '精度', '推理引擎', 'prefill速度', 'decode速度', '并发数量', '数据来源', '日期')
    header = ''.join(f'<th scope="col">{name}</th>' for name in headings)
    missing = '<span class="missing-data">缺失</span>'
    rows = []
    for report in reports:
        metadata = PERFORMANCE[report['id']]
        selected = best_decode(report, metadata, EVIDENCE)
        precision = e(metadata['precision']) if metadata.get('precision') else missing
        engine = e(metadata['engine']) if metadata.get('engine') else missing
        prefill = f'<strong>{number(metadata["prefill"])}</strong><small>tok/s · 冷 Prefill / 32K / C1</small>' if metadata.get('prefill') else missing
        decode = (f'<strong>{selected["speed"]:,.2f}</strong><small>tok/s / 用户</small>'
                  f'<small>{e(selected["basis"])} · {selected["rounds"]} 轮'
                  f'{"中位数" if selected["rounds"] > 1 else ""}</small>') if selected else missing
        concurrency = str(selected['concurrency']) if selected else missing
        raw = f'<a href="../evidence/{quote(metadata["samples"])}">测量数据</a>' if metadata.get('samples') else ''
        rows.append(f'''<tr><th scope="row"><a href="../reports/{report["id"]}.html">{e(report["model"])}</a>
<small>{e(report["variant"])}</small><small>{e(report["topology"])}</small></th><td>{precision}</td><td>{engine}</td>
<td>{prefill}</td><td>{decode}</td><td class="concurrency-cell">{concurrency}</td>
<td class="source-cell"><a href="../{archive_doc(metadata["source"])}">阅读报告</a>{raw}</td>
<td><time datetime="{report["date"]}">{report["date"]}</time></td></tr>''')
    for entry in extra:
        href = '../' + archive_doc(entry['source'])
        rows.append(f'<tr><th scope="row"><a href="{href}">{e(entry["model"])}</a></th>'
                    f'<td>{e(entry["precision"]) or missing}</td><td colspan="4">{e(entry["note"])}</td>'
                    f'<td><a href="{href}">阅读报告</a></td><td>{missing}</td></tr>')
    if not rows:
        rows.append('<tr><td colspan="8" class="hardware-empty">缺失：尚未收录该硬件配置的模型性能实测。</td></tr>')
    content = f'''<p class="breadcrumbs"><a href="../index.html#hardware-matrix">返回硬件矩阵</a></p>
<section class="detail-hero"><h1>{e(title)}</h1><p>{len({report["model"] for report in reports + extra})} 个模型 · {len(reports + extra)} 组实测配置</p></section>
<section><div class="section-heading"><div><h2>模型性能表现</h2><p>每组模型配置仅展示单用户 Decode TPS 最高的有效并发档位。</p></div></div>
<div class="table-scroll" tabindex="0" role="region" aria-label="模型性能表，可横向滚动"><table class="hardware-performance"><caption class="visually-hidden">{e(title)} 模型性能表现</caption>
<thead><tr>{header}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<div class="performance-method"><h3>数据口径</h3><p>Decode 在同一配置的短提示（ctx=0）有效档位中按单用户 TPS 选最高值；同档多轮取中位数，剔除无效及容量受限档位。不同精度和部署配置分别列出。</p>
<p>优先使用原始记录的单请求 TPS；只有 TPOT 时按 1000 / TPOT(ms) 推导；只有合计吞吐时按合计 TPS ÷ 并发均摊。每行标明具体口径，单用户速度不含首 token 等待时间。</p>
<p>Prefill 独立展示同配置的 32K 冷输入速度（C1，输入 tokens / TTFT），不是所选 Decode 短提示的 Prefill。精度指模型权重精度；原文未明确记录时标注“缺失”，不以 KV Cache 精度代替。</p></div></section>'''
    save(f'hardware/{family}-{count}.html', page(title, content, '../'))


def render_model_matrix():
    models = matrix_rows(REPORTS, PERFORMANCE, ARCHIVED, SUPPLEMENTAL, SETTINGS['requested_models'], SETTINGS['report_rounds'])
    rows = []
    missing = '<span class="matrix-missing" aria-label="暂无实测数据">-</span>'
    vendors = {}
    for model in models:
        vendor = next(name for prefix, name in VENDORS.items() if model['model'].startswith(prefix))
        vendors.setdefault(vendor, {}).setdefault(model['model'], []).append(model)
    for vendor, names in sorted(vendors.items()):
        rows.append(f'<tbody><tr class="vendor"><th scope="rowgroup" colspan="{1 + len(MATRIX_GPUS)}">{e(vendor)}</th></tr>')
        for name, variants in names.items():
            cells = ''.join(matrix_cell(variants, family, gpu, missing) for family, gpu in MATRIX_GPUS.items())
            source = next((path for variant in variants for path in variant['sources']), None)
            heading = f'<a href="{archive_doc(source)}">{e(name)}</a>' if source else e(name)
            rows.append(f'<tr><th scope="row">{heading}</th>{cells}</tr>')
        rows.append('</tbody>')
    gpu_headings = ''.join(f'<th scope="col">{gpu}</th>' for gpu in MATRIX_GPUS.values())
    content = f'''<section class="detail-hero"><h1>模型性能矩阵</h1>
<p>{sum(map(len, vendors.values()))} 个模型按厂商分组 · {len(MATRIX_GPUS)} 类 GPU · 单位 tok/s</p></section>
<section><p>C1 和 C8 分别表示单请求和八并发的合计输出速度。数值旁标注权重格式，点击数值查看对应测试报告。</p>
<div class="table-scroll matrix-scroll" tabindex="0" role="region" aria-label="模型性能矩阵，可横向滚动">
<table class="model-performance"><caption class="visually-hidden">各厂商模型在不同 GPU 上的 C1 和 C8 实测吞吐</caption>
<thead><tr><th scope="col">模型</th>{gpu_headings}</tr></thead>{"".join(rows)}</table></div>
<p class="matrix-note">横线表示缺少有效读数。{e(SETTINGS['matrix_note'])}</p>
<div class="performance-method"><h3>数据口径与选取规则</h3>
<p>TP 表示张量并行度。同一批次多轮取中位数，然后按模型、权重精度和 GPU，为 C1 和 C8 分别选择最高有效值。权重格式以报告为准。</p>
<p>{e(SETTINGS['matrix_method'])}</p></div></section>'''
    save('model-matrix.html', page('模型性能矩阵', content))


def matrix_cell(variants, family, gpu, missing):
    blocks = []
    for model in variants:
        precision = model['precision'] or '精度未注明'
        if extra_precision := SETTINGS['precision_notes'].get(model['model']):
            precision += ' · ' + extra_precision
        if any((family, concurrency) in model['cells'] for concurrency in (1, 8)):
            metrics = []
            for concurrency in (1, 8):
                result = model['cells'].get((family, concurrency))
                if result is None:
                    metrics.append(f'<div>{missing}<small>C{concurrency}</small></div>')
                    continue
                href = archive_doc(result['source'])
                if not (EVIDENCE / result['source']).is_file():
                    raise FileNotFoundError(result['source'])
                basis = f'{result["rounds"]} 轮中位数' if result['rounds'] > 1 else '单轮'
                topology = f'TP{result["tp"]}' if result['tp'] else 'TP 未记录'
                label = f'{model["model"]} · {gpu} · C{concurrency} · {result["tps"]:.2f} TPS · {topology}'
                title = ' · '.join(filter(None, (result['variant'], basis, result['date'])))
                metrics.append(f'''<a class="matrix-result" href="{href}"
aria-label="{e(label)} · {e(precision)}，阅读测试报告" title="{e(title)}"><strong>{result["tps"]:,.2f}</strong> <span class="precision-chip">{e(precision)}</span>
<small>C{concurrency} · {topology}</small></a>''')
            blocks.append(f'<div class="matrix-metrics">{"".join(metrics)}</div>')
        elif source := model.get('supplemental_sources', {}).get(family):
            href = archive_doc(source)
            blocks.append(f'<a href="{href}">查看实测</a><small>{e(model["note"])}</small>')
    return f'<td class="matrix-measured">{"".join(blocks)}</td>' if blocks else f'<td>{missing}</td>'


def render_home():
    reports = sorted((*REPORTS, *SUPPLEMENTAL), key=lambda report: report.get('date', ''), reverse=True)
    gpu_options = ''.join(f'<option value="{key}">{e(label)}</option>' for key, label in FAMILIES.items())
    tp_options = ''.join(f'<option value="{tp}">TP{tp}</option>' for tp in sorted({r['tp'] for r in reports if 'tp' in r}))
    models = sorted({r['model'] for r in reports})
    model_options = ''.join(f'<option value="{e(model)}">{e(model)}</option>' for model in models)
    featured = original_tiles(SETTINGS['featured_images'])
    cards = ''.join(map(home_card, reports))
    content = f'''
<section class="hero"><div class="hero-body"><h1>AI 推理性能实测</h1>
<p>不同硬件和部署拓扑下的模型实测。按硬件、TP 或模型筛选，查看并发吞吐、上下文表现及部署配置。</p>
<div class="hero-links"><a class="button" href="#hardware-matrix">查看硬件矩阵</a><a class="button secondary" href="#reports">浏览实测报告</a></div></div>
<dl class="hero-summary"><div><dt>硬件平台</dt><dd>{len(FAMILIES)}</dd></div><div><dt>实测条目</dt><dd>{len(reports)}</dd></div><div><dt>实测模型</dt><dd>{len(models)}</dd></div></dl></section>
{render_hardware_matrix()}
<section id="reports"><div class="section-heading"><div><h2>实测报告</h2><p>输入长度、并发设置与测量口径见各份报告。</p></div></div>
<div class="filters" hidden><label>硬件 <select id="hardware"><option value="">全部硬件</option>{gpu_options}</select></label>
<label>并行 <select id="topology"><option value="">全部 TP</option>{tp_options}</select></label>
<label>模型 <select id="model"><option value="">全部模型</option>{model_options}</select></label><span aria-live="polite" id="result-count"></span></div>
<div class="report-grid">{cards}</div><p class="notice" id="empty" hidden>该组合暂无实测报告。可以调整筛选条件。</p></section>
<section id="charts"><div class="section-heading"><div><h2>性能图</h2><p>点击预览可打开全尺寸 PNG。</p></div><a class="subtle-link" href="gallery.html">全部图集 →</a></div><div class="gallery">{featured}</div></section>'''
    save('index.html', page('实测报告', content, script='<script defer src="assets/filter.js"></script>'))


def snapshot(report):
    values = report['values']
    rounds = max(len(v) if isinstance(v, tuple) else 1 for v in values.values())
    scale = max(max(v) if isinstance(v, tuple) else v for v in values.values() if v is not None)
    bars = []
    table = []
    flagged = set(report.get('flagged', []))
    for concurrency, value in values.items():
        samples = value if isinstance(value, tuple) else [value]
        lanes = []
        for idx, sample in enumerate(samples):
            if sample is None:
                label = '<span>未测</span>'
            else:
                mark = '（无效）' if concurrency in flagged else ''
                label = f'<span>{number(sample)}{mark}</span>'
            bar = '' if sample is None or concurrency in flagged else f'<i class="bar-fill round-{idx + 1}" style="width:{sample / scale * 100:.5f}%"></i>'
            lanes.append(f'<div class="bar-lane"><div class="bar-track">{bar}</div>{label}</div>')
        bars.append(f'<li><strong>C{concurrency}</strong><div>{"".join(lanes)}</div></li>')
        result = '无效 · ' + number(value) if concurrency in flagged else number(value)
        table.append(f'<tr><th scope="row">C{concurrency}</th><td>{result}</td></tr>')
    legend = '<p class="chart-legend"><span>■ 第 1 轮</span><span>■ 第 2 轮</span></p>' if rounds > 1 else ''
    kv = (f'<p class="kv-note">服务上报逻辑 KV 容量 <strong>{report["kv"]:,} tokens</strong></p>' if report['kv'] else '')
    chart = f'''<div><h3>短提示 Decode 吞吐</h3><p class="muted">合计输出 tok/s · 条长从零起算</p>
{legend}<ul class="bars">{''.join(bars)}</ul>{kv}</div>'''
    table_html = f'<div class="table-scroll"><table><thead><tr><th>并发</th><th>合计输出 (tok/s)</th></tr></thead><tbody>{"".join(table)}</tbody></table></div>'
    return chart, table_html


def render_report(report):
    chart, table = snapshot(report)
    links = ''.join(f'<li><a href="{file_link(path, "../")}">{e(markdown_title(EVIDENCE / path))}</a></li>' for path in report['docs'])
    configs = ''.join(f'<li><a href="{file_link(path, "../")}">{e("/".join(Path(path).parts[1:]))}</a></li>' for path in report['configs'])
    config_display = f'<ul class="doc-list">{configs}</ul>' if configs else '<p>服务参数、镜像、量化和调度设置见下方报告中的配置章节。</p>'
    figures = original_tiles(report['images'], '../') if report['images'] else fallback_tile(report, '../')
    primary = file_link(report['docs'][0], '../')
    content = f'''
<p class="breadcrumbs"><a href="../index.html#reports">← 实测报告</a></p>
<section class="detail-hero"><div class="card-meta"><span class="badge">TP{report['tp']}</span><time datetime="{report['date']}">{report['date']}</time></div>
<h1>{e(report['model'])}</h1><p class="detail-hardware">{e(report['hardware'])} · {e(report['topology'])}</p><p>{e(report['variant'])}</p>
<a class="button" href="{primary}">阅读完整实测报告 →</a></section>
<section class="panel"><div class="section-heading"><div><h2>实测数据</h2><p>{e(report['note'])}</p></div></div><div class="snapshot">{chart}{table}</div></section>
<section class="panel"><div class="section-heading"><h2>部署配置与测试记录</h2></div>
<div class="snapshot"><div><h3>报告和测试口径</h3><ul class="doc-list">{links}</ul></div><div><h3>配置快照</h3>{config_display}</div></div></section>
<section><div class="section-heading"><h2>性能图</h2></div><div class="gallery">{figures}</div></section>'''
    save(f'reports/{report["id"]}.html', page(report['model'] + ' · ' + report['variant'], content, '../'))


def render_card(report):
    chart, _ = snapshot(report)
    save(f'cards/{report["id"]}.html', f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(report['model'])} · 性能图</title><link rel="stylesheet" href="../assets/site.css"></head>
<body class="poster-body"><main class="poster" id="poster">
<p class="eyebrow">AI 推理性能实测 · {report['date']}</p><h1>{e(report['model'])}</h1>
<p class="detail-hardware">{e(report['hardware'])} · {e(report['topology'])}</p><p>{e(report['variant'])}</p>
<div class="poster-chart">{chart}</div><p class="poster-note">{e(report['note'])}</p>
</main></body></html>''')


def markdown_title(path):
    first = path.read_text(encoding='utf-8').splitlines()[0]
    return first.removeprefix('# ').strip() if first.startswith('# ') else path.stem


def render_source(path):
    rel = path.relative_to(PUBLIC)
    prefix = '../' * (len(rel.parts) - 1)
    md = markdown.Markdown(extensions=['tables', 'fenced_code', 'toc', 'sane_lists'],
                           extension_configs={'toc': {'slugify': slugify_unicode}})
    md.preprocessors.deregister('html_block')
    md.inlinePatterns.deregister('html')
    source = path.read_text(encoding='utf-8')
    # Some snapshots use GitHub's single-tilde approximation (e.g. ~242K).
    soup = BeautifulSoup(md.convert(source), 'html.parser')
    for paragraph in soup.find_all('p', string=True):
        anchor = re.fullmatch(r'<a id="([\w-]+)"></a>', paragraph.string)
        if anchor:
            paragraph.replace_with(soup.new_tag('span', id=anchor.group(1)))
    for tag in soup.find_all(['a', 'img']):
        attr = 'href' if tag.name == 'a' else 'src'
        url = tag.get(attr, '')
        parsed = urlsplit(url)
        if (tag.name == 'a' and parsed.scheme in ('http', 'https')
                and parsed.hostname and not parsed.hostname.endswith('.invalid')
                and parsed.hostname not in {'localhost', '127.0.0.1'}):
            continue
        if url.startswith('#') and tag.name == 'a':
            continue
        if not parsed.scheme and not parsed.netloc and parsed.path and not parsed.path.startswith('/'):
            normalized = posixpath.normpath(posixpath.join(rel.parent.as_posix(), unquote(parsed.path)))
            if normalized.startswith('evidence/') and (PUBLIC / normalized).is_file():
                link = unquote(parsed.path)
                if link.endswith('.md'):
                    link = link.removesuffix('.md') + '.html'
                tag[attr] = quote(link) + ('#' + quote(unquote(parsed.fragment)) if parsed.fragment else '')
                if tag.name == 'img':
                    tag['loading'] = 'lazy'
                continue
        replacement = soup.new_tag('span', attrs={'class': 'unavailable', 'title': '该附件未收录于静态站'})
        replacement.string = tag.get('alt', '') if tag.name == 'img' else tag.get_text(' ', strip=True)
        tag.replace_with(replacement)
    for table in soup.find_all('table'):
        table.wrap(soup.new_tag('div', attrs={'class': 'table-scroll', 'tabindex': '0', 'aria-label': '可横向滚动的实测表格'}))
    if soup.h1:
        soup.h1.extract()
    toc_tokens = md.toc_tokens
    toc = ''.join(f'<li><a href="#{quote(token["id"])}">{e(token["name"])}</a></li>' for token in toc_tokens if token['level'] == 2)
    if not toc and toc_tokens:
        toc = ''.join(f'<li><a href="#{quote(token["id"])}">{e(token["name"])}</a></li>' for token in toc_tokens[0]['children'] if token['level'] == 2)
    toc_html = f'<details class="doc-toc"><summary>报告目录</summary><ul>{toc}</ul></details>' if toc else ''
    title = markdown_title(path)
    attribution_text = SETTINGS['attributions'].get(rel.parts[1])
    attribution = f'<p>{e(attribution_text)}</p>' if attribution_text else ''
    content = f'''<p class="breadcrumbs"><a href="{prefix}index.html#reports">← 实测报告</a></p>
<article class="document"><h1>{e(title)}</h1>{attribution}{toc_html}{soup}</article>'''
    save(rel.with_suffix('.html'), page(title, content, prefix))


def render():
    for family in HARDWARE_FAMILIES:
        for count in COUNTS:
            render_hardware(family, count)
    for report in REPORTS:
        for path in report['docs'] + report['configs']:
            if not (EVIDENCE / path).is_file():
                raise FileNotFoundError(path)
        if not report['images']:
            render_card(report)
        render_report(report)
    for _, path, _ in IMAGES.values():
        if not (EVIDENCE / path).is_file():
            raise FileNotFoundError(path)
    sources = sorted(EVIDENCE.rglob('*.md'))
    for path in sources:
        render_source(path)
    render_home()
    render_model_matrix()
    save("profiles.html", page("Profile", profile_page(ROOT / "profiles/profiles.json")))
    gallery = original_tiles(IMAGES) + ''.join(fallback_tile(report) for report in REPORTS if not report['images'])
    save('gallery.html', page('性能图集', f'<div class="section-heading gallery-heading"><div><h1>性能图集</h1><p>原始性能 PNG 与按实测数据生成的 HTML 图。图中配置和测试条件以各自标注为准。</p></div><a class="subtle-link" href="index.html#reports">实测报告 →</a></div><div class="gallery">{gallery}</div>'))
    print(f'Built {len(REPORTS)} reports and {len(sources)} source documents')


if __name__ == '__main__':
    with TemporaryDirectory() as temporary:
        PUBLIC = Path(temporary) / 'stage'
        EVIDENCE = PUBLIC / 'evidence'
        with sqlite3.connect(DATABASE.as_uri() + '?mode=ro', uri=True) as db:
            db.execute('BEGIN')
            REPORTS, SUPPLEMENTAL, PERFORMANCE, IMAGES, ARCHIVED, SETTINGS = load(db, PUBLIC)
        COUNTS = SETTINGS['counts']
        HARDWARE_FAMILIES = FAMILIES = SETTINGS['families']
        MATRIX_GPUS = SETTINGS['gpus']
        VENDORS = SETTINGS['vendors']
        shutil.copytree(TOOLS / 'assets', PUBLIC / 'assets')
        render()
        publish_html(PUBLIC, ROOT / 'site/public')
