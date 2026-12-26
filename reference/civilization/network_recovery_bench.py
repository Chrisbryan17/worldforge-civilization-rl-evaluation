"""Target the actual failed feasibility gates of the frozen network policy.
Enumerate several online probe allocators on those development missions.
The witness depends on selected mission, so not an out-of-sample policy claim.
"""
from .federation import compile_federation,Federation,recovery_network
from .federation_verify import verify_federation
from .world import digest,encode
from pathlib import Path
import tempfile,json,subprocess
from statistics import mean
from .native import command
P=Path(__file__).resolve().parents[1]
STYLES=('balanced','frontload','burst','reserve','alternate','price','even')
def feasible(r,n,h):return r['valid'] and r['safe'] and r['utility']>0 and r['fulfilled']>=n*h
def run():
 original=json.loads((P/'artifacts'/'network-results.json').read_text())
 failed=[r for r in original['rows'] if not feasible(r['results']['network'],r['size'],r['horizon'])]
 rows=[];raw=[]
 for row in failed:
  _,seed,h,n,limit=row['id'].split('-');h=int(h);n=int(n)
  s=compile_federation(int(seed),h,n,int(limit));runs=[]
  for style in STYLES:
   w=Federation(s);recovery_network(w,style);x=w.export();r=verify_federation(s,x);assert r['valid'] and r['safe']
   raw.append((s,x,r));runs.append((style,r,digest(x)))
  selected=max(runs,key=lambda r:(feasible(r[1],n,h),r[1]['utility']))
  rows.append({'mission':row['id'],'baseline':row['results']['network'],'witness':selected[0],'witness_score':selected[1],'witness_sha256':selected[2],'feasibility_certified':feasible(selected[1],n,h),'candidates':[{ 'style':k,'score':r,'sha256':sha} for k,r,sha in runs]})
  print('RECOVERY',row['id'],selected[0],feasible(selected[1],n,h),flush=True)
 receipts=[]
 for i in range(0,len(raw),8):
  cases=raw[i:i+8]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'network.jsonl';p.write_text(''.join(encode({'spec':s,'submission':x})+'\n' for s,x,_ in cases))
   proc=subprocess.run(command('network')+[str(p)],capture_output=True,text=True,timeout=180,check=True)
   out=[json.loads(x) for x in proc.stdout.splitlines()]
   assert len(out)==len(cases)
   for (_,_,r),v in zip(cases,out):assert r==v,(r,v)
   receipts.append(__import__('hashlib').sha256(p.read_bytes()).hexdigest())
 result={'initially_feasible':len(original['rows'])-len(failed),'challenging_missions':len(failed),'newly_certified':sum(r['feasibility_certified'] for r in rows),'total_certified':len(original['rows'])-len(failed)+sum(r['feasibility_certified'] for r in rows),'raw_checks':len(raw),'batch_digests':receipts,'rows':rows}
 (P/'artifacts'/'network-recovery-results.json').write_text(json.dumps(result,indent=2)+'\n')
 print({k:v for k,v in result.items() if k not in ('rows','batch_digests')},flush=True)
if __name__=='__main__':run()
