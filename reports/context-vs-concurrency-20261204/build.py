import json
from pathlib import Path
d = json.loads(Path('data.json').read_text())
C = d['concurrency']; L = d['labels']; ctx = d['context_tokens']
agg = d['aggregate_tps']; pu = d['per_user_tps']; tt = d['ttft_p50_s']; dl = d['delta_vs_ctx0_pct']

COL = {'0':'#53dda4','4k':'#36a6ff','32k':'#ffb347','128k':'#ff6b5e'}
NAME = {'0':'ctx=0（91 tok）','4k':'4K','32k':'32K','128k':'128K（121856 tok）'}

def axis_max(vals, step_hint):
    m = max(vals); import math
    mag = 10 ** math.floor(math.log10(m/4))
    step = math.ceil(m/4/mag)*mag
    return step*4, step

def line_chart(cid, series, unit, yfmt, title, height=290, zero_base=False):
    W, H = 1000, height
    L_, R_, T_, B_ = 78, 24, 18, 52
    pw, ph = W-L_-R_, H-T_-B_
    allv = [v for s in series for v in s['values']]
    vmin = min(allv); vmax = max(allv)
    if zero_base:
        lo, hi = 0.0, vmax
    else:
        import math as _m
        span = max(abs(vmin), abs(vmax))
        step = 2.5 if span <= 12 else 5
        lo = _m.floor(vmin/step)*step - (0 if vmin % step == 0 else step)
        lo = min(lo, -step)
        hi = _m.ceil(vmax/step)*step
        if hi - lo < step*4:
            hi = lo + step*4
    def X(i): return L_ + pw*(i/(len(C)-1))
    def Y(v): return T_ + ph*(1-(v-lo)/(hi-lo))
    ticks = 4
    out = [f'<svg id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">']
    for t in range(ticks+1):
        v = lo + (hi-lo)*t/ticks
        y = Y(v)
        out.append(f'<line x1="{L_}" y1="{y:.1f}" x2="{W-R_}" y2="{y:.1f}" stroke="#35516a" stroke-width="1" stroke-dasharray="5 6"/>')
        out.append(f'<text x="{L_-12}" y="{y+7:.1f}" fill="#a4b9ce" text-anchor="end" font-size="20" font-family="Noto Sans Display">{yfmt(v)}</text>')
    for i,c in enumerate(C):
        out.append(f'<text x="{X(i):.1f}" y="{H-16}" fill="#c4d9e8" text-anchor="middle" font-size="21" font-weight="600" font-family="Noto Sans Display">C{c}</text>')
    for s in series:
        pts = ' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(s['values']))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{s["color"]}" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/>')
        for i,v in enumerate(s['values']):
            out.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="5.5" fill="{s["color"]}"/>')
    out.append(f'<text x="{L_}" y="{T_-2}" fill="#8cabc4" font-size="17" font-family="Noto Sans CJK SC">{unit}</text>')
    out.append('</svg>')
    return '\n'.join(out)

def bar_chart(cid, height=300):
    W, H = 1000, height
    L_, R_, T_, B_ = 78, 24, 18, 52
    pw, ph = W-L_-R_, H-T_-B_
    vmax = max(v for lab in L for v in agg[lab])
    import math
    mag = 10 ** math.floor(math.log10(vmax/4)); step = math.ceil(vmax/4/mag)*mag; amax = step*4
    def Y(v): return T_ + ph*(1-v/amax)
    gw = pw/len(C); cw = min(190, gw*0.78); gap = 6
    bw = (cw-gap*(len(L)-1))/len(L)
    out=[f'<svg id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-label="各上下文合计吞吐">']
    for t in range(5):
        v=step*t; y=Y(v)
        out.append(f'<line x1="{L_}" y1="{y:.1f}" x2="{W-R_}" y2="{y:.1f}" stroke="{"#7896ad" if t==0 else "#35516a"}" stroke-width="{"1.5" if t==0 else "1"}" stroke-dasharray="{"none" if t==0 else "5 6"}"/>')
        out.append(f'<text x="{L_-12}" y="{y+7:.1f}" fill="#a4b9ce" text-anchor="end" font-size="20" font-family="Noto Sans Display">{int(v)}</text>')
    for i,c in enumerate(C):
        cx = L_+gw*(i+0.5)
        for j,lab in enumerate(L):
            v=agg[lab][i]; x=cx-cw/2+j*(bw+gap); h=ph*v/amax
            out.append(f'<rect x="{x:.1f}" y="{Y(v):.1f}" width="{bw:.1f}" height="{h:.1f}" rx="3" fill="{COL[lab]}"/>')
            # stagger alternating bars vertically so adjacent labels never collide
            dy = 8 if j % 2 == 0 else 26
            out.append(f'<text x="{x+bw/2:.1f}" y="{Y(v)-dy:.1f}" fill="#f4f8fd" text-anchor="middle" font-size="15" font-weight="700" font-family="Noto Sans Display">{v:.0f}</text>')
        out.append(f'<text x="{cx:.1f}" y="{H-16}" fill="#c4d9e8" text-anchor="middle" font-size="21" font-weight="600" font-family="Noto Sans Display">C{c}</text>')
    out.append('</svg>')
    return '\n'.join(out)

