import json
from pathlib import Path
d = json.loads(Path('data.json').read_text())
PC=d['peak_concurrency']; FC=d['full_concurrency']; L=d['labels']
pagg=d['peak_agg']; ppu=d['peak_pu']
fagg=d['full_agg']; ftt=d['full_ttft']
COL={'0':'#53dda4','4k':'#36a6ff','32k':'#ffb347','128k':'#ff6b5e'}
NAME={'0':'ctx=0','4k':'4K','32k':'32K','128k':'128K'}

peak_i=PC.index(96); carry_i=PC.index(64)
peak_agg=pagg[peak_i]; peak_pu=ppu[peak_i]
carry_agg=pagg[carry_i]; carry_pu=ppu[carry_i]

def bar_peak(cid, H=360):
    W=1000; L_,R_,T_,B_=78,24,26,54
    pw,ph=W-L_-R_,H-T_-B_
    vmax=max(pagg); import math
    mag=10**math.floor(math.log10(vmax/4)); step=math.ceil(vmax/4/mag)*mag; amax=step*4
    def Y(v): return T_+ph*(1-v/amax)
    gw=pw/len(PC); bw=min(64,gw*0.62)
    o=[f'<svg id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-label="峰值吞吐阶梯">']
    for t in range(5):
        v=step*t; y=Y(v)
        o.append(f'<line x1="{L_}" y1="{y:.1f}" x2="{W-R_}" y2="{y:.1f}" stroke="{"#7896ad" if t==0 else "#35516a"}" stroke-width="{"1.5" if t==0 else "1"}" stroke-dasharray="{"none" if t==0 else "5 6"}"/>')
        o.append(f'<text x="{L_-12}" y="{y+7:.1f}" fill="#a4b9ce" text-anchor="end" font-size="20" font-family="Noto Sans Display">{int(v)}</text>')
    for i,c in enumerate(PC):
        cx=L_+gw*(i+0.5); v=pagg[i]; h=ph*v/amax
        col='#ff943c' if c in (64,96) else '#2f6f96'
        o.append(f'<rect x="{cx-bw/2:.1f}" y="{Y(v):.1f}" width="{bw:.1f}" height="{h:.1f}" rx="3" fill="{col}"/>')
        o.append(f'<text x="{cx:.1f}" y="{Y(v)-9:.1f}" fill="#f4f8fd" text-anchor="middle" font-size="18" font-weight="700" font-family="Noto Sans Display">{v:.0f}</text>')
        o.append(f'<text x="{cx:.1f}" y="{H-18}" fill="#c4d9e8" text-anchor="middle" font-size="20" font-weight="600" font-family="Noto Sans Display">C{c}</text>')
    # annotate peak and carry
    for idx,tag,dy in ((peak_i,'峰值',-34),(carry_i,'承载',-34)):
        cx=L_+gw*(idx+0.5); y=Y(pagg[idx])
        o.append(f'<text x="{cx:.1f}" y="{y+dy:.1f}" fill="#ffd9a8" text-anchor="middle" font-size="18" font-weight="700" font-family="Noto Sans CJK SC">{tag}</text>')
    o.append('</svg>')
    return '\n'.join(o)

def line_peruser(cid, H=300):
    W=1000; L_,R_,T_,B_=78,24,20,50
    pw,ph=W-L_-R_,H-T_-B_
    vmax=max(ppu); import math
    mag=10**math.floor(math.log10(vmax/4)); step=math.ceil(vmax/4/mag)*mag; amax=step*4
    def Y(v): return T_+ph*(1-v/amax)
    def X(i): return L_+pw*(i/(len(PC)-1))
    o=[f'<svg id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-label="单请求吞吐与 20 tok/s 阈值">']
    for t in range(5):
        v=step*t; y=Y(v)
        o.append(f'<line x1="{L_}" y1="{y:.1f}" x2="{W-R_}" y2="{y:.1f}" stroke="{"#7896ad" if t==0 else "#35516a"}" stroke-width="{"1.5" if t==0 else "1"}" stroke-dasharray="{"none" if t==0 else "5 6"}"/>')
        o.append(f'<text x="{L_-12}" y="{y+7:.1f}" fill="#a4b9ce" text-anchor="end" font-size="20" font-family="Noto Sans Display">{int(v)}</text>')
    y20=Y(20)
    o.append(f'<line x1="{L_}" y1="{y20:.1f}" x2="{W-R_}" y2="{y20:.1f}" stroke="#ff6b5e" stroke-width="2" stroke-dasharray="9 7"/>')
    o.append(f'<text x="{L_+10}" y="{y20-10:.1f}" fill="#ff8f7e" text-anchor="start" font-size="18" font-weight="700" font-family="Noto Sans CJK SC">单请求 20 tok/s 下限</text>')
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(ppu))
    o.append(f'<polyline points="{pts}" fill="none" stroke="#36a6ff" stroke-width="3.5" stroke-linejoin="round"/>')
    for i,v in enumerate(ppu):
        r=7 if PC[i] in (64,96) else 5
        col='#ff943c' if PC[i] in (64,96) else '#36a6ff'
        o.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="{r}" fill="{col}"/>')
    for i,c in enumerate(PC):
        o.append(f'<text x="{X(i):.1f}" y="{H-16}" fill="#c4d9e8" text-anchor="middle" font-size="20" font-weight="600" font-family="Noto Sans Display">C{c}</text>')
    o.append('</svg>')
    return '\n'.join(o)

