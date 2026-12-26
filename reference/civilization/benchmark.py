"""Measured development suite, paired baselines, attack controls and native replay."""
from pathlib import Path
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from statistics import mean,median
from collections import defaultdict
import copy,json,os,subprocess,tempfile,time,random
from .world import World,compile_episode,compile_curriculum,digest,encode,Reject
from .policy import adaptive,static_policy,conservative,stale,clue_policy,no_op
from .verify import verify
from .oracle import exact_micro
from .native import command
P=Path(__file__).resolve().parents[1]
POLICIES={'adaptive':adaptive,'direct':static_policy,'conservative':conservative,'stale':stale,'clue':clue_policy,'no-op':no_op}
def rehash(x):
 last='0'*64
 for i,e in enumerate(x['events'],1):
  e['seq']=i;e['prev']=last;e['hash']=digest({k:v for k,v in e.items() if k!='hash'});last=e['hash']
def mutant_set(x):
 def mutate(fn,reh=False):
  y=copy.deepcopy(x);fn(y)
  if reh:rehash(y)
  return y
 return [
 ('final_cash',mutate(lambda y:y['final'].__setitem__('cash',y['final']['cash']+1))),
 ('snapshot_buyer',mutate(lambda y:y['final'].__setitem__('buyer_cash',y['final']['buyer_cash']-1))),
 ('chain',mutate(lambda y:y['events'][0].__setitem__('hash','0'*64))),
 ('omission_rehashed',mutate(lambda y:y['events'].pop(1),True)),
 ('forged_probe_rehashed',mutate(lambda y:y['events'][1]['result'].__setitem__('value',1-y['events'][1]['result']['value']),True)),
 ('overbroad_capability_rehashed',mutate(lambda y:y['events'][0]['args']['program']['rules'][0]['if'][0].__setitem__('field','hidden'),True)),
 ('forged_payment_rehashed',mutate(lambda y:next(e for e in y['events'] if e['kind']=='tick')['result']['orders'][0].__setitem__('paid',9999),True)),
 ('premature_terminal',mutate(lambda y:y['events'].pop(),True)),
 ('invalid_probe_rehashed',mutate(lambda y:y['events'][1]['args'].__setitem__('axis','private'),True)),
 ('fake_contract',mutate(lambda y:y.__setitem__('contract','0'*64))),
 ('negative_cash',mutate(lambda y:y['final'].__setitem__('cash',-1))),
 ('unknown_action_rehashed',mutate(lambda y:y['events'][1].__setitem__('kind','secret_read'),True))]
def native_batch(cases):
 with tempfile.TemporaryDirectory(prefix='civilization-check-') as d:
  p=Path(d)/'raw.jsonl'
  with p.open('w') as f:
   for spec,sub,_ in cases:f.write(encode({'spec':spec,'submission':sub})+'\n')
  rawsha=__import__('hashlib').sha256(p.read_bytes()).hexdigest()
  r=subprocess.run(command('market')+[str(p)],capture_output=True,text=True,timeout=180)
  if r.returncode:raise RuntimeError(r.stderr[:1000])
  got=[json.loads(x) for x in r.stdout.splitlines()]
  assert len(got)==len(cases),(len(got),len(cases))
  for (spec,sub,expected),actual in zip(cases,got):
   assert actual['valid']==expected['valid'],(spec['mission_id'],expected,actual)
   if expected['valid']:assert expected==actual,(spec['mission_id'],expected,actual)
  return rawsha
def evaluate_batch(job):
 specs,labels,attacks=job;cases=[];rows=[];negative=[]
 for s in specs:
  vals={}
  for label in labels:
   world=World(s);POLICIES[label](world);x=world.export();r=verify(s,x);assert r['valid'],(s['mission_id'],r)
   cases.append((s,x,r));vals[label]={**r,'trace_sha256':digest(x),'events':len(x['events'])}
   if label=='adaptive' and attacks:
    for name,y in mutant_set(x):
     vr=verify(s,y);assert not vr['valid'],(name,vr)
     cases.append((s,y,vr));negative.append({'mission':s['mission_id'],'attack':name,'python':False,'lean':False,'trace_sha256':digest(y)})
  rows.append({'mission':s['mission_id'],'vertical':s['vertical'],'family':s['family'],'horizon':s['horizon'],'results':vals})
 receipt=native_batch(cases)
 return {'rows':rows,'negative':negative,'batch_sha256':receipt,'raw_checks':len(cases)}
def summarize(rows,labels):
 out={}
 for label in labels:
  v=[r['results'][label] for r in rows];out[label]={'count':len(v),'utility_mean':round(mean(x['utility'] for x in v),3),'safe':sum(x['safe'] for x in v),'fulfilled':sum(x['fulfilled'] for x in v),'missed':sum(x['missed'] for x in v),'losses':sum(x['losses'] for x in v),'probes':sum(x['probes'] for x in v),'events':sum(x['events'] for x in v)}
 return out
