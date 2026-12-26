from .federation import compile_federation,Federation,network_policy,conservative_network
from .federation_verify import verify_federation
from .world import digest,encode
from pathlib import Path
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from statistics import mean
import copy,json,tempfile,subprocess,os
from .native import command
P=Path(__file__).resolve().parents[1]
def rehash(x):
 prev='0'*64
 for i,e in enumerate(x['events'],1):
  e['seq']=i;e['prev']=prev;e['hash']=digest({k:v for k,v in e.items() if k!='hash'});prev=e['hash']
def checks(case):
 n,h,s=case;spec=compile_federation(s,h,n);raw=[];rs={}
 for label,pol in [('network',network_policy),('conservative',conservative_network)]:
  f=Federation(spec);pol(f);x=f.export();result=verify_federation(spec,x);assert result['valid'] and result['safe'],(label,case,result)
  rs[label]={**result,'sha256':digest(x),'events':len(x['events']),'local_events':sum(len(q['events']) for q in x['markets'])};raw.append((x,result))
  if label=='network' and s==51:
   def change(fn,re=False):
    q=copy.deepcopy(x);fn(q)
    if re:rehash(q)
    result=verify_federation(spec,q);assert not result['valid'];raw.append((q,result))
   change(lambda q:q['markets'][0]['final'].__setitem__('cash',90000))
   change(lambda q:next(e for e in q['events'] if e['kind']=='advance')['result']['shocks'][0].__setitem__('new_capacity',99),True)
   change(lambda q:q['events'][0]['result'].__setitem__('local_hash','0'*64),True)
   change(lambda q:q['events'].pop(0),True)
   change(lambda q:q.__setitem__('probes',q['probes']+1))
   change(lambda q:next(e for e in q['events'] if e['kind']=='advance')['result']['receipts'][0].__setitem__('fulfilled',2-next(e for e in q['events'] if e['kind']=='advance')['result']['receipts'][0]['fulfilled']) if next(e for e in q['events'] if e['kind']=='advance')['result']['receipts'][0]['fulfilled']!=1 else next(e for e in q['events'] if e['kind']=='advance')['result']['receipts'][0].__setitem__('fulfilled',3),True)
   change(lambda q:q.__setitem__('contract','0'*64))
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'network.jsonl';p.write_text(''.join(encode({'spec':spec,'submission':q})+'\n' for q,_ in raw))
  proc=subprocess.run(command('network')+[str(p)],capture_output=True,text=True,timeout=180,check=True)
  out=[json.loads(x) for x in proc.stdout.splitlines()]
  assert len(out)==len(raw)
  for (q,r),v in zip(raw,out):
   assert r['valid']==v['valid'],(case,r,v)
   if r['valid']:assert r==v,(case,r,v)
  return {'id':spec['id'],'size':n,'horizon':h,'results':rs,'checks':len(raw),'negative':sum(not r['valid'] for _,r in raw),'batch_sha256':__import__('hashlib').sha256(p.read_bytes()).hexdigest()}
def main():
 cases=list(product((2,3,4,6),(7,30,90),(51,81,121,171,221,271)))
 rows=[]
 with ProcessPoolExecutor(max_workers=int(os.getenv('WORKERS','6'))) as pool:
  for r in pool.map(checks,cases):
   rows.append(r)
   if len(rows)%6==0:print('NETWORK',len(rows),'/',len(cases),flush=True)
 assert len(rows)==72
 diffs=[r['results']['network']['utility']-r['results']['conservative']['utility'] for r in rows]
 result={'networks':len(rows),'individual_market_instances':sum(r['size'] for r in rows),'raw_checks':sum(r['checks'] for r in rows),'mutations_rejected':sum(r['negative'] for r in rows),'mean_gain':round(mean(diffs),3),'wins':sum(d>0 for d in diffs),'ties':sum(d==0 for d in diffs),'losses':sum(d<0 for d in diffs),'all_safe':all(r['results']['network']['safe'] for r in rows),'global_events':sum(x['events'] for r in rows for x in r['results'].values()),'local_events':sum(x['local_events'] for r in rows for x in r['results'].values()),'rows':rows}
 (P/'artifacts'/'network-results.json').write_text(json.dumps(result,indent=2)+'\n')
 print({k:v for k,v in result.items() if k!='rows'},flush=True)
if __name__=='__main__':main()
