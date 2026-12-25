"""Build the public deployment profile catalog from standard JSON."""
import json
import shlex
from html import escape
from urllib.parse import urlsplit


def node_config(node, label):
    lines = [node['command']]
    for key, value in node['args'].items():
        if value is not False:
            if key == '--master-addr':
                value = '<主节点地址>'
            lines.append(key if value is True else f'{key} {shlex.quote(str(value))}')
    env = dict(node['envs'])
    if 'VLLM_HOST_IP' in env:
        env['VLLM_HOST_IP'] = '<本机地址>'
    command = ' \\\n  '.join(lines)
    variables = '\n'.join(f'{key}={value}' for key, value in env.items())
    return f'<h4>{label} · 启动命令</h4><pre>{escape(command)}</pre><h4>环境变量</h4><pre>{escape(variables)}</pre>'


def profile_card(p):
    nodes = node_config(p, '主节点' if p.get('worker') else '单机')
    if p.get('worker'):
        nodes += node_config(p['worker'], '工作节点')
    metrics = [('上下文上限', p['max_context_length']), ('最大并发', p['max_concurrency']),
               ('KV 缓存 · tokens', p['kv_cache_tokens']), ('单卡容量 · GB', p['total_vram_gb']),
               ('显存估值 · GB', p['vram_gb']), ('内存 · GB', p['memory_gb'])]
    stats = ''.join(f'<div><dt>{name}</dt><dd>{value:,}</dd></div>' for name, value in metrics)
    return f'''<article>
    <small>{escape(p['engine_version'])}</small>
    <h3>{escape(p['hardware_name'])} × {p['gpu_count']:,}</h3>
    <code>{escape(p['profile_name'])}</code>
    <dl>{stats}</dl>
    <p>{escape(p['description'])}</p>
    <details><summary>镜像与启动参数</summary>
    <pre>{escape(p['image'])}\n{escape(p['image_id'])}</pre>{nodes}</details></article>'''


def model_section(m):
    links = ' · '.join(f'<a href="{escape(url)}">{label} ↗</a>'
                       for label, url in [('Hugging Face', m['hf_url']), ('ModelScope', m['modelscope_url'])]
                       if urlsplit(url).scheme == 'https')
    cards = ''.join(map(profile_card, m['profiles']))
    return f'''<section><small>{escape(m['vendor'])} · {escape(m['precision'].upper())}</small>
    <h2>{escape(m['model_id'])}</h2>{links}
    <p>{escape(m['description'])}</p>
    <p>{escape(m['architecture'])} · 总参数 {m['parameters_b']:,}B · 激活 {m['active_parameters_b']:,}B
    · 权重 {m['model_size_gb']:,} GB · 上下文 {m['max_context_length']:,} tokens<br>
    输入 {escape(' / '.join(m['input_types']))} → 输出 {escape(' / '.join(m['output_types']))}</p>
    <div class="configs">{cards}</div></section>'''


def profile_page(path):
    models = json.loads(path.read_text(encoding='utf-8'))
    count = sum(len(m['profiles']) for m in models)
    return f'''<style>
    nav a[href="profiles.html"], .profiles small, .profiles summary {{ color:var(--blue); font-weight:700 }}
    .profiles {{ overflow-wrap:anywhere; padding-block:2rem }}
    .profiles section {{ border-top:1px solid var(--line); margin-top:2rem; padding-top:1.5rem }}
    .profiles h2,.profiles h3 {{ margin:.25rem 0 }}
    .configs {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr)); gap:1rem; align-items:start }}
    .configs article {{ background:white; border:1px solid var(--line); border-radius:16px; padding:1.25rem; box-shadow:var(--shadow); min-width:0 }}
    .configs dl {{ display:grid; grid-template-columns:1fr 1fr; gap:1rem; padding:1rem; background:var(--wash); border-radius:10px }}
    .configs dt,.configs code {{ font-size:.83rem; color:var(--muted) }}
    .configs dd {{ margin:0; font-size:1.15rem; font-weight:700; font-variant-numeric:tabular-nums }}
    .configs pre {{ white-space:pre-wrap; overflow-wrap:anywhere; padding:.8rem; background:var(--ink); color:white; border-radius:8px }}
    </style><div class="profiles"><h1>部署 Profile</h1>
    <p>{len(models)} 个模型 · {count} 套配置。最大并发表示服务槽位上限，KV 缓存按整组统计。GB10 单卡容量为统一内存。多机地址已替换为占位符。</p>
    {''.join(map(model_section, models))}</div>'''
