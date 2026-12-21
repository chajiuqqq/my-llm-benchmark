from fetch import *
import csv,re,statistics as st
tz=dt.timezone(dt.timedelta(hours=8))
def iso(t):return dt.datetime.fromtimestamp(t,tz).isoformat()
def save(name,L):
 with open(name+'.csv','w') as f:
  out=csv.DictWriter(f,L[0]);out.writeheader();out.writerows(L)
def avg(l):return round(st.mean(l),3) if l else None
def corr(rows,k):
 pairs=[(x['tps'],x[k]) for x in rows if x[k]!=None]
 return round(st.correlation(*zip(*pairs)),3) if len(pairs)>2 else None
summary=[];allrows=[]
for (r,n),(p,w,a,b) in runs.items():
 D={k:{} for k in ['temp','sm','utilization','power']}
 files=[]
 for f in sorted((p/'netdata').glob(n+'__*')):
  _,c,l,h=f.name[:-8].split('__')
  if int(l)<a-300 or int(h)>b+300:continue
  data=gzip.open(f).read()
  files.append(dict(file=f.name,fetched=iso(f.stat().st_mtime),response='json' if data.startswith(b'{') else data.decode()))
  if not data.startswith(b'{'):continue
  j=json.loads(data)
  for k in D:
   if k not in j['labels']:continue
   i=j['labels'].index(k)
   D[k].update({s[0]:s[i] for s in j['data'] if a<s[0]<=b and s[i]!=None})
 rows=[]
 for m in re.finditer(r'(\d\d-\d\d \d\d:\d\d:\d\d).*?Avg prompt \w+: ([\d.]+).*?Avg generation \w+: ([\d.]+).*?Running: (\d+)',(p/'server.log').read_text(errors='ignore')):
  stamp,pre,g,count=m.groups()
  t=epoch('2026-'+stamp+'+00:00')
  if not a+10<=t<=b or float(g)<=0:continue
  times=[u for u in range(t-9,t+1) if all(u in D[k] for k in ['temp','sm','utilization'])]
  paired=[u for u in times if u in D['power']]
  if len(times)<8:continue
  times=paired if len(paired)>=4 else times
  rows.append(dict(run=r,node=n,end=iso(t),epoch=t,tps=float(g),prompt=float(pre),running=int(count),**{k:avg([d[u] for u in times]) if k!='power' or len(paired)>=4 else None for k,d in D.items()}))
 allrows.extend(rows)
 cov={k:dict(points=len(d),first=min(d,default=None),last=max(d,default=None),coverage=round(len(d)/(b//2-a//2 if k=='power' else b-a),4),maximum=max(d.values(),default=None)) for k,d in D.items()}
 first={'spark-189a':1797416751,'spark-b4fd':1797416816}[n]
 assert b < first, 'Newer tests require clock event analysis'
 summary.append(dict(run=r,node=n,source=str(p),**w,start_epoch=a,end_epoch=b,metrics=cov,events=dict(first_entry=iso(first),coverage=0,verdict='数据不足，无法判断',active={k:dict(segments=None,seconds=None,first=None) for k in 'sw_thermal hw_thermal sw_power_cap hw_slowdown hw_power_brake'.split()},duration={k:dict(first=None,last=None,delta=None) for k in 'sw_thermal hw_thermal sw_power_cap hw_power_brake'.split()},thermal_ranges=None,control_sm=None),files=files))
 print(r,n,len(rows),corr(rows,'power'),corr(rows,'temp'),[x['coverage'] for x in cov.values()],cov['temp']['maximum'])
save('windows',allrows)
Path('coverage.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
