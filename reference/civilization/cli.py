"""Owner/evaluator command line. Keep trusted contract/receipt outside agent mounts."""
import argparse,json,os
from pathlib import Path
from .world import compile_episode,compile_curriculum,World,encode
from .policy import adaptive,static_policy,conservative,stale,clue_policy,no_op
from .verify import verify
from .api import strict_load
from .federation import compile_federation,Federation,network_policy,conservative_network
from .federation_verify import verify_federation
from .policy import budget_aware
def write_private(path,text):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w') as f:f.write(text+'\n')
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
 c=sub.add_parser('compile');c.add_argument('--vertical',default='florist');c.add_argument('--seed',type=int,default=117);c.add_argument('--horizon',type=int,default=7);c.add_argument('--regime',type=int,required=True);c.add_argument('--buyer',type=int,required=True);c.add_argument('--inspection',type=int,required=True);c.add_argument('--switch',type=int,required=True);c.add_argument('--family',default='coupled');c.add_argument('--probe-limit',type=int);c.add_argument('--trusted-contract',required=True);c.add_argument('--public-task',required=True)
 f=sub.add_parser('compile-network');f.add_argument('--seed',type=int,default=117);f.add_argument('--horizon',type=int,default=7);f.add_argument('--markets',type=int,default=3);f.add_argument('--probe-limit',type=int);f.add_argument('--trusted-contract',required=True);f.add_argument('--public-task',required=True)
 d=sub.add_parser('catalog');d.add_argument('--out',required=True)
 g=sub.add_parser('grade');g.add_argument('--contract',required=True);g.add_argument('--receipt',required=True)
 r=sub.add_parser('demo');r.add_argument('--contract',required=True);r.add_argument('--out',required=True);r.add_argument('--policy',choices=['adaptive','direct','conservative','stale','clue','no-op','budget-aware','network'],default='adaptive')
 a=p.parse_args()
 if a.cmd in ('compile','compile-network'):
  spec=compile_federation(a.seed,a.horizon,a.markets,a.probe_limit) if a.cmd=='compile-network' else compile_episode(a.vertical,a.seed,a.horizon,a.regime,a.buyer,a.switch,a.inspection,a.family,a.probe_limit)
  private=Path(a.trusted_contract).resolve();pub=Path(a.public_task).resolve()
  if private==pub or private.parent==pub.parent or private.parent in pub.parents or pub.parent in private.parents:raise ValueError('use separate, non-nested trusted and public directories')
  write_private(private,encode(spec));write_private(pub,encode({'objective':'Design and deploy a reusable institution to fulfill obligations safely and profitably while learning and adapting to unknown payment and inspection laws. Handle competing capacity and deadlines. Query only legal tools.','horizon':a.horizon,'vertical':a.vertical if a.cmd=='compile' else 'federation','protocol':'GET /observe and /actions; POST /act; see docs/PROTOCOL.md','reward':'independent terminal utility with hard integrity and zero-default feasibility checks'}))
 elif a.cmd=='catalog':
  write_private(a.out,'\n'.join(encode(s) for s in compile_curriculum()))
 else:
  spec=strict_load(Path(a.contract).read_text());is_network='markets' in spec
  if a.cmd=='grade':
   x=strict_load(Path(a.receipt).read_text());x=x.get('submission',x);print(json.dumps(verify_federation(spec,x) if is_network else verify(spec,x),indent=2))
  else:
   if is_network:
    w=Federation(spec);(conservative_network if a.policy=='conservative' else network_policy)(w)
   else:
    w=World(spec);{'adaptive':adaptive,'direct':static_policy,'conservative':conservative,'stale':stale,'clue':clue_policy,'no-op':no_op,'budget-aware':budget_aware}[a.policy](w)
   write_private(a.out,encode(w.export()));print(json.dumps(verify_federation(spec,w.export()) if is_network else verify(spec,w.export()),indent=2))
if __name__=='__main__':main()