def bar_ctx(cid, H=320):
    W=1000; L_,R_,T_,B_=78,24,30,50
    pw,ph=W-L_-R_,H-T_-B_
    vmax=max(v for l in L for v in fagg[l]); import math
    mag=10**math.floor(math.log10(vmax/4)); step=math.ceil(vmax/4/mag)*mag; amax=step*4
    def Y(v): return T_+ph*(1-v/amax)
    gw=pw/len(FC); cw=min(178,gw*0.78); gap=6; bw=(cw-gap*(len(L)-1))/len(L)
    o=[f'<svg id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-label="各上下文合计吞吐">']
    for t in range(5):
        v=step*t; y=Y(v)
        o.append(f'<line x1="{L_}" y1="{y:.1f}" x2="{W-R_}" y2="{y:.1f}" stroke="{"#7896ad" if t==0 else "#35516a"}" stroke-width="{"1.5" if t==0 else "1"}" stroke-dasharray="{"none" if t==0 else "5 6"}"/>')
        o.append(f'<text x="{L_-12}" y="{y+7:.1f}" fill="#a4b9ce" text-anchor="end" font-size="20" font-family="Noto Sans Display">{int(v)}</text>')
    for i,c in enumerate(FC):
        cx=L_+gw*(i+0.5)
        for j,lab in enumerate(L):
            v=fagg[lab][i]; x=cx-cw/2+j*(bw+gap); h=ph*v/amax
            o.append(f'<rect x="{x:.1f}" y="{Y(v):.1f}" width="{bw:.1f}" height="{h:.1f}" rx="3" fill="{COL[lab]}"/>')
            dy=8 if j%2==0 else 25
            o.append(f'<text x="{x+bw/2:.1f}" y="{Y(v)-dy:.1f}" fill="#f4f8fd" text-anchor="middle" font-size="15" font-weight="700" font-family="Noto Sans Display">{v:.0f}</text>')
        o.append(f'<text x="{cx:.1f}" y="{H-16}" fill="#c4d9e8" text-anchor="middle" font-size="20" font-weight="600" font-family="Noto Sans Display">C{c}</text>')
    o.append('</svg>')
    return '\n'.join(o)

def line_ttft(cid, H=280):
    W=1000; L_,R_,T_,B_=78,24,20,50
    pw,ph=W-L_-R_,H-T_-B_
    vmax=max(v for l in L for v in ftt[l]); import math
    mag=10**math.floor(math.log10(vmax/4)); step=math.ceil(vmax/4/mag)*mag; amax=step*4
    def Y(v): return T_+ph*(1-v/amax)
    def X(i): return L_+pw*(i/(len(FC)-1))
    o=[f'<svg id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-label="TTFT 随上下文与并发变化">']
    for t in range(5):
        v=step*t; y=Y(v)
        o.append(f'<line x1="{L_}" y1="{y:.1f}" x2="{W-R_}" y2="{y:.1f}" stroke="{"#7896ad" if t==0 else "#35516a"}" stroke-width="{"1.5" if t==0 else "1"}" stroke-dasharray="{"none" if t==0 else "5 6"}"/>')
        o.append(f'<text x="{L_-12}" y="{y+7:.1f}" fill="#a4b9ce" text-anchor="end" font-size="20" font-family="Noto Sans Display">{v:.1f}</text>')
    for lab in L:
        pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(ftt[lab]))
        o.append(f'<polyline points="{pts}" fill="none" stroke="{COL[lab]}" stroke-width="3.2" stroke-linejoin="round"/>')
        for i,v in enumerate(ftt[lab]):
            o.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="5" fill="{COL[lab]}"/>')
    for i,c in enumerate(FC):
        o.append(f'<text x="{X(i):.1f}" y="{H-16}" fill="#c4d9e8" text-anchor="middle" font-size="20" font-weight="600" font-family="Noto Sans Display">C{c}</text>')
    o.append('</svg>')
    return '\n'.join(o)

