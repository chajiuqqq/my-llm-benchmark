import re,json,statistics as stats,datetime as dt
from pathlib import Path
from collections import Counter
import matplotlib.pyplot as plt
import numpy as np
root=Path(__file__).resolve().parent
out=root.parents[2]/'reports'/'spark-gpu-burn-20261219'
root=root/'trial2'
out.mkdir(exist_ok=True,parents=True)
meta=json.loads((root/'deployment.json').read_text())
data=list(map(json.loads,(root/'data.jsonl').read_text().splitlines()))
def sec(t):return dt.datetime.fromisoformat(t).timestamp()
t0=sec(data[0]['time'])
for r in data:
    r['x']=sec(r['time'])-t0
    r['acpi']=max(r['z'])
def summary(rows):
    active=Counter(k for r in rows for k in r['active'])
    return dict(n=len(rows),mean={k:round(stats.mean(r[k] for r in rows),2) for k in ['gpu','acpi','sm','w','util']},
        peak={k:max(r[k] for r in rows) for k in ['gpu','acpi','sm','w','util']},
        margin=min(r['margin'] for r in rows),active=active,delta_us={k:v-rows[0]['us'][k] for k,v in rows[-1]['us'].items()})
details={'full':summary(data)}
for step in meta['runs']:
    name=step['stage']
    a=[r for r in data if r['stage']==name]
    if not a: continue
    details[name]=summary(a)
    if name=='sustained':
        results=(root/'sustained.log').read_text()
        points=np.array([(float(p)*6,int(n),int(g)) for p,n,g in re.findall(r"([\d.]+)%\s+proc'd: (\d+) \((\d+) Gflop/s\)",results)])
        if len(points): points=points[np.unique(points[:,1],return_index=True)[1]]
        details["load"]=summary([r for r in a if 5<=r["s"]<600])
        for label,lo,hi in [('early',10,70),('hot',310,370),('late',540,600)]:
            part=[r for r in a if lo<=r['s']<hi]
            if part:
                details[label]=summary(part)
                if len(points):
                    b=points[(points[:,0]>=lo)&(points[:,0]<hi)]
                    if len(b): details[label]['median_gflops']=float(np.median(b[:,2]))
(out/'summary.json').write_text(json.dumps(details,indent=2))
print(json.dumps(details,indent=1))
plt.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':11,'axes.unicode_minus':False})
fig,axes=plt.subplots(4,1,figsize=(13,10),sharex=True)
fig.subplots_adjust(top=.87,bottom=.10,left=.09,right=.96,hspace=.28)
ink='#142d46'
fig.text(.045,.95,'GB10   /   GPU Burn 单卡持续负载',size=22,weight='bold',color=ink)
fig.text(.045,.911,'spark-b4fd     ·     4 GiB     ·     1 秒采样     ·     阴影标示两档试跑与释放后冷却',size=13,color='#496177')
x=np.array([r['x']/60 for r in data])
for ax in axes:
    ax.grid(axis='y',color='#dce5ed',lw=.8)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=8,colors='#435e72')
    ax.set_xlim(0,max(x))
    for name,c in [('default','#eef3fc'),('tensor','#f6f2fc'),('cooldown','#eaf8f3')]:
        xx=[r['x']/60 for r in data if r['stage']==name]
        if xx:ax.axvspan(xx[0],xx[-1],color=c,zorder=-2)
for ax,keys,unit in zip(axes,[['gpu','acpi'],['w'],['sm']],['°C','W','MHz']):
    for k in keys:
        label,c={'gpu':('GPU','#c84922'),'acpi':('最热 ACPI 温区','#843b99'),'w':('GPU 功耗','#127f78'),'sm':('SM 时钟','#175eaa')}[k]
        vals=[r[k] for r in data]
        ax.plot(x,vals,lw=1.7,color=c,label=f'{label}    峰值 {max(vals):g} {unit}')
    ax.legend(loc='upper center' if k=='sm' else 'lower center',ncol=2,framealpha=.94,edgecolor='none')
    ax.set_ylabel(unit,rotation=0,labelpad=25,color=ink)
if 'sustained' in details and len(points):
    stamp=next(r['x'] for r in data if r['stage']=='sustained')
    buckets={}
    for t,n,g in points:
        if g>0 and t>=3:buckets.setdefault(int(t//5),[]).append(g)
    axes[3].plot([(stamp+k*5)/60 for k in buckets],[stats.median(v)/1000 for v in buckets.values()],color='#34445c',lw=1.8,label='持续段计算速度   /   工具读数每 5 秒取中位数')
axes[3].set_ylabel('TFLOP/s',rotation=0,labelpad=29,color=ink)
axes[3].legend(loc='upper center',edgecolor='none')
axes[3].set_xlabel('距采集开始（分钟）',labelpad=9)
axes[3].set_xticks(range(int(max(x))+1))
for ext in ['svg','png']:fig.savefig(out/('gpu-burn.'+ext),dpi=150)