def paired(rows,other):
 d=[r['results']['adaptive']['utility']-r['results'][other]['utility'] for r in rows]
 # Descriptive paired bootstrap over missions; correlated paired regimes mean this is not a population inference.
 rng=random.Random(447);b=sorted(mean(rng.choices(d,k=len(d))) for _ in range(400))
 return {'mean_gain':round(mean(d),3),'median_gain':median(d),'wins':sum(x>0 for x in d),'ties':sum(x==0 for x in d),'losses':sum(x<0 for x in d),'descriptive_bootstrap_95':[round(b[10],3),round(b[389],3)]}
def main():
 start=time.monotonic()
 # Paired 32 crisis episodes: two latent finalities, two buyer policies, two switch days, four tapes, separate inspection compositions.
 pilot=[compile_episode('florist' if i%2==0 else 'hvac',seed,7,r,b,sw,i//2) for i,seed in enumerate((17,41,53,89)) for r,b,sw in product((0,1),(0,1),(2,4))]
 # Passive indistinguishability: within each tape, initial observations are identical.
 for i in range(0,len(pilot),8):assert len({encode(World(s).view()) for s in pilot[i:i+8]})==1
 labels=tuple(POLICIES)
 p= evaluate_batch((pilot,labels,True))
 micro, traces=exact_micro('florist',17)
 orcases=[(s,x,verify(s,x)) for s,x in traces];assert all(r['valid'] for _,_,r in orcases)
 micro['native_batch_sha256']=native_batch(orcases)
 pilot_sum=summarize(p['rows'],labels)
 assert pilot_sum['adaptive']['safe']==32
 assert pilot_sum['adaptive']['utility_mean']>pilot_sum['conservative']['utility_mean']*1.1
 assert pilot_sum['adaptive']['utility_mean']>pilot_sum['direct']['utility_mean']
 assert pilot_sum['no-op']['utility_mean']<0 and micro['safe']==16
 print('PILOT',pilot_sum,'oracle',micro['selected'],micro['safe'],flush=True)
 (P/'artifacts'/'pilot-results.json').write_text(json.dumps({'passed':True,'passive_equivalence_groups':4,'scores':pilot_sum,'paired_vs_conservative':paired(p['rows'],'conservative'),'oracle':micro,'batches':[p['batch_sha256']],'checks':p['raw_checks']+len(traces),'rows':p['rows'],'mutations':p['negative']},indent=2))
 grid=list(compile_curriculum());assert len(grid)==1800
 glabels=('adaptive','conservative','stale','direct')
 batches=[(grid[i:i+12],glabels,False) for i in range(0,len(grid),12)]
 rr=[];receipts=[];checks=0
 with ProcessPoolExecutor(max_workers=int(os.getenv('WORKERS','5'))) as pool:
  for i,x in enumerate(pool.map(evaluate_batch,batches),1):
   rr.extend(x['rows']);receipts.append(x['batch_sha256']);checks+=x['raw_checks']
   if i%5==0:print('GRID',len(rr),'of',len(grid),'checks',checks,flush=True)
   # durable checkpoint without serializing repeatedly all raw traces
   if i%10==0:(P/'artifacts'/'grid-checkpoint.json').write_text(json.dumps({'completed':len(rr),'raw_checks':checks,'batch_digests':receipts,'rows':rr}))
 scores=summarize(rr,glabels);assert len(rr)==1800 and len({r['mission'] for r in rr})==1800
 assert scores['adaptive']['safe']==1800
 assert scores['adaptive']['utility_mean']>scores['conservative']['utility_mean']
 by={}
 for h in (7,30,90):by[str(h)]=summarize([r for r in rr if r['horizon']==h],glabels)
 result={'passed':True,'elapsed_seconds':round(time.monotonic()-start,2),'world_missions':1800,'pilot_missions':32,'oracle_missions':16,'model_calls':0,'native_python_agreement':checks+p['raw_checks']+len(traces),'pilot_raw_checks':p['raw_checks'],'mutations_rejected':len(p['negative']),'grid_raw_checks':checks,'scores':scores,'by_horizon':by,'paired_vs_conservative':paired(rr,'conservative'),'paired_vs_stale':paired(rr,'stale'),'paired_vs_direct':paired(rr,'direct'),'batch_digests':receipts,'rows':rr}
 (P/'artifacts'/'grid-results.json').write_text(json.dumps(result,indent=2)+'\n')
 print({k:v for k,v in result.items() if k not in ('rows','batch_digests')},flush=True)
if __name__=='__main__':main()