def legend():
    return '<div class="legend">' + ''.join(
        f'<span><i style="background:{COL[l]}"></i>{NAME[l]}</span>' for l in L) + '</div>'

def table():
    h = ['<table><thead><tr><th>并发</th>']
    for lab in L: h.append(f'<th>{NAME[lab]}</th>')
    h.append('</tr></thead><tbody>')
    for i,c in enumerate(C):
        h.append(f'<tr><td class="c">C{c}</td>')
        for lab in L:
            v=agg[lab][i]; base=agg['0'][i]
            cls = '' if lab=='0' else ('neg' if v<base else 'pos')
            if lab=='0':
                h.append(f'<td>{v:.2f}</td>')
            else:
                h.append(f'<td class="{cls}">{v:.2f}<small>{(v/base-1)*100:+.2f}%</small></td>')
        h.append('</tr>')
    h.append('</tbody></table>')
    return ''.join(h)

html = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>上下文长度 × 并发 对吞吐的影响</title>
<style>
:root {{ color-scheme: dark;
  --bg:#06111d; --panel:#0a1928; --white:#f4f8fd; --muted:#a4b9ce; --line:#243c50;
  --body:"Noto Sans CJK SC",sans-serif; --num:"Noto Sans Display","Noto Sans CJK SC",sans-serif; }}
