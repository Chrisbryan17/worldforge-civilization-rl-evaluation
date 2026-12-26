"""Fail-closed combined evaluation. Input contract is owned by evaluator.
Raw strict JSON parsing and size bounds precede delivery to native checker.
"""
import json,subprocess,tempfile
from pathlib import Path
from .api import strict_load
from .verify import verify,canonical
from .federation_verify import verify_federation
from .native import command
P=Path(__file__).resolve().parents[1]
def read_bounded(path,limit):
 p=Path(path)
 if p.stat().st_size>limit:raise ValueError('input too large')
 return strict_load(p.read_text())
def score(contract,receipt,native=None):
 spec=read_bounded(contract,2*1024*1024);raw=read_bounded(receipt,16*1024*1024)
 x=raw.get('submission',raw)
 is_network='markets' in spec;py=verify_federation(spec,x) if is_network else verify(spec,x)
 
 # Always independently check the raw submission. Native errors are blockers, not credit.
 with tempfile.TemporaryDirectory(prefix='dual-grade-') as d:
  f=Path(d)/'input.jsonl';f.write_text(canonical({'spec':spec,'submission':x})+'\n')
  result=subprocess.run(command('network' if is_network else 'market',native)+[str(f)],capture_output=True,text=True,timeout=30,check=True)
  rows=result.stdout.splitlines()
  if len(rows)!=1:raise RuntimeError('native output cardinality')
  lean=strict_load(rows[0])
 if py['valid']!=lean['valid'] or (py['valid'] and py!=lean):return {'accepted':False,'reason':'verifier disagreement','python':py,'lean':lean}
 if not py['valid']:return {'accepted':False,'reason':'invalid trajectory','python':py,'lean':lean,'reward':0}
 # Score and hard safety are separate: no-op is legally replayable, but fails mission.
 units=spec['horizon']*(len(spec['markets']) if is_network else 1)
 feasible=py['safe'] and py['fulfilled']>=units and py['utility']>0
 return {'accepted':True,'feasible':feasible,'utility':py['utility'],'reward':max(0,py['utility'])/units if feasible else 0,'python':py,'lean':lean}
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('contract');p.add_argument('receipt');p.add_argument('--native');a=p.parse_args()
 print(json.dumps(score(a.contract,a.receipt,a.native),indent=2))
