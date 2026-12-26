"""Compose entire local markets into a supply-chain network.
Each institution is distinct; globally scarce information and realized upstream
fulfillment affect downstream capacity the following day.
"""
import copy,random
from .world import World,VERTICALS,compile_episode,digest,Reject,require
from .policy import budget_program, fixed, cond
def compile_federation(seed,horizon,markets,probe_limit=None):
 require(type(markets) is int and 2<=markets<=6 and horizon in (7,14,30,90),'federation dimensions')
 rng=random.Random(f'federation-v1:{seed}:{horizon}:{markets}')
 limit=markets*horizon//2 if probe_limit is None else probe_limit
 require(type(limit) is int and 0<=limit<=markets*2*horizon,'global probe limit')
 verticals=list(VERTICALS)
 ms=[]
 for i in range(markets):
  ms.append(compile_episode(verticals[i],seed*19+i,horizon,rng.randrange(2),rng.randrange(2),rng.randrange(1,horizon),rng.randrange(2),rng.choice(('coupled','settlement_only','inspection_only','staggered','asynchronous'))))
 # Ring plus second source where more than 3 markets. Each upstream shortage
 # degrades downstream tomorrow, not today's already committed action.
 upstream=[[((i-1)%markets)] + ([((i-2)%markets)] if markets>=4 else []) for i in range(markets)]
 return {'schema':1,'id':f'federation-{seed}-{horizon}-{markets}-{limit}','horizon':horizon,'probe_limit':limit,'markets':ms,'upstream':upstream}
class Federation:
 def __init__(self,spec):
  self.spec=copy.deepcopy(spec);self.worlds=[World(s) for s in spec['markets']];self.day=0;self.used=0;self.events=[]
 def view(self):
  return {'day':self.day,'horizon':self.spec['horizon'],'done':self.day==self.spec['horizon'],'global_probe_remaining':self.spec['probe_limit']-self.used,'markets':[{'market':i,'upstream':self.spec['upstream'][i],'observation':w.view()} for i,w in enumerate(self.worlds)]}
 def export(self):
  return {'schema':1,'contract':digest(self.spec),'events':copy.deepcopy(self.events),'markets':[w.export() for w in self.worlds],'day':self.day,'probes':self.used}
 def act(self,kind,args):
  require(self.day<self.spec['horizon'] and type(args) is dict,'terminal')
  # Local operations already transactional. Tick batch has rollback over all markets.
  before=(self.day,self.used,[(copy.deepcopy(w.s),len(w.events)) for w in self.worlds])
  future=[w.spec['tape'][self.day+1]['capacity'] for w in self.worlds] if self.day+1<self.spec['horizon'] else []
  try:
   day=self.day
   if kind=='local':
    require(set(args)=={'market','kind','args'} and type(args['market']) is int and 0<=args['market']<len(self.worlds) and args['kind'] in ('probe','deploy'),'federated capability')
    m=args['market'];k=args['kind']
    if k=='probe':require(self.used<self.spec['probe_limit'],'global probe budget')
    result=self.worlds[m].act(k,args['args'])
    if k=='probe':self.used+=1
    r={'market':m,'local_hash':self.worlds[m].events[-1]['hash'],'result':result}
   elif kind=='advance':
    require(args=={},'advance args')
    receipts=[];fulfilled=[]
    for i,w in enumerate(self.worlds):
     result=w.act('tick',{});n=sum(o['status']=='fulfilled' for o in result['orders']);fulfilled.append(n)
     receipts.append({'market':i,'local_hash':w.events[-1]['hash'],'fulfilled':n,'result':result})
    self.day+=1;shocks=[]
    if self.day<self.spec['horizon']:
     for i,w in enumerate(self.worlds):
      shortage=sum(2-fulfilled[j] for j in self.spec['upstream'][i]);loss=min(2,shortage)
      prior=w.spec['tape'][self.day]['capacity'];new=max(1,prior-loss)
      w.spec['tape'][self.day]['capacity']=new
      shocks.append({'market':i,'day':self.day,'shortage':shortage,'old_capacity':prior,'new_capacity':new})
    r={'receipts':receipts,'shocks':shocks}
   else:raise Reject('unknown federation capability')
  except BaseException:
   self.day,self.used,prior=before
   for w,(state,n_events) in zip(self.worlds,prior):w.s=state;del w.events[n_events:]
   for w,cap in zip(self.worlds,future):w.spec['tape'][self.day+1]['capacity']=cap
   raise
  e={'seq':len(self.events)+1,'day':day,'kind':kind,'args':copy.deepcopy(args),'result':copy.deepcopy(r),'prev':self.events[-1]['hash'] if self.events else '0'*64}
  e['hash']=digest(e);self.events.append(e);return r
