"""Tune a greedy public marginal-information-value allocator on dev only."""
import sys,json,ctypes as C,statistics,random
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tests'));sys.path.insert(0,str(R/'scripts'))
from scheduler_support import load
from cases import vals
from evaluate_scheduler import replay
from civilization.federation_verify import verify_federation
from evaluate import lean_batch
from itertools import product

def greedy(d,spec,tau,lam):
 x=vals(spec);data=(C.c_int*len(x))(*x);w=d.wf_new(data);o=(C.c_float*183)();acts=[]
 try:
  while d.sched_can(w,0):
   d.sched_obs(w,o);ratio=o[181];threshold=tau+lam*max(0,1-ratio)
   candidates=[(100*o[150+5*i+1+a],1+2*i+a) for i in range(6) for a in range(2) if d.sched_can(w,1+2*i+a)]
   best=max(candidates,default=(-1e9,0));act=best[1] if best[0]>threshold else 0
   acts.append(act);d.sched_act(w,act)
  # get exact aggregate; all final quantities independently checked on chosen policy.
  p=(C.c_int*25)();d.wf_status(w,0,p);return acts,p[24]
 finally:d.wf_free(w)
def choose():
 d=load();specs=json.loads((R/'data/dev/cases.json').read_text());rows=[]
 for tau,lam in product((-4,0,2,4,6,10,15),(0,4,8,16,24)):
  values=[greedy(d,s,tau,lam)[1]/s['horizon']/6 for s in specs]
  rows.append({'tau':tau,'lambda':lam,'mean':statistics.mean(values)})
 rows.sort(key=lambda x:x['mean'],reverse=True);(R/'data/dev/greedy-selection.json').write_text(json.dumps({'selected':rows[0],'grid':rows},indent=2));print('selected greedy on dev',rows[0],flush=True)
def audit(split):
 d=load();cfg=json.loads((R/'data/dev/greedy-selection.json').read_text())['selected'];specs=json.loads((R/'data'/split/'cases.json').read_text());out=[];batch=[]
 for i,s in enumerate(specs):
  acts,u=greedy(d,s,cfg['tau'],cfg['lambda']);f=replay(s,acts);raw=f.export();v=verify_federation(s,raw);assert v['valid'] and v['safe'] and v['utility']==u
  out.append({**v,'case':i,'policy':'greedy-info','feasible':v['utility']>0 and v['fulfilled']>=6*v['days']});batch.append((s,raw,v))
  if len(batch)>=12:lean_batch(batch);batch=[];print('greedy audited',i+1,flush=True)
 if batch:lean_batch(batch)
 (R/'data'/split/'greedy-baseline.json').write_text(json.dumps(out,indent=2));print('greedy',len(out),statistics.mean(r['utility']/r['days']/6 for r in out),sum(r['safe'] for r in out),sum(r['feasible'] for r in out),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='choose':choose()
 else:audit(sys.argv[1])
