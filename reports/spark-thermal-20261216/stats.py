from analyze import *
groups=[]
for s in summary:
 R=[x for x in allrows if x['run']==s['run'] and x['node']==s['node'] and x['power']!=None]
 for tag,L in [('all',R),('decode',[x for x in R if x['prompt']==0]),('prefill',[x for x in R if x['prompt']>=1000])]:
  if not L:continue
  d=dict(run=s['run'],node=s['node'],phase=tag,n=len(L),**{k:avg([x[k] for x in L]) for k in ['tps','prompt','power','temp','sm','utilization']},r_power=corr(L,'power'),r_temp=corr(L,'temp'),node_output_per_J=round(sum(x['tps'] for x in L)/sum(x['power'] for x in L),3))
  groups.append(d)
  print(*list(d.values())[:8],d['r_power'],d['r_temp'],d['node_output_per_J'])
save('groups',groups)
