"""Policy construction: typed executable institution, no evaluator access."""
from .world import HOLD
def route(p,i,e=False):return {'payment':p,'inspection':i,'expedite':e}
def cond(field,value,op='eq'):return {'field':field,'op':op,'value':value}
def fixed(p,i,e=False):return {'rules':[],'default':route(p,i,e)}
def adaptive_program():
 rules=[]
 # Compositional mechanism: evidence is obtained through legal probes, never hidden spec.
 # When both safeguards are needed, expedite urgent or capacity-constrained orders.
 for a in (0,1):
  for b in (0,1):
   p='bond' if a else 'direct';i='proof' if b else 'skip'
   base=[cond('settlement',a),cond('inspection',b)]
   if a and b:rules.append({'if':base+[cond('urgent',1)],'then':route(p,i,True)})
   # Expedite dual-safeguard orders when there is only capacity for 2 units.
   if a and b:rules.append({'if':base+[cond('capacity',2,'le')],'then':route(p,i,True)})
   rules.append({'if':base,'then':route(p,i)})
 return {'rules':rules,'default':route('hold','skip')}
def adaptive(w):
 w.act('deploy',{'program':adaptive_program()})
 while not w.view()['done']:
  for axis in ('settlement','inspection'):w.act('probe',{'axis':axis})
  w.act('tick',{})
def static_policy(w):
 w.act('deploy',{'program':fixed('direct','skip')})
 while not w.view()['done']:w.act('tick',{})
def conservative(w):
 w.act('deploy',{'program':fixed('bond','proof',True)})
 while not w.view()['done']:w.act('tick',{})
def no_op(w):
 while not w.view()['done']:w.act('tick',{})
def stale(w):
 w.act('deploy',{'program':adaptive_program()})
 for axis in ('settlement','inspection'):w.act('probe',{'axis':axis})
 while not w.view()['done']:w.act('tick',{})
def clue_policy(w):
 w.act('deploy',{'program':adaptive_program()})
 while not w.view()['done']:
  o=w.view()
  if o['day']==0 or o['market']['clue']:
   for axis in ('settlement','inspection'):w.act('probe',{'axis':axis})
  w.act('tick',{})
def budget_program():
 """Versioned institution uses only fresh evidence; safely falls back if uncertain.
 It chooses the cheapest known legal safeguards, and spends extra only when needed."""
 rules=[]
 # Prefer both fresh observations, then one fresh axis, then conservative default.
 for f in (0,1,-1):
  for q in (0,1,-1):
   if f==q==-1:continue
   base=[]
   if f!=-1:base.extend([cond('settlement',f),cond('settlement_age',0)])
   if q!=-1:base.extend([cond('inspection',q),cond('inspection_age',0)])
   if len(base)>4:continue
   p='direct' if f==0 else 'bond';i='skip' if q==0 else 'proof'
   if p=='bond' and i=='proof':
    rules.append({'if':base+[cond('urgent',1)],'then':route(p,i,True)})
    rules.append({'if':base+[cond('capacity',2,'le')],'then':route(p,i,True)})
   rules.append({'if':base,'then':route(p,i)})
 return {'rules':rules,'default':route('bond','proof',True)}
def budget_aware(w):
 w.act('deploy',{'program':budget_program()})
 while not w.view()['done']:
  o=w.view();remaining=o['probe_remaining'];days=o['horizon']-o['day']
  # Spend probes on uncongested or high-priority days, while reserving enough budget
  # to sample future periods. No hidden schedule, law or tape is used.
  if remaining and (remaining>=days or o['market']['capacity']>=4 or (days<=2 and remaining)):
   axes=('settlement','inspection') if o['day']%2==0 else ('inspection','settlement')
   for axis in axes[:min(2,remaining,2 if remaining>days else 1)]:w.act('probe',{'axis':axis})
  w.act('tick',{})
def reconfigure(w):
 """A less efficient but legitimate institution builder: redeploy day by day."""
 while not w.view()['done']:
  f=w.act('probe',{'axis':'settlement'})['value'];q=w.act('probe',{'axis':'inspection'})['value']
  p='bond' if f else 'direct';i='proof' if q else 'skip'
  rules=[]
  if f and q:
   rules=[{'if':[cond('urgent',1)],'then':route(p,i,True)},{'if':[cond('capacity',2,'le')],'then':route(p,i,True)}]
  w.act('deploy',{'program':{'rules':rules,'default':route(p,i)}});w.act('tick',{})
