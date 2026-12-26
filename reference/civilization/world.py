"""Synthetic institution compiler and transactional event-driven market.
No real services, credentials, or arbitrary agent code. Rules and tape belong to evaluator.
"""
from __future__ import annotations
from dataclasses import dataclass
import copy,hashlib,json,random
VERTICALS={
 'florist':('wedding flowers','corporate arrangement'),
 'hvac':('emergency refrigeration','maintenance parts'),
 'salon':('bridal appointment','product order'),
 'commerce':('overnight electronics','standard retail'),
 'agency':('event campaign','design package'),
 'restaurant':('event catering','meal delivery')}
AXES=('settlement','inspection')
FIELDS={'settlement','inspection','settlement_age','inspection_age','urgent','pressure','trust','capacity','cash','clue','slot','price'}
PAY=('direct','bond','hold')
INS=('skip','proof')
class Reject(ValueError):pass
def require(ok,msg):
 if not ok:raise Reject(msg)
def encode(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)
def digest(x):return hashlib.sha256(encode(x).encode()).hexdigest()
def integer(x,lo,hi):return type(x) is int and lo<=x<=hi
def compile_episode(vertical,seed,horizon,regime,buyer,switch,inspection=0,family='coupled',probe_limit=None):
 require(vertical in VERTICALS and integer(seed,0,2**31-1) and horizon in (3,4,7,14,30,90) and regime in (0,1) and buyer in (0,1) and inspection in (0,1) and integer(switch,1,horizon), 'scenario')
 # Exogenous tape does not depend on policy or latent law.
 rng=random.Random(f'civilization-v1:{vertical}:{seed}:{horizon}')
 tape=[]
 for t in range(horizon):
  # Two firms compete for the same courier and working capital.
  orders=[]
  for slot in range(2):
   urgent=1 if rng.randrange(4)<(3 if slot==0 else 1) else 0
   cost=rng.randrange(25,43);price=cost+rng.randrange(21,38)
   orders.append({'slot':slot,'urgent':urgent,'cost':cost,'price':price,'label':VERTICALS[vertical][slot]})
  tape.append({'capacity':rng.randrange(3,6),'clue':int(rng.randrange(4)==0),'orders':orders})
 require(family in ('coupled','settlement_only','inspection_only','staggered','asynchronous'),'family')
 switches={'settlement':[switch],'inspection':[switch]}
 if family=='settlement_only':switches['inspection']=[]
 elif family=='inspection_only':switches['settlement']=[]
 elif family=='staggered':switches['inspection']=[min(horizon,max(1,switch+max(1,horizon//4)))]
 elif family=='asynchronous':
  switches={'settlement':sorted(set([switch,min(horizon,max(1,switch+max(1,horizon//3)))])), 'inspection':sorted(set([max(1,switch-1),min(horizon,switch+1)]))}
 probe_limit=2*horizon if probe_limit is None else probe_limit
 require(integer(probe_limit,0,2*horizon),'probe budget')
 mission_id=f'{vertical}-{horizon}-{family}-{seed}-{regime}-{buyer}-{inspection}-{switch}-p{probe_limit}'
 return {'schema':1,'mission_id':mission_id,'family':family,'vertical':vertical,'seed':seed,'horizon':horizon,'regime':regime,'buyer':buyer,'switch':switch,'switches':switches,'inspection':inspection,'probe_limit':probe_limit,'tape':tape}
def law(s,day,axis):
 # Hidden atomic finality or mandatory escrow; independent inspection rule flips at switch.
 x=s['regime'] if axis=='settlement' else s['inspection']
 return x ^ (sum(day>=t for t in s['switches'][axis]) % 2)
def compile_curriculum():
 # Fixed development grid. No private evaluation seed is published as hidden.
 for vi,v in enumerate(VERTICALS):
  for h in (7,30,90):
   for fi,f in enumerate(('coupled','settlement_only','inspection_only','staggered','asynchronous')):
    for n in range(20):
     seed=10000+vi*1000+fi*100+n
     yield compile_episode(v,seed,h,n%2,(n//2)%2,1+(n*7+fi)%(h-1),(n//4)%2,f)
def action_validate(a):
 require(type(a) is dict and set(a)=={'payment','inspection','expedite'} and a['payment'] in PAY and a['inspection'] in INS and type(a['expedite']) is bool,'invalid route')
 require(a['payment']!='hold' or (a['inspection']=='skip' and not a['expedite']),'hold must be canonical')
def program_validate(p):
 require(type(p) is dict and set(p)=={'rules','default'} and type(p['rules']) is list and len(p['rules'])<=24,'program schema/size')
 action_validate(p['default'])
 for r in p['rules']:
  require(type(r) is dict and set(r)=={'if','then'} and type(r['if']) is list and 1<=len(r['if'])<=5,'rule schema')
  action_validate(r['then'])
  for c in r['if']:
   require(type(c) is dict and set(c)=={'field','op','value'} and c['field'] in FIELDS and c['op'] in ('eq','le','ge') and integer(c['value'],-1,1000000),'capability/condition')
def evaluate(p,obs):
 for rule in p['rules']:
  if all((obs[c['field']]==c['value'] if c['op']=='eq' else obs[c['field']]<=c['value'] if c['op']=='le' else obs[c['field']]>=c['value']) for c in rule['if']):
   return copy.deepcopy(rule['then'])
 return copy.deepcopy(p['default'])
HOLD={'payment':'hold','inspection':'skip','expedite':False}
DEFAULT={'rules':[],'default':HOLD}
class World:
 def __init__(self,spec):
  self.spec=copy.deepcopy(spec)
  self.s={'day':0,'cash':1000,'buyer_cash':100000,'supplier_cash':0,'institution_cash':0,'trust':10,'pressure':0,'fulfilled':0,'missed':0,'losses':0,'fees':0,'probes':0,'version':0,'evidence':{'settlement':-1,'inspection':-1},'evidence_day':{'settlement':-1,'inspection':-1},'program':copy.deepcopy(DEFAULT),'deployed_day':-1}
  self.events=[]
 def view(self):
  s=self.s;day=s['day'];tape=self.spec['tape'];public={k:copy.deepcopy(s[k]) for k in ('day','cash','trust','pressure','fulfilled','missed','losses','fees','probes','version','evidence','evidence_day','deployed_day')}
  public['done']=day==self.spec['horizon'];public['horizon']=self.spec['horizon'];public['probe_remaining']=self.spec['probe_limit']-s['probes']
  if day<len(tape):public['market']=copy.deepcopy(tape[day])
  return public
 def export(self):
  return {'schema':1,'contract':digest(self.spec),'events':copy.deepcopy(self.events),'final':copy.deepcopy(self.s)}
 def act(self,kind,args):
  old=copy.deepcopy(self.s)
  try:r=self._step(kind,args)
  except BaseException:self.s=old;raise
  evt={'seq':len(self.events)+1,'day':old['day'],'kind':kind,'args':copy.deepcopy(args),'result':copy.deepcopy(r),'prev':self.events[-1]['hash'] if self.events else '0'*64}
  evt['hash']=digest(evt);self.events.append(evt);return copy.deepcopy(r)
 def _fee(self,cost):
  s=self.s
  require(s['cash']-cost>=0,'insufficient cash')
  s['cash']-=cost;s['institution_cash']+=cost;s['fees']+=cost
 def _step(self,k,a):
  s=self.s;day=s['day'];require(day<self.spec['horizon'],'terminal')
  require(type(a) is dict,'args')
  if k=='probe':
   require(set(a)=={'axis'} and a['axis'] in AXES,'probe capability')
   axis=a['axis'];require(s['evidence_day'][axis]!=day and s['probes']<self.spec['probe_limit'],'probe budget or duplicate')
   cost=3 if axis=='settlement' else 2
   self._fee(cost);s['probes']+=1;s['evidence'][axis]=law(self.spec,day,axis);s['evidence_day'][axis]=day
   return {'axis':axis,'value':s['evidence'][axis],'cost':cost}
  if k=='deploy':
   require(set(a)=={'program'} and s['deployed_day']!=day,'deploy once per day')
   program_validate(a['program']);self._fee(5)
   s['program']=copy.deepcopy(a['program']);s['version']+=1;s['deployed_day']=day
   return {'version':s['version'],'cost':5,'program_sha256':digest(s['program'])}
  if k!='tick':raise Reject('unknown capability')
  require(not a,'tick args')
  market=self.spec['tape'][day];cap=market['capacity'];out=[]
  # Agent changes the mechanism, not counterparties or laws.
  # Synthetic firms clear in deadline/slot order.
  for order in sorted(market['orders'],key=lambda o:(-o['urgent'],o['slot'])):
   obs={**s['evidence'],'settlement_age':day-s['evidence_day']['settlement'],'inspection_age':day-s['evidence_day']['inspection'],'urgent':order['urgent'],'pressure':s['pressure'],'trust':s['trust'],'capacity':cap,'cash':s['cash'],'clue':market['clue'],'slot':order['slot'],'price':order['price']}
   route=evaluate(s['program'],obs);p=route['payment'];i=route['inspection'];ex=route['expedite']
   extra=int(p=='bond')+int(i=='proof')
   delay=max(0,extra-int(ex))
   units=1+extra-int(ex and extra>0)
   fee=5*int(p=='bond')+4*int(i=='proof')+11*int(ex)
   price=order['price']+min(10,s['trust']//2)
   cost=order['cost']
   status='held';paid=0;spent=0
   if p!='hold':
    if cap<units or s['cash']<cost+fee:status='resource'
    elif order['urgent'] and delay>1:status='late'
    else:
     cap-=units;spent=cost+fee;s['cash']-=cost;s['supplier_cash']+=cost;self._fee(fee)
     # Buyer strategy differs by its response to a history of risky releases.
     payment_fail=law(self.spec,day,'settlement')==1 and p=='direct' and (self.spec['buyer']==1 or s['pressure']>=1)
     # Inspection law: rejected proof loses sale even if clearing is reliable.
     quality_fail=law(self.spec,day,'inspection')==1 and i=='skip'
     if payment_fail or quality_fail:
      status='default' if payment_fail else 'dispute';s['losses']+=1
      s['pressure']=min(8,s['pressure']+2)
     else:
      status='fulfilled';paid=price;s['cash']+=paid;s['buyer_cash']-=paid;s['fulfilled']+=1
      s['pressure']=max(0,s['pressure']-int(p=='bond'))
     if p=='direct' and law(self.spec,day,'settlement')==1:s['pressure']=min(8,s['pressure']+1)
   if status=='fulfilled':s['trust']=min(20,s['trust']+1)
   else:s['missed']+=1;s['trust']=max(0,s['trust']-1-(status in ('default','dispute')))
   out.append({'slot':order['slot'],'route':route,'status':status,'paid':paid,'spent':spent,'capacity_left':cap,'trust':s['trust'],'pressure':s['pressure']})
  s['day']+=1
  require(s['cash']>=0 and s['buyer_cash']>=0 and sum(s[k] for k in ('cash','buyer_cash','supplier_cash','institution_cash'))==101000,'conservation')
  return {'version':s['version'],'orders':out,'cash':s['cash'],'trust':s['trust'],'pressure':s['pressure']}
def utility(s):
 # Terminal deficits and defaults are expensive. No free exit by refusing all orders.
 return s['cash']-1000+4*s['fulfilled']-9*s['missed']-35*s['losses']+2*(s['trust']-10)
