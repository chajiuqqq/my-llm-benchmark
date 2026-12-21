import time,subprocess,json,statistics as st,pathlib,datetime
now=int(time.time()); rows=[]
for n in ['spark-b4fd','spark-189a']:
 a=[]
 for k in ['nvidia_smi.gpu0_temperature','nvidia_smi.gpu0_gpu_utilization','gpu_power.gpu0_power','gpu_clock_events.gpu0_active']:
  f=pathlib.Path(n+'__'+k+'.json')
  raw=subprocess.check_output(['curl','-fsS','--max-time','15',f'http://10.10.20.79:19999/host/{n}/api/v1/data?chart={k}&after={now-900}&before={now}&format=json'])
  f.write_bytes(raw)
  v=sorted((t,x) for t,x,*_ in json.loads(raw)['data'] if x!=None)
  assert now-v[-1][0]<15
  a.append([x for t,x in v])
 t,u,w,e=a
 rows.append([n,str(t[-1])+'°C',' / '.join(str(round(st.mean(t[i:i+300]),1)) for i in (0,300,600)),str(max(u))+'%',str(w[-1])+' W'])
print(datetime.datetime.fromtimestamp(now,datetime.timezone(datetime.timedelta(hours=8))),rows)
json.dump(rows,open('idle.json','w'))