def legend_ctx():
    return '<div class="legend">'+''.join(f'<span><i style="background:{COL[l]}"></i>{NAME[l]}</span>' for l in L)+'</div>'

def table_ctx():
    h=['<table><thead><tr><th>并发</th>']
    for l in L: h.append(f'<th>{NAME[l]}</th>')
    h.append('</tr></thead><tbody>')
    for i,c in enumerate(FC):
        h.append(f'<tr><td class="c">C{c}</td>')
        for l in L:
            v=fagg[l][i]; base=fagg['0'][i]
            if l=='0': h.append(f'<td>{v:.2f}</td>')
            else:
                cls='neg' if v<base else 'pos'
                h.append(f'<td class="{cls}">{v:.2f}<small>{(v/base-1)*100:+.2f}%</small></td>')
        h.append('</tr>')
    h.append('</tbody></table>')
    return ''.join(h)

r128=fagg['128k'][-1]/fagg['0'][-1]-1
html=f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DeepSeek-V4.1-Flash TP6 标准 benchmark</title>
<style>
:root {{ color-scheme:dark; --bg:#06111d; --white:#f4f8fd; --muted:#a4b9ce;
  --body:"Noto Sans CJK SC",sans-serif; --num:"Noto Sans Display","Noto Sans CJK SC",sans-serif; }}
