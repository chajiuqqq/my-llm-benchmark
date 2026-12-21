from stats import *
def start(title,note):
 global svg
 svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="660" viewBox="0 0 1100 660"><rect width="100%" height="100%" fill="#f6f8fb"/><g font-family="sans-serif">']
 label(42,54,title,27)
 label(42,88,note,16,'#506478')
def label(x,y,t,size=15,color='#162f43',anchor='start'):
 svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{t}</text>')
def line(points,color,w=2):
 svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="{w}" points="'+' '.join(f'{x:.1f},{y:.1f}' for x,y in points)+'"/>')
def end(name):
 Path(name+'.svg').write_text('\n'.join(svg+['</g></svg>']))
blue,orange,red='#12659e','#d47718','#b53456'
start('Qwen4  ·  8K     输入处理越多，输出吞吐越低','spark-189a   /   DFlash2 FP8   /   2026-12-15   /   仅选窗口末端 Running = 20 的 344 个样本')
R=[x for x in allrows if x['run']=='peak-20261215' and x['running']==20]
B=[[x for x in R if min(3,int(x['prompt']//1000))==i] for i in range(4)]
for j,(k,title,c,lo,hi) in enumerate([('tps','输出 tok/s',blue,90,300),('power','GPU W',orange,40,70),('temp','GPU °C',red,70,76)]):
 y=140+j*138
 label(42,y+48,title,18,c)
 line([(185,y+93),(1040,y+93)],'#d9e2eb',1)
 pts=[(280+i*218,y+90-80*(avg([x[k] for x in b])-lo)/(hi-lo)) for i,b in enumerate(B)]
 line(pts,c,3)
 for (x,v),b in zip(pts,B):
  svg.append(f'<circle cx="{x}" cy="{v}" r="6" fill="{c}"/>')
  label(x,v-14,f'{avg([z[k] for z in b]):.1f}',19,c,'middle')
for i,b in enumerate(B):
 x=280+i*218
 label(x,550,['0 – &lt;1k','1k – &lt;2k','2k – &lt;3k','≥ 3k'][i],18,anchor='middle')
 label(x,578,f'n = {len(b)}',anchor='middle')
label(42,550,'输入 tok/s',18)
label(42,626,'各点为分组均值，纵轴独立。Running 是瞬时读数，无法保证整个窗口并发相同。')
end('mix')
start('Qwen3.6  ·  PP2     双机负载随时间的变化','2026-12-15 至 16 日  UTC+8    /    每分钟内取有输出的窗口均值    /    空缺处断线')
label(660,125,'●  b4fd  Leader',17,orange)
label(865,125,'●  189a  Worker',17,blue)
R=[x for x in allrows if x['run']=='smoke-baseline-20261215']
a=min(x['epoch'] for x in R)//60
for j,(k,title,lo,hi) in enumerate([('tps','服务输出 tok/s',0,500),('power','GPU W',0,100),('temp','GPU °C',30,90)]):
 y=155+j*144
 label(30,y+52,title,16)
 for v in [lo,hi]:
  u=y+110*(hi-v)/(hi-lo)
  line([(187,u),(1050,u)],'#d6dfe7',1)
  label(179,u+5,v,13,anchor='end')
 for n,c in [('spark-189a',blue),('spark-b4fd',orange)][:1 if not j else 2]:
  pts=[]
  for i in range(191):
   v=avg([x[k] for x in R if x['node']==n and x['epoch']//60==a+i])
   if v==None:
    if pts:line(pts,c if j else '#244655')
    pts=[];continue
   assert lo<=v<=hi,v
   pts.append((187+i*4.54,y+110*(hi-v)/(hi-lo)))
  if pts:line(pts,c if j else '#244655')
for i in range(0,181,30):label(187+i*4.54,599,iso((a+i)*60)[11:16],anchor='middle')
label(42,639,'同一条服务吞吐对应两台设备。GPU 功耗来自 power.draw，不含整机其他耗电。')
end('pp2')
