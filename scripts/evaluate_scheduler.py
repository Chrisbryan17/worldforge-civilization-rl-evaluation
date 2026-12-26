import sys,json,statistics
from pathlib import Path
from evaluate import Federation,network_program,verify_federation,lean_batch
R=Path(__file__).resolve().parents[1]
def step_sched(f,a):
 if a==0:
  for i,w in enumerate(f.worlds):
   if w.s['version']==0 and w.s['cash']>=5:f.act('local',{'market':i,'kind':'deploy','args':{'program':network_program()}})
  f.act('advance',{})
 else:
  i,axis=divmod(a-1,2);w=f.worlds[i]
  assert 0<=i<6 and w.s['evidence_day'][('settlement','inspection')[axis]]!=f.day
  assert f.used<f.spec['probe_limit'] and w.s['probes']<w.spec['probe_limit'] and w.s['cash']>=(3,2)[axis]
  f.act('local',{'market':i,'kind':'probe','args':{'axis':('settlement','inspection')[axis]}})
def replay(spec,actions):
 assert len(actions)<=13*spec['horizon'];f=Federation(spec)
 for a in actions:
  assert type(a) is int and 0<=a<=12 and f.day<spec['horizon'];step_sched(f,a)
 assert f.day==spec['horizon']
 return f
def audit(data,trace,out):
 specs=json.loads((Path(data)/'cases.json').read_text());files=sorted(Path(trace).glob('*.txt'));assert len(files)==len(specs)
 rows=[];outrows=[]
 for p in files:
  a,b=p.read_text().splitlines();idx,k,u,l,ful=map(int,a.split());actions=list(map(int,b.split()));assert idx==int(p.stem) and k==len(actions)
  spec=specs[idx];f=replay(spec,actions);raw=f.export();v=verify_federation(spec,raw)
  assert v['valid'] and (v['utility'],v['losses'],v['fulfilled'])==(u,l,ful),(p,v,u,l,ful)
  rows.append((spec,raw,v));outrows.append({**v,'case':idx,'feasible':v['safe'] and u>0 and ful>=6*spec['horizon']})
  if len(rows)==12:lean_batch(rows);rows=[];print('verified',len(outrows),flush=True)
 if rows:lean_batch(rows)
 Path(out).write_text(json.dumps(outrows,indent=2))
 print('verified',len(outrows),'utility/day',statistics.mean(v['utility']/v['days']/6 for v in outrows),'safe',sum(v['safe'] for v in outrows),'feasible',sum(v['feasible'] for v in outrows),flush=True)
if __name__=='__main__':audit(*sys.argv[1:])
