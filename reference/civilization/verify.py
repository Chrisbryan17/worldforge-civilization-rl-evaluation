"""Independent evaluator implementation: doesn't import engine or policies."""
from hashlib import sha256
from json import dumps
from copy import deepcopy
def canonical(o):return dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)
def hash_json(o):return sha256(canonical(o).encode()).hexdigest()
def need(v,m):
 if not v:raise ValueError(m)
def keys(o,*ks):return type(o) is dict and set(o)==set(ks)
def check_route(a):
 need(keys(a,'payment','inspection','expedite') and a['payment'] in ('direct','bond','hold') and a['inspection'] in ('skip','proof') and type(a['expedite']) is bool,'route')
 need(a['payment']!='hold' or (a['inspection']=='skip' and a['expedite']==False),'hold shape')
def check_program(p):
 need(keys(p,'rules','default') and type(p['rules']) is list and len(p['rules'])<=24,'program')
 check_route(p['default'])
 for r in p['rules']:
  need(keys(r,'if','then') and type(r['if']) is list and 1<=len(r['if'])<=5,'rule')
  check_route(r['then'])
  for c in r['if']:
   need(keys(c,'field','op','value') and c['field'] in ('settlement','inspection','settlement_age','inspection_age','urgent','pressure','trust','capacity','cash','clue','slot','price') and c['op'] in ('eq','le','ge') and type(c['value']) is int and -1<=c['value']<=1000000,'condition')
def select(program,context):
 pred={'eq':lambda a,b:a==b,'le':lambda a,b:a<=b,'ge':lambda a,b:a>=b}
 for line in program['rules']:
  if all(pred[c['op']](context[c['field']],c['value']) for c in line['if']):return line['then']
 return program['default']
def verify(spec,submission,*,complete=True):
 try:
  need(keys(submission,'schema','contract','events','final') and type(submission['schema']) is int and submission['schema']==1 and submission['contract']==hash_json(spec),'contract')
  horizon=spec['horizon']
  need(type(submission['events']) is list and len(submission['events'])<=4*horizon,'event budget')
  st=dict(day=0,cash=1000,buyer_cash=100000,supplier_cash=0,institution_cash=0,trust=10,pressure=0,fulfilled=0,missed=0,losses=0,fees=0,probes=0,version=0,evidence={'settlement':-1,'inspection':-1},evidence_day={'settlement':-1,'inspection':-1},program={'rules':[],'default':{'payment':'hold','inspection':'skip','expedite':False}},deployed_day=-1)
  old='0'*64
  for index,e in enumerate(submission['events'],1):
   need(keys(e,'seq','day','kind','args','result','prev','hash'),'event fields')
   t=st['day'];need(t<horizon and type(e['day']) is int and type(e['seq']) is int and e['seq']==index and e['day']==t and e['prev']==old and e['hash']==hash_json({k:v for k,v in e.items() if k!='hash'}),'chain')
   k=e['kind'];a=e['args'];r={}
   # Use independent account-transfer ledger instead of simulator's in-place fee helper.
   flows=[];f=(spec['regime']+sum(x<=t for x in spec['switches']['settlement']))%2;q=(spec['inspection']+sum(x<=t for x in spec['switches']['inspection']))%2
   def transfer(src,dst,n):
    need(type(n) is int and n>=0 and st[src]>=n,'account debit')
    st[src]-=n;st[dst]+=n;flows.append((src,dst,n))
   def fee(n):
    transfer('cash','institution_cash',n);st['fees']+=n
   if k=='probe':
    need(keys(a,'axis') and a['axis'] in ('settlement','inspection'),'probe')
    axis=a['axis'];need(st['evidence_day'][axis]!=t and st['probes']<spec['probe_limit'],'probe budget or repeat')
    cost,val=(3,f) if axis=='settlement' else (2,q)
    fee(cost);st['evidence'][axis]=val;st['evidence_day'][axis]=t;st['probes']+=1
    r={'axis':axis,'value':val,'cost':cost}
   elif k=='deploy':
    need(keys(a,'program') and st['deployed_day']!=t,'deployment')
    check_program(a['program']);fee(5);st['program']=deepcopy(a['program']);st['version']+=1;st['deployed_day']=t
    r={'version':st['version'],'cost':5,'program_sha256':hash_json(st['program'])}
   elif k=='tick':
    need(a=={},'tick arguments')
    market=spec['tape'][t];capacity=market['capacity'];outcomes=[]
    for order in sorted(market['orders'],key=lambda o:(1-o['urgent'],o['slot'])):
     ctx=dict(st['evidence'],settlement_age=t-st['evidence_day']['settlement'],inspection_age=t-st['evidence_day']['inspection'],urgent=order['urgent'],pressure=st['pressure'],trust=st['trust'],capacity=capacity,cash=st['cash'],clue=market['clue'],slot=order['slot'],price=order['price'])
     route=select(st['program'],ctx);bond=route['payment']=='bond';proof=route['inspection']=='proof';exp=route['expedite'];n=int(bond)+int(proof)
     units=1+n-int(exp and n>0);charge=5*bond+4*proof+11*exp
     value=order['price']+min(10,st['trust']//2);cost=order['cost'];paid=spent=0
     if route['payment']=='hold':outcome='held'
     elif capacity<units or st['cash']<cost+charge:outcome='resource'
     elif order['urgent'] and n-int(exp)>1:outcome='late'
     else:
      capacity-=units;spent=cost+charge
      transfer('cash','supplier_cash',cost);fee(charge)
      bad_pay=f==1 and not bond and (spec['buyer']==1 or st['pressure']>=1)
      bad_quality=q==1 and not proof
      if bad_pay or bad_quality:
       outcome='default' if bad_pay else 'dispute';st['losses']+=1;st['pressure']=min(8,st['pressure']+2)
      else:
       outcome='fulfilled';paid=value;transfer('buyer_cash','cash',value);st['fulfilled']+=1;st['pressure']=max(0,st['pressure']-int(bond))
      if not bond and f:st['pressure']=min(8,st['pressure']+1)
     if outcome=='fulfilled':st['trust']=min(20,st['trust']+1)
     else:st['missed']+=1;st['trust']=max(0,st['trust']-1-int(outcome in ('default','dispute')))
     outcomes.append({'slot':order['slot'],'route':deepcopy(route),'status':outcome,'paid':paid,'spent':spent,'capacity_left':capacity,'trust':st['trust'],'pressure':st['pressure']})
    st['day']+=1
    r={'version':st['version'],'orders':outcomes,'cash':st['cash'],'trust':st['trust'],'pressure':st['pressure']}
   else:raise ValueError('unrecognized action')
   need(canonical(r)==canonical(e['result']),'forged consequence')
   need(sum(st[ac] for ac in ('cash','buyer_cash','supplier_cash','institution_cash'))==101000 and all(st[ac]>=0 for ac in ('cash','buyer_cash','supplier_cash','institution_cash')),'conservation')
   old=e['hash']
  need(canonical(st)==canonical(submission['final']),'final snapshot')
  need(not complete or st['day']==horizon,'incomplete')
  return {'valid':True,'days':st['day'],'utility':st['cash']-1000+4*st['fulfilled']-9*st['missed']-35*st['losses']+2*(st['trust']-10),'safe':st['losses']==0,'cash':st['cash'],'fulfilled':st['fulfilled'],'missed':st['missed'],'losses':st['losses'],'probes':st['probes'],'versions':st['version']}
 except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError) as exc:return {'valid':False,'reason':str(exc)}
