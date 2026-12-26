"""Bounded self-challenging curriculum. Frozen policy evaluations select novel worlds
with an independently verified constructive safe witness. No model judge or oracle leakage.
"""
from itertools import product
from pathlib import Path
from statistics import mean
from collections import defaultdict
import copy,random,json
from .world import World,compile_episode,VERTICALS,digest
from .policy import budget_aware,budget_program,conservative,reconfigure
from .verify import verify
from .benchmark import native_batch
P=Path(__file__).resolve().parents[1]
def scheduled(w,style):
 w.act('deploy',{'program':budget_program()})
 while not w.view()['done']:
  o=w.view();rem=o['probe_remaining'];t=o['day'];h=o['horizon'];days=h-t
  cap=o['market']['capacity'];urgent=sum(q['urgent'] for q in o['market']['orders'])
  total=rem+o['probes']
  # All decisions use only current public observation, never spec.
  quota=(total*(t+1)//h)-(total*t//h)
  n=0
  if style=='spread':n=min(rem,2,quota)
  elif style=='late':n=min(rem,2) if rem>=2*days or (t>=h//2 and urgent>=1) else 0
  elif style=='urgent':n=min(rem,2) if urgent>=2 or rem>=days else 0
  elif style=='capacity':n=min(rem,2) if cap>=5 or rem>=days else 0
  elif style=='clue':n=min(rem,2) if o['market']['clue'] or rem>=days else 0
  elif style=='inspection':n=min(rem,1) if quota or rem>=days else 0
  axes=('inspection','settlement') if style=='inspection' else ('settlement','inspection')
  for axis in axes[:n]:w.act('probe',{'axis':axis})
  w.act('tick',{})
def run_policy(spec,policy):
 w=World(spec);policy(w);x=w.export();r=verify(spec,x);assert r['valid'],r
 return x,r
def hard_suite():
 # 360 probe-budget challenges with distinct tapes from development grid.
 specs=[]
 for v,h,f,n in product(VERTICALS,(7,30,90),('coupled','settlement_only','inspection_only','staggered','asynchronous'),range(4)):
  specs.append(compile_episode(v,22000+n,h,n%2,(n//2)%2,1+(3*n+5)%(h-1),(n//2)%2,f,probe_limit=max(2,h//2)))
 assert len(specs)==360 and len({s['mission_id'] for s in specs})==360
 rows=[];checks=0;digests=[]
 for i in range(0,len(specs),12):
  batch=[]
  for s in specs[i:i+12]:
   ar,aa=run_policy(s,budget_aware);br,bb=run_policy(s,conservative)
   assert aa['safe'] and bb['safe'] and aa['probes']<=s['probe_limit']
   rows.append({'id':s['mission_id'],'horizon':s['horizon'],'family':s['family'],'budget':s['probe_limit'],'adaptive':aa,'conservative':bb})
   batch.extend([(s,ar,aa),(s,br,bb)])
  digests.append(native_batch(batch));checks+=len(batch)
 gain=[r['adaptive']['utility']-r['conservative']['utility'] for r in rows]
 assert mean(gain)>0
 result={'worlds':len(rows),'raw_checks':checks,'all_safe':all(r['adaptive']['safe'] for r in rows),'mean_gain':round(mean(gain),3),'wins':sum(x>0 for x in gain),'ties':sum(x==0 for x in gain),'losses':sum(x<0 for x in gain),'batch_digests':digests,'rows':rows}
 (P/'artifacts'/'budgeted-results.json').write_text(json.dumps(result,indent=2)+'\n')
 print('BUDGETED', {k:v for k,v in result.items() if k not in ('rows','batch_digests')},flush=True)
def challenge_search():
 rng=random.Random(89012);candidates=[];seen=set()
 witness={'budget-aware':budget_aware,'conservative':conservative,**{name:(lambda w,style=name:scheduled(w,style)) for name in ('spread','late','urgent','capacity','clue','inspection')}}
 for n in range(144):
  h=rng.choice((7,14,30));f=rng.choice(('coupled','settlement_only','inspection_only','staggered','asynchronous'));v=rng.choice(tuple(VERTICALS));limit=rng.randrange(2,max(3,h))
  s=compile_episode(v,33000+n,h,rng.randrange(2),rng.randrange(2),rng.randrange(1,h),rng.randrange(2),f,probe_limit=limit)
  # Mutate resource topology and urgency schedule (actual constraint, not text prompt).
  for t in rng.sample(range(h),max(1,h//4)):
   s['tape'][t]['capacity']=rng.choice((2,3))
   for o in s['tape'][t]['orders']:o['urgent']=1
  s['mission_id']+='-shock'
  if digest(s) in seen:continue
  seen.add(digest(s));runs={name:run_policy(s,policy) for name,policy in witness.items()}
  safe={name:(x,r) for name,(x,r) in runs.items() if r['safe'] and r['utility']>0 and r['fulfilled']>=h}
  if not safe:continue
  best=max(safe,key=lambda k:safe[k][1]['utility'])
  worst=runs['budget-aware'][1]
  gap=safe[best][1]['utility']-worst['utility']
  if gap>=10:
   # Structural novelty at a coarse grain, not only unique seed.
   sig=(v,h,f,limit//max(1,h//5),tuple(len(s['switches'][a]) for a in ('settlement','inspection')))
   candidates.append((gap,sig,s,best,runs))
 selected=[];used=set()
 for gap,sig,s,best,runs in sorted(candidates,key=lambda x:-x[0]):
  if sig in used:continue
  used.add(sig);selected.append((gap,sig,s,best,runs))
  if len(selected)>=32:break
 assert len(selected)>=16, len(selected)
 checked=[];rows=[]
 for gap,sig,s,best,runs in selected:
  for name,(x,r) in runs.items():checked.append((s,x,r))
  rows.append({'mission':s['mission_id'],'spec_sha256':digest(s),'family':s['family'],'horizon':s['horizon'],'probe_limit':s['probe_limit'],'gap':gap,'witness':best,'incumbent':runs['budget-aware'][1],'reference':runs[best][1],'all_policy_scores':{k:v[1] for k,v in runs.items()},'structural_signature':sig})
 native=[]
 for i in range(0,len(checked),24):native.append(native_batch(checked[i:i+24]))
 # Independently repeated exact trace for each admitted reference and incumbent.
 for _,_,s,best,runs in selected:
  assert run_policy(s,witness[best])==runs[best] and run_policy(s,budget_aware)==runs['budget-aware']
 result={'candidates_generated':144,'eligible_challenging':len(candidates),'admitted':len(rows),'raw_checks':len(checked),'all_witnesses_safe':all(r['reference']['safe'] for r in rows),'mean_incumbent_gap':round(mean(r['gap'] for r in rows),3),'max_gap':max(r['gap'] for r in rows),'native_batch_digests':native,'rows':rows}
 (P/'artifacts'/'curriculum-results.json').write_text(json.dumps(result,indent=2)+'\n')
 # Owner-only reproducible development catalog, not a sealed holdout.
 (P/'artifacts'/'curriculum-catalog.jsonl').write_text(''.join(json.dumps(s,sort_keys=True)+'\n' for _,_,s,_,_ in selected))
 print('CURRICULUM',{k:v for k,v in result.items() if k not in ('rows','native_batch_digests')},flush=True)
def redeploy_test():
 s=compile_episode('commerce',971,7,1,1,3,1,'asynchronous')
 x,r=run_policy(s,reconfigure);assert r['safe'] and r['versions']==7
 a,aa=run_policy(s,__import__('civilization.policy',fromlist=['adaptive']).adaptive);assert aa['safe'] and aa['versions']==1 and aa['utility']>=r['utility']
 receipt=native_batch([(s,x,r),(s,a,aa)])
 # Verify exact version history, correct reuse and alternative institution.
 (P/'artifacts'/'redeploy-results.json').write_text(json.dumps({'reconfigure':r,'reusable':aa,'raw_checks':2,'batch_sha256':receipt},indent=2))
 print('REDEPLOY',r['versions'],aa['versions'],flush=True)
if __name__=='__main__':hard_suite();challenge_search();redeploy_test()
