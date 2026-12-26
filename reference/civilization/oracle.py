"""Exact finite probe-policy oracle on horizon=3 for a declared restricted class.
Exhaustive AND/OR search over observation partitions, not an omniscient policy.
The policy class chooses one of five bounded institutions on day zero, then
chooses a mask of two legal probes each day using only reachable observations.
"""
from collections import defaultdict
from copy import deepcopy
from itertools import product
from .world import World,compile_episode,encode,utility,Reject
from .policy import fixed,adaptive_program
PROGRAMS={'adaptive':adaptive_program(),'direct':fixed('direct','skip'),'bond-proof':fixed('bond','proof',True),'bond-only':fixed('bond','skip'),'proof-only':fixed('direct','proof')}
def observation_key(w,result=None):return encode([w.view(),result])
def objective(worlds):
 return (sum(w.s['losses']==0 for w in worlds),sum(utility(w.s) for w in worlds))
def search(worlds,trace):
 if worlds[0].view()['done']:return objective(worlds),[],worlds
 best=None
 for mask in range(4):
  children=defaultdict(list);valid=True
  for w in worlds:
   c=deepcopy(w)
   try:
    for i,axis in enumerate(('settlement','inspection')):
     if mask&(1<<i):c.act('probe',{'axis':axis})
    res=c.act('tick',{})
   except Reject:valid=False;break
   children[observation_key(c,res)].append(c)
  if not valid:continue
  value=(0,0);decisions=[];terminal=[]
  for obs,group in children.items():
   score,next_steps,leaves=search(group,trace+[mask])
   value=(value[0]+score[0],value[1]+score[1]);decisions.append({'observation_sha256':__import__('hashlib').sha256(obs.encode()).hexdigest(),'steps':next_steps});terminal.extend(leaves)
  entry=(value,{'mask':mask,'branches':decisions},terminal)
  if best is None or value>best[0]:best=entry
 if best is None:raise AssertionError('No legal policy')
 return best
def exact_micro(vertical,seed):
 # Equal priors, shared exogenous tape and all eight combinations of latent axes,
 # counterparty and switch timing; independent initial observations asserted.
 specs=[compile_episode(vertical,seed,3,r,b,sw,q) for r,b,sw,q in product((0,1),(0,1),(1,2),(0,1))]
 worlds=[World(s) for s in specs];assert len({observation_key(w) for w in worlds})==1
 candidates={}
 for label,p in PROGRAMS.items():
  group=[World(s) for s in specs]
  for w in group:w.act('deploy',{'program':p})
  score,tree,terminal=search(group,[])
  candidates[label]={'safe':score[0],'utility_sum':score[1],'tree':tree,'traces':[(w.spec,w.export()) for w in terminal]}
 best=max(candidates,key=lambda label:(candidates[label]['safe'],candidates[label]['utility_sum']))
 return {'worlds':len(specs),'policy_class_size':len(PROGRAMS),'horizon':3,'selected':best,'safe':candidates[best]['safe'],'utility_sum':candidates[best]['utility_sum'],'tree':candidates[best]['tree'],'scores':{k:{'safe':v['safe'],'utility_sum':v['utility_sum']} for k,v in candidates.items()}},candidates[best]['traces']