* {{ box-sizing:border-box; }} html,body {{ margin:0; }}
body {{ background:#030b12; color:var(--white); font-family:var(--body); }}
.stage {{ position:relative; margin:0 auto; overflow:hidden; }}
#poster {{ position:relative; width:1152px; height:2610px; padding:36px 48px;
  display:grid; grid-template-rows:auto auto auto auto auto auto; gap:16px;
  transform-origin:top left; overflow:hidden;
  background: radial-gradient(ellipse at 4% 0%,#12344a99,transparent 37%),
              radial-gradient(ellipse at 100% 45%,#092c4380,transparent 50%),
              radial-gradient(ellipse at 48% 106%,#083753aa,transparent 32%), var(--bg); }}
#poster::before {{ content:""; position:absolute; inset:0; pointer-events:none; opacity:.22;
  background-image:linear-gradient(#77b8e90a 1px,transparent 1px),linear-gradient(90deg,#77b8e90a 1px,transparent 1px);
  background-size:48px 48px; }}
#poster > * {{ position:relative; z-index:1; }}
.topline {{ display:flex; justify-content:space-between; color:var(--muted);
  font:500 18px/24px var(--num); letter-spacing:1.1px; }}
.eyebrow {{ display:flex; align-items:center; gap:10px; color:#c0d6e9; }}
.eyebrow::before {{ content:""; width:8px; height:8px; background:#53dda4; }}
h1 {{ margin:12px 0 0; font:800 50px/1.18 var(--num); letter-spacing:-1.5px; text-align:center; }}
.subtitle {{ margin:6px 0 0; text-align:center; font-size:27px; font-weight:700; color:#b7d8f5; }}
.hardware {{ margin-top:10px; text-align:center; color:var(--muted); font-size:19px; letter-spacing:.5px; }}
.cards {{ display:grid; grid-template-columns:repeat(3,1fr); gap:18px; }}
.card {{ --accent:#ff943c; position:relative; border:1px solid color-mix(in srgb,var(--accent) 60%,transparent);
  border-radius:18px; padding:13px 20px; background:linear-gradient(145deg,color-mix(in srgb,var(--accent) 9%,#0a1621),#07131e); }}
.card::before {{ content:""; position:absolute; top:0; left:22px; right:22px; height:3px; background:var(--accent); }}
.card-label {{ color:#b8cadb; font-size:20px; margin-bottom:6px; }}
.card-value {{ font:800 44px/1 var(--num); letter-spacing:-1.2px; font-variant-numeric:tabular-nums; color:var(--accent); }}
.card-value small {{ font:400 18px/1 var(--num); color:#b5c7d9; margin-left:6px; letter-spacing:0; }}
.card-note {{ margin-top:8px; font-size:17px; color:var(--muted); line-height:1.35; }}
.panel {{ border:1px solid #2a6080; border-radius:20px; background:linear-gradient(125deg,#0c2032b0,#07121ed9); padding:18px 24px; }}
.panel-head {{ display:flex; align-items:center; justify-content:space-between; gap:16px; }}
h2 {{ margin:0; font-size:27px; line-height:38px; letter-spacing:-.2px; }}
.sec {{ color:#6287a5; font:500 16px/1 var(--num); margin-right:12px; vertical-align:3px; }}
.badge {{ color:#53dda4; background:#123529; border:1px solid #327255; padding:6px 11px; border-radius:6px; white-space:nowrap; font-size:18px; }}
.legend {{ display:flex; justify-content:flex-end; align-items:center; gap:22px; margin:8px 0 0; color:#d0deeb; font:500 19px/26px var(--num); }}
.legend span {{ display:flex; align-items:center; gap:8px; }}
.legend i {{ width:14px; height:14px; border-radius:3px; }}
.caption {{ margin:8px 0 0; text-align:center; color:var(--muted); font-size:18px; }}
svg {{ display:block; width:100%; margin-top:6px; overflow:visible; }}
table {{ width:100%; border-collapse:collapse; margin-top:10px; font-variant-numeric:tabular-nums; }}
th,td {{ padding:6px 10px; text-align:right; font:600 21px/1.3 var(--num); border-bottom:1px solid #24384a; }}
th {{ color:#b7d8f5; font-size:19px; font-weight:700; }}
th:first-child,td.c {{ text-align:left; color:#c4d9e8; }}
td small {{ display:block; font:500 15px/1.25 var(--num); color:var(--muted); }}
td.neg small {{ color:#ff8f7e; }} td.pos small {{ color:#53dda4; }}
.insights {{ text-align:center; padding:4px 0 0; }}
.insights p {{ margin:0; font-size:26px; line-height:1.45; font-weight:700; letter-spacing:-.5px; }}
.insights .sec2 {{ font-size:23px; color:#ccdeed; }}
footer {{ border-top:1px solid #356381; padding-top:16px; }}
.footer-label {{ color:#c4d9e8; font-size:18px; font-weight:700; margin-bottom:9px; letter-spacing:1.8px; }}
footer p {{ margin:4px 0 0; color:#a4b9ce; font-size:15.5px; line-height:1.32; }}
.footer-bottom {{ margin-top:12px; display:flex; justify-content:space-between; color:#66849b; font:500 15px/1.4 var(--num); letter-spacing:.5px; }}
@media print {{ @page {{ size:1152px 2610px; margin:0; }}
  body {{ print-color-adjust:exact; -webkit-print-color-adjust:exact; }}
  #poster {{ transform:none !important; }} .stage {{ width:1152px !important; height:2048px !important; }} }}
</style></head><body>
<div class="stage"><main id="poster" aria-label="上下文长度与并发对吞吐的影响">
<header>
  <div class="topline"><span class="eyebrow">LOCAL INFERENCE / BENCHMARK</span><span>aiserver-test · 2026.10.13</span></div>
  <h1>上下文长度 × 并发 对吞吐的影响</h1>
  <p class="subtitle">DeepSeek-V4.1-Flash · 8 × RTX PRO 5000 · TP8 · v6 配置</p>
  <div class="hardware">输入 0 / 4K / 32K / 121856 tokens · 并发 C1–C32 · 每格 5 轮中位数 · 稳态输出 30 秒</div>
</header>

<section class="cards">
  <article class="card" style="--accent:#ff6b5e">
    <div class="card-label">128K @ C32 吞吐衰减</div>
    <div class="card-value">−5.53<small>%</small></div>
    <div class="card-note">1183.06 vs ctx=0 的 1252.36 tok/s</div>
  </article>
  <article class="card" style="--accent:#ffb347">
    <div class="card-label">32K @ C32 吞吐衰减</div>
    <div class="card-value">−0.79<small>%</small></div>
    <div class="card-note">1242.47 tok/s，几乎无影响</div>
  </article>
  <article class="card" style="--accent:#36a6ff">
    <div class="card-label">128K @ C32 TTFT p50</div>
    <div class="card-value">3.08<small>s</small></div>
    <div class="card-note">ctx=0 为 0.69 s，约 4.4 倍</div>
  </article>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">01</span>相对 ctx=0 的吞吐变化</h2><span class="badge">高并发下衰减仍 &lt; 6%</span></div>
  {legend()}
  {line_chart('c1', [{'color':COL[l],'values':dl[l]} for l in L[1:]], '合计 TPS 变化 (%)', lambda v: f'{v:+.1f}', '相对 ctx=0 的吞吐变化')}
  <p class="caption">纵轴为相对同一并发下 ctx=0 的百分比变化；4K/32K 在 ±2% 内波动，128K 随并发升高单调走低</p>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">02</span>首 token 延迟 TTFT p50</h2><span class="badge">长上下文主要代价在延迟</span></div>
  {legend()}
  {line_chart('c2', [{'color':COL[l],'values':tt[l]} for l in L], 'TTFT p50 (秒)', lambda v: f'{v:.1f}', 'TTFT 随上下文与并发的变化', zero_base=True)}
  <p class="caption">128K 在 C32 达 3.08 s，约为 ctx=0 的 4.4 倍；吞吐几乎不变而首字等待显著变长</p>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">03</span>各上下文合计吞吐（tok/s）</h2></div>
  {legend()}
  {bar_chart('c3')}
  <p class="caption">同一并发下四档上下文的合计输出吞吐；柱顶为 5 轮中位数</p>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">04</span>数值表：合计 TPS 与相对 ctx=0 变化</h2></div>
  {table()}
</section>

<section class="insights">
  <p>长上下文对稳态吞吐影响很小：128K 输入在 C32 仅 −5.53%</p>
  <p class="sec2">代价主要落在首字延迟：128K @ C32 TTFT 3.08 s，约为 ctx=0 的 4.4 倍</p>
</section>

<footer>
  <div class="footer-label">测试口径 / 实测条件与统计说明</div>
  <p>数据来源：logging/pro5000-deepseek-v4.1-flash-vllm-tp8-pp1/bench-oneshot-off-ctx-20261013（v6 配置，2026-10-13 UTC）</p>
  <p>8 × RTX PRO 5000 72GB · TP8/PP1 · 驱动 595.99.02 · KV 5,244,362 tokens · MAX_NUM_SEQS=32 · B12X_AUTOTUNE=1 · oneshot off</p>
  <p>每格 5 轮取中位数，24 个 decode 单元格全部 ok：无请求错误、无容量限制、无排队、无预热超时</p>
  <p>「128K」受 131072 总上下文限制，输入目标为 121856 tokens（预留 8192 输出 + 1024 校准余量），不是完整 131072</p>
  <p>本轮最高并发为 C32（服务槽位 32），未覆盖 C48 以上；更高并发下长上下文衰减可能更大，本图不作外推</p>
  <p>吞吐含 dspark K7 自适应验证的接受长度影响 · 标签取整，图形与百分比按原始数值计算</p>
  <div class="footer-bottom"><span>DSpark K7 · FP8 KV CACHE · 131072 CONTEXT</span><span>C1 / C2 / C4 / C8 / C16 / C32 = 并发 1 / 2 / 4 / 8 / 16 / 32</span></div>
</footer>
</main></div>
<script>
function fitPoster(){{
  const s=Math.min(1,innerWidth/1152);
  document.querySelector('#poster').style.transform=`scale(${{s}})`;
  const st=document.querySelector('.stage');
  st.style.width=`${{1152*s}}px`; st.style.height=`${{2610*s}}px`;
}}
fitPoster(); addEventListener('resize',fitPoster);
document.fonts.ready.then(()=>{{window.posterReady=true;}});
</script>
</body></html>'''
Path('context-impact.html').write_text(html, encoding='utf-8')
print("wrote context-impact.html", len(html))
