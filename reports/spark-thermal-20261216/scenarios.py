"""Offline GB10 scenario analysis. Run from the report directory."""
import csv
import datetime as dt
import gzip
import json
import re
from collections import defaultdict
from statistics import mean
from fetch import runs, epoch

zone = dt.timezone(dt.timedelta(hours=8))
def iso(t):
    return dt.datetime.fromtimestamp(t, zone).isoformat()

def write(name, rows):
    with open(name+'.csv','w') as f:
        writer=csv.DictWriter(f,rows[0])
        writer.writeheader()
        writer.writerows(rows)

def metrics(data, times):
    out={}
    for k in ['temp','power','sm','utilization']:
        vals=[data[k][t] for t in times if t in data[k]]
        out[k+'_n']=len(vals)
        out[k]=round(mean(vals),2) if vals else None
        if k=='temp':
            out['peak']=max(vals)
            out['rise']=round(mean(vals)-24,2)
    return out

trace=[]
phases=[]
cells=[]
groups=[]
for (run,node),(folder,w,a,b) in sorted(runs.items()):
    data=defaultdict(dict)
    for f in (folder/'netdata').glob(node+'__nvidia*gz'):
        j=json.load(gzip.open(f))
        for key in ['temp','sm','utilization']:
            if key in j['labels']:
                i=j['labels'].index(key)
                data[key].update((r[0],r[i]) for r in j['data'] if r[i]!=None)
    for f in (folder/'netdata').glob(node+'__gpu_power*gz'):
        buf=gzip.open(f).read()
        if not buf.startswith(b"{"):continue
        j=json.loads(buf)
        i=j['labels'].index('power')
        data['power'].update((r[0],r[i]) for r in j['data'] if r[i]!=None)
    windows=defaultdict(set)
    def add(tag,start,end,c,status,record=None,cold=None):
        assert a<=start<end<=b,(run,start,end,a,b)
        times=range(start+1,end+1)
        assert not windows[tag].intersection(times)
        windows[tag].update(times)
        record=record or {}
        cold=cold or {}
        row=dict(run=run,node=node,scenario=tag,file=f.name,C=c,status=status,
                 start=iso(start),end=iso(end),seconds=end-start,**metrics(data,times))
        for key in ['aggregate_tps','per_request_avg_tps','ttft_p99','request_latency_p99','inter_token_latency_p99']:
            row[key]=record.get(key)
        for size in ['8192','32768']:
            row['input_tps_'+size]=cold.get(size,{}).get('tok_per_sec')
        if run.startswith('batched'):
            ready=next(epoch(meta["timestamp"][:10]+"T"+s[:8]+"+00:00") for s in j["event_log"] if "ready C=32 ctx=128k" in s)
            assert (ready-start,end-ready)==(683,30)
            for lo,hi in [(start,ready),(ready,end)]:
                phases.append(dict(node=node,elapsed=lo-start,seconds=hi-lo,**metrics(data,range(lo+1,hi+1))))
            for left in range(start,end,5):
                trace.append(dict(node=node,elapsed=left-start,**metrics(data,range(left+1,min(left+5,end)+1))))
        cells.append(row)
    for csvfile in folder.rglob('samples.csv'):
        if '2round' in str(csvfile):continue
        samples={(r['file'],int(r['concurrency'])):r for r in csv.DictReader(csvfile.open()) if r['context_tokens'] in ('0','131072')}
        for f in sorted(csvfile.parent.glob('*.json')):
            if f.name.startswith('prefill-'):
                j=json.loads(f.read_text())
                end=epoch(j['metadata']['timestamp']+'+00:00')
                duration=int(j['metadata']['duration_per_test'])*len(j['prefill'])
                add('cold',end-duration,end,1,'estimated',cold=j['prefill'])
                continue
            if not any(name==f.name for name,c in samples):continue
            j=json.loads(f.read_text())
            meta=j['metadata']
            finish=epoch(meta['timestamp']+'+00:00')
            records={r['concurrency']:r for r in j['results']}
            pending={}
            for line in j['event_log']:
                m=re.match(r'(\d+:\d+:\d+) (cell start|cell done|ERROR|warmup timeout) C=(\d+) ctx=(0|128k)\b',line)
                if not m:continue
                clock,action,c,ctx=m.groups()
                if ctx=='128k' and meta['max_tokens']!=512:continue
                c=int(c)
                t=epoch(meta['timestamp'][:10]+'T'+clock+'+00:00')
                if t>finish:t-=86400
                if action=='cell start':start=t
                elif action in ('cell done','ERROR'):
                    pending[c]=(start,t,action,ctx)
            for c,(start,end,action,ctx) in pending.items():
                s=samples.get((f.name,c))
                if not s:continue
                tag='decode' if ctx=='0' else '128k'
                status=s['status']
                if action=='ERROR' or 'warmup_timed_out=True' in status:tag+='-timeout'
                add(tag,start,end,c,status,records.get(c))
    for tag,times in windows.items():
        rows=[r for r in cells if (r['run'],r['node'],r['scenario'])==(run,node,tag)]
        group=dict(run=run,node=node,scenario=tag,n=len(rows),ok=sum(r['status']=='ok' for r in rows),
                   seconds=len(times),**metrics(data,times))
        groups.append(group)
        print(run,node[-4:],tag,len(rows),group['ok'],len(times),*[group[k] for k in ['temp','peak','power','sm','utilization']])
write('scenarios',groups)
write('cells',cells)
write('trace',trace)
write('phases',phases)
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 670" width="1080" height="670"><rect width="1080" height="670" fill="#f6f8fb"/><g font-family="sans-serif">']
def label(x,y,s,size=15,color='#19374d',anchor='start'):
    svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}">{s}</text>')
def line(points,c,w=1.6):
    value=' '.join(f'{x:.1f},{y:.1f}' for x,y in points)
    svg.append(f'<polyline points="{value}" fill="none" stroke="{c}" stroke-width="{w}"/>')
def pos(t):return 155+870*t/713
label(36,46,'Qwen3.6  ·  PP2     128K 输入 × 32 并发，输出上限 512',26)
label(36,80,'12 月 16 日   /   室温 24°C，小风扇直吹   /   5 秒均值',16)
colors={'spark-189a':'#0868ad','spark-b4fd':'#d36a15'}
for i,(n,color) in enumerate(colors.items()):
    label(630+i*215,80,'●  '+n,17,color)
label(155,122,'请求进入至就绪   683 秒',16)
label(1025,122,'正式测量   30 秒',16,'#13745d','end')
svg.append(f'<rect x="{pos(683)}" y="135" width="{pos(713)-pos(683)}" height="444" fill="#cbebdf"/>')
for i,(k,unit,low,high) in enumerate([('temp','GPU °C',55,90),('power','GPU W',10,100),('sm','SM MHz',2000,2600)]):
    y=145+154*i
    label(18,y+61,unit,16)
    for value in [low,high]:
        level=y+118*(high-value)/(high-low)
        line([(155,level),(1025,level)],'#c9d6e0',1)
        label(142,level+5,value,13,anchor='end')
    for n,color in colors.items():
        line([(pos(r['elapsed']+r['temp_n']/2),y+118*(high-r[k])/(high-low)) for r in trace if r['node']==n],color)
for t in [0,120,240,360,480,600,713]:
    label(pos(t),603,str(t)+' s',14,anchor='middle')
label(36,645,'绿色区域为服务吞吐测量窗口（74.23 tok/s）。就绪前包含长输入处理、排队与部分生成。')
open('stages.svg','w').write('\n'.join(svg+['</g></svg>']))
