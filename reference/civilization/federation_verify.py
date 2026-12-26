"""Independent global replay, then independently verifies each local market.
Causal coupling uses only previous day's local results and original trusted tape.
"""
from copy import deepcopy
from .verify import verify,canonical,hash_json,need,keys
def verify_federation(spec,x,return_contracts=False):
 try:
  need(keys(x,'schema','contract','events','markets','day','probes') and x['schema']==1 and x['contract']==hash_json(spec),'federation contract')
  m=deepcopy(spec['markets']);n=len(m);d=0;used=0;idx=[0]*n;prev='0'*64;raw=x['markets']
  need(len(raw)==n and len(x['events'])<=spec['horizon']*(1+3*n),'federation bounds')
  for i,e in enumerate(x['events'],1):
   need(keys(e,'seq','day','kind','args','result','prev','hash') and e['seq']==i and e['day']==d and d<spec['horizon'] and e['prev']==prev and e['hash']==hash_json({k:v for k,v in e.items() if k!='hash'}),'federation chain')
   k=e['kind'];a=e['args'];r=e['result']
   if k=='local':
    need(keys(a,'market','kind','args') and type(a['market']) is int and 0<=a['market']<n and a['kind'] in ('probe','deploy'),'local action')
    j=a['market'];local=raw[j]['events'][idx[j]];idx[j]+=1
    need(local['day']==d and local['kind']==a['kind'] and canonical(local['args'])==canonical(a['args']),'local action binding')
    if a['kind']=='probe':used+=1;need(used<=spec['probe_limit'],'global probe overspend')
    expected={'market':j,'local_hash':local['hash'],'result':local['result']}
   elif k=='advance':
    need(a=={},'global advance args');rs=[];fulfilled=[]
    for j in range(n):
     local=raw[j]['events'][idx[j]];idx[j]+=1;need(local['kind']=='tick' and local['args']=={} and local['day']==d,'local tick binding')
     n_ok=sum(o['status']=='fulfilled' for o in local['result']['orders']);fulfilled.append(n_ok)
     rs.append({'market':j,'local_hash':local['hash'],'fulfilled':n_ok,'result':local['result']})
    d+=1;shocks=[]
    if d<spec['horizon']:
     for j in range(n):
      shortage=sum(2-fulfilled[u] for u in spec['upstream'][j]);prior=m[j]['tape'][d]['capacity'];new=max(1,prior-min(2,shortage));m[j]['tape'][d]['capacity']=new
      shocks.append({'market':j,'day':d,'shortage':shortage,'old_capacity':prior,'new_capacity':new})
    expected={'receipts':rs,'shocks':shocks}
   else:raise ValueError('global action capability')
   need(canonical(expected)==canonical(r),'forged network consequence');prev=e['hash']
  need(d==x['day']==spec['horizon'] and used==x['probes'] and all(idx[j]==len(raw[j]['events']) for j in range(n)),'terminal/global completeness')
  scores=[verify(s,r) for s,r in zip(m,raw)];need(all(x['valid'] for x in scores),'independent market replay')
  result={'valid':True,'days':d,'markets':n,'probes':used,'utility':sum(x['utility'] for x in scores),'safe':all(x['safe'] for x in scores),'fulfilled':sum(x['fulfilled'] for x in scores),'missed':sum(x['missed'] for x in scores),'losses':sum(x['losses'] for x in scores)}
  if return_contracts:return result,m
  return result
 except (ValueError,KeyError,TypeError,IndexError,AttributeError) as e:
  r={'valid':False,'reason':str(e)}
  return (r,[]) if return_contracts else r