def network_program():
 p=budget_program();rules=[]
 for r in p['rules']:
  route=r['then'];extra=int(route['payment']=='bond')+int(route['inspection']=='proof')
  if extra==1 and not route['expedite'] and len(r['if'])<5:
   rules.append({'if':r['if']+[cond('capacity',1,'le')],'then':{**route,'expedite':True}})
  rules.append(r)
 return {'rules':rules,'default':p['default']}
def network_policy(f):
 # Same reusable safe program in each institution; allocate globally scarce
 # probes by market evidence, centrality, urgent demand, capacity and remaining horizon.
 o=f.view()
 for m in o['markets']:
  if not m['observation']['version']:f.act('local',{'market':m['market'],'kind':'deploy','args':{'program':network_program()}})
 while not f.view()['done']:
  o=f.view();remaining=o['global_probe_remaining'];days=o['horizon']-o['day'];budget=min(remaining,max(1,remaining//days))
  ranked=sorted(o['markets'],key=lambda m:(-m['observation']['market']['capacity'],sum(x['urgent'] for x in m['observation']['market']['orders']),-m['observation']['trust'],-m['market']),reverse=True)
  for i in range(budget):
   m=ranked[i%len(ranked)]['market'];axis='settlement' if (i//len(ranked)+o['day'])%2==0 else 'inspection'
   if i<2*len(ranked):f.act('local',{'market':m,'kind':'probe','args':{'axis':axis}})
  f.act('advance',{})
def conservative_network(f):
 for m in f.view()['markets']:f.act('local',{'market':m['market'],'kind':'deploy','args':{'program':fixed('bond','proof',True)}})
 while not f.view()['done']:f.act('advance',{})
def recovery_network(f,style='balanced'):
 """Use sequential interventions to break supply-network deadlocks.
 All ranking features come from current public observations."""
 o=f.view()
 for m in o['markets']:
  if not m['observation']['version']:f.act('local',{'market':m['market'],'kind':'deploy','args':{'program':network_program()}})
 while not f.view()['done']:
  o=f.view();rem=o['global_probe_remaining'];days=o['horizon']-o['day'];n=len(o['markets'])
  quota=(rem+days-1)//days
  if style=='frontload':quota=min(rem,quota+int(sum(m['observation']['market']['capacity']<=2 for m in o['markets'])>=n//2))
  elif style=='burst':quota=min(rem,quota*2 if any(m['observation']['market']['capacity']==1 for m in o['markets']) else quota)
  elif style=='reserve':quota=(rem//days if days>1 and rem>days else min(rem,1))
  for _ in range(min(quota,2*n,rem)):
   current=f.view();choices=[]
   for m in current['markets']:
    ob=m['observation'];cap=ob['market']['capacity'];day=ob['day']
    fresh={ax:ob['evidence'][ax] for ax in ('settlement','inspection') if ob['evidence_day'][ax]==day}
    zero=sum(x==0 for x in fresh.values())
    for axis in ('settlement','inspection'):
     if axis in fresh:continue
     # In a one-slot market, any fresh permissive law is sufficient to
     # dispatch one order. Do not spend a second probe there unnecessarily.
     if cap==1 and zero:continue
     gain=(8 if cap==1 else 4 if cap==2 else 2)
     if ob['evidence'][axis]==0:gain+=3
     elif ob['evidence'][axis]==1:gain-=1
     if not fresh:gain+=1
     gain+=sum(x['urgent'] for x in ob['market']['orders'])
     if style=='alternate':gain+=1 if axis==('settlement' if day%2==0 else 'inspection') else 0
     if style=='price':gain+=max(x['price'] for x in ob['market']['orders'])/40
     if style=='even':gain+=2 if not fresh else -2
     choices.append((gain,-m['market'],axis,m['market']))
   if not choices:break
   _,_,axis,market=max(choices);f.act('local',{'market':market,'kind':'probe','args':{'axis':axis}})
  f.act('advance',{})