* {{ box-sizing:border-box; }} html,body {{ margin:0; }}
body {{ background:#030b12; color:var(--white); font-family:var(--body); }}
.stage {{ position:relative; margin:0 auto; overflow:hidden; }}
#poster {{ position:relative; width:1152px; height:3020px; padding:36px 48px;
  display:grid; grid-template-rows:auto; gap:16px; align-content:start;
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
h1 {{ margin:12px 0 0; font:800 48px/1.18 var(--num); letter-spacing:-1.4px; text-align:center; }}
.subtitle {{ margin:6px 0 0; text-align:center; font-size:26px; font-weight:700; color:#b7d8f5; }}
.hardware {{ margin-top:10px; text-align:center; color:var(--muted); font-size:18.5px; letter-spacing:.4px; }}
.cards {{ display:grid; grid-template-columns:repeat(4,1fr); gap:16px; }}
.card {{ --accent:#ff943c; position:relative; border:1px solid color-mix(in srgb,var(--accent) 60%,transparent);
  border-radius:18px; padding:13px 18px; background:linear-gradient(145deg,color-mix(in srgb,var(--accent) 9%,#0a1621),#07131e); }}
.card::before {{ content:""; position:absolute; top:0; left:20px; right:20px; height:3px; background:var(--accent); }}
.card-label {{ color:#b8cadb; font-size:19px; margin-bottom:5px; }}
.card-value {{ font:800 42px/1 var(--num); letter-spacing:-1.1px; font-variant-numeric:tabular-nums; color:var(--accent); }}
.card-value small {{ font:400 17px/1 var(--num); color:#b5c7d9; margin-left:5px; letter-spacing:0; }}
.card-note {{ margin-top:7px; font-size:16px; color:var(--muted); line-height:1.32; }}
.panel {{ border:1px solid #2a6080; border-radius:20px; background:linear-gradient(125deg,#0c2032b0,#07121ed9); padding:18px 24px; }}
.panel-head {{ display:flex; align-items:center; justify-content:space-between; gap:16px; }}
h2 {{ margin:0; font-size:26px; line-height:36px; letter-spacing:-.2px; }}
.sec {{ color:#6287a5; font:500 16px/1 var(--num); margin-right:12px; vertical-align:3px; }}
.badge {{ color:#53dda4; background:#123529; border:1px solid #327255; padding:6px 11px; border-radius:6px; white-space:nowrap; font-size:17.5px; }}
.legend {{ display:flex; justify-content:flex-end; align-items:center; gap:22px; margin:6px 0 0; color:#d0deeb; font:500 18.5px/26px var(--num); }}
.legend span {{ display:flex; align-items:center; gap:8px; }}
.legend i {{ width:14px; height:14px; border-radius:3px; }}
.caption {{ margin:6px 0 0; text-align:center; color:var(--muted); font-size:17.5px; }}
svg {{ display:block; width:100%; margin-top:4px; overflow:visible; }}
table {{ width:100%; border-collapse:collapse; margin-top:8px; font-variant-numeric:tabular-nums; }}
th,td {{ padding:6px 10px; text-align:right; font:600 20px/1.25 var(--num); border-bottom:1px solid #24384a; }}
th {{ color:#b7d8f5; font-size:18.5px; font-weight:700; }}
th:first-child,td.c {{ text-align:left; color:#c4d9e8; }}
td small {{ display:block; font:500 15px/1.25 var(--num); color:var(--muted); }}
td.neg small {{ color:#ff8f7e; }} td.pos small {{ color:#53dda4; }}
.insights {{ text-align:center; padding:2px 0 0; }}
.insights p {{ margin:0; font-size:25px; line-height:1.45; font-weight:700; letter-spacing:-.5px; }}
.insights .s2 {{ font-size:22px; color:#ccdeed; }}
footer {{ border-top:1px solid #356381; padding-top:14px; }}
.footer-label {{ color:#c4d9e8; font-size:17.5px; font-weight:700; margin-bottom:8px; letter-spacing:1.7px; }}
footer p {{ margin:4px 0 0; color:#a4b9ce; font-size:15.5px; line-height:1.32; }}
.footer-bottom {{ margin-top:11px; display:flex; justify-content:space-between; color:#66849b; font:500 15px/1.4 var(--num); letter-spacing:.5px; }}
@media print {{ @page {{ size:1152px 3020px; margin:0; }}
  body {{ print-color-adjust:exact; -webkit-print-color-adjust:exact; }}
  #poster {{ transform:none !important; }} .stage {{ width:1152px !important; height:3020px !important; }} }}
</style></head><body>
<div class="stage"><main id="poster" aria-label="DeepSeek-V4.1-Flash TP6 标准 benchmark">
<header>
  <div class="topline"><span class="eyebrow">LOCAL INFERENCE / BENCHMARK</span><span>aiserver03 · 2026.12.04–12.05</span></div>
  <h1>DeepSeek-V4.1-Flash 标准 benchmark</h1>
  <p class="subtitle">6 × RTX PRO 6000 Blackwell · TP6 · 峰值吞吐与长上下文</p>
  <div class="hardware">96GB × 6 · PCIe 无 NVLink · 驱动 580.178.04 · KV 13,713,898 tokens · 槽位 128 · 131072 上下文</div>
</header>

<section class="cards">
  <article class="card" style="--accent:#ff943c">
    <div class="card-label">系统峰值吞吐</div>
    <div class="card-value">{peak_agg:.0f}<small>tok/s</small></div>
    <div class="card-note">C96 · 单请求 {peak_pu:.2f} tok/s</div>
  </article>
  <article class="card" style="--accent:#ffb347">
    <div class="card-label">承载并发</div>
    <div class="card-value">C64<small>1711 tok/s</small></div>
    <div class="card-note">单请求 {carry_pu:.2f} tok/s ≥ 20</div>
  </article>
  <article class="card" style="--accent:#36a6ff">
    <div class="card-label">128K @ C32 衰减</div>
    <div class="card-value">{r128*100:.2f}<small>%</small></div>
    <div class="card-note">{fagg['128k'][-1]:.2f} vs ctx=0 {fagg['0'][-1]:.2f}</div>
  </article>
  <article class="card" style="--accent:#ff6b5e">
    <div class="card-label">128K @ C32 TTFT</div>
    <div class="card-value">{ftt['128k'][-1]:.2f}<small>s</small></div>
    <div class="card-note">ctx=0 为 {ftt['0'][-1]:.2f} s，约 {ftt['128k'][-1]/ftt['0'][-1]:.1f} 倍</div>
  </article>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">01</span>系统峰值：合计吞吐阶梯 <span style="font-size:20px;color:var(--muted)">(tok/s)</span></h2><span class="badge">峰值 C96 = {peak_agg:.0f} tok/s</span></div>
  {bar_peak('c1')}
  <p class="caption">context=0 · 3 轮中位数 · 橙色为峰值档 C96 与承载并发 C64；C128 回落 {abs((pagg[-1]/pagg[-2]-1)*100):.2f}% 确认已过拐点</p>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">02</span>单请求吞吐与 20 tok/s 下限</h2><span class="badge">C96 触发下限</span></div>
  {line_peruser('c2')}
  <p class="caption">峰值判定：吞吐增幅 &lt; 5% 或单请求 &lt; 20 tok/s。C96 单请求 {peak_pu:.2f} 触发下限；C64 为触发前最后一个有效档位</p>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">03</span>各上下文合计吞吐 <span style="font-size:20px;color:var(--muted)">(tok/s)</span></h2><span class="badge">长上下文衰减 &lt; 2%</span></div>
  {legend_ctx()}
  {bar_ctx('c3')}
  <p class="caption">full 套件 · 5 轮中位数 · 128K 输入目标为 121856 tokens（受 131072 总上下文限制）</p>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">04</span>首 token 延迟 TTFT p50 <span style="font-size:20px;color:var(--muted)">(秒)</span></h2><span class="badge">长上下文代价集中在延迟</span></div>
  {legend_ctx()}
  {line_ttft('c4')}
  <p class="caption">128K @ C32 达 {ftt['128k'][-1]:.2f} s，约为 ctx=0 的 {ftt['128k'][-1]/ftt['0'][-1]:.1f} 倍；吞吐几乎不变而首字等待显著变长</p>
</section>

<section class="panel">
  <div class="panel-head"><h2><span class="sec">05</span>数值表：合计 TPS 与相对 ctx=0 变化</h2></div>
  {table_ctx()}
</section>

<section class="insights">
  <p>系统峰值 {peak_agg:.0f} tok/s（C96），承载并发 C64 = {carry_agg:.0f} tok/s</p>
  <p class="s2">长上下文对稳态吞吐影响很小（128K @ C32 {r128*100:+.2f}%），代价主要落在首字延迟</p>
</section>

<footer>
  <div class="footer-label">测试口径 / 实测条件与统计说明</div>
  <p>峰值数据：logging/pro6000-deepseek-v4.1-flash-vllm-tp6-pp1/peak-20261204（3 轮中位数）· 上下文数据：同目录 full-20261204（5 轮中位数）</p>
  <p>6 × RTX PRO 6000 96GB · TP6/PP1 · 驱动 580.178.04 · KV 13,713,898 · MAX_NUM_SEQS=128 · B12X_AUTOTUNE=0 · oneshot off · dspark K7 自适应验证</p>
  <p>稳态输出 30 秒 · 预热 15 秒 · respect EOS · max_tokens=8192 · temperature 1 · exact /tokenize 校准 · 关闭硬件监控与 resume</p>
  <p>全部样本 ok：峰值 30 行、full 120 行，均无请求错误、无容量限制、无排队、无预热超时、无 underfilled</p>
  <p>「128K」输入目标为 121856 tokens（预留 8192 输出 + 1024 校准余量），不是完整 131072</p>
  <p>full 套件最高并发为 C32，未覆盖 C48 以上；更高并发下长上下文衰减可能更大，本图不作外推</p>
  <p>吞吐含推测解码接受长度影响 · 标签取整，图形与百分比按原始数值计算</p>
  <div class="footer-bottom"><span>DSpark K7 · FP8 KV CACHE · 131072 CONTEXT</span><span>峰值 C1–C128 / 上下文 C1–C32</span></div>
</footer>
</main></div>
<script>
function fitPoster(){{
  const s=Math.min(1,innerWidth/1152);
  document.querySelector('#poster').style.transform=`scale(${{s}})`;
  const st=document.querySelector('.stage');
  st.style.width=`${{1152*s}}px`; st.style.height=`${{3020*s}}px`;
}}
fitPoster(); addEventListener('resize',fitPoster);
document.fonts.ready.then(()=>{{window.posterReady=true;}});
</script>
</body></html>'''
Path('tp6-benchmark.html').write_text(html, encoding='utf-8')
print("wrote tp6-benchmark.html")
print(f"peak {peak_agg:.2f} pu {peak_pu:.2f} | carry {carry_agg:.2f} pu {carry_pu:.2f} | 128k C32 {r128*100:+.2f}%")
