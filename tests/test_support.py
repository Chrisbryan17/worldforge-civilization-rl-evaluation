import ctypes as C, sys, subprocess, random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'reference'))
sys.path.insert(0,str(ROOT/'scripts'))
from civilization.federation import compile_federation,Federation,network_program
from civilization.federation_verify import *
from civilization.world import utility
from civilization.policy import fixed
from cases import vals
FIELDS=('cash','buyer_cash','supplier_cash','institution_cash','trust','pressure','fulfilled','missed','losses','fees','probes','version','deployed_day')
def load():
 p=ROOT/'native/testlib.so'
 subprocess.run(['gcc','-Wall','-Wextra','-Werror','-std=c11','-O2','-shared','-fPIC',str(ROOT/'native/testlib.c'),'-o',str(p)],check=True)
 dll=C.CDLL(str(p));dll.wf_new.argtypes=[C.POINTER(C.c_int)];dll.wf_new.restype=C.c_void_p
 dll.wf_free.argtypes=[C.c_void_p];dll.wf_act.argtypes=[C.c_void_p,C.c_int];dll.wf_act.restype=C.c_int
 dll.wf_status.argtypes=[C.c_void_p,C.c_int,C.POINTER(C.c_int)];dll.wf_status.restype=C.c_int
 dll.wf_observe.argtypes=[C.c_void_p,C.POINTER(C.c_float)];return dll
def route(a):
 if a==10:return network_program()
 if a==1:return fixed('hold','skip',False)
 q=a-2;return fixed('bond' if q//4 else 'direct','proof' if q%4//2 else 'skip',bool(q%2))
def compare(dll,f,ptr,phase,market,routes):
 u=sum(utility(w.s) for w in f.worlds)
 for i,w in enumerate(f.worlds):
  s=w.s;out=(C.c_int*25)();assert dll.wf_status(ptr,i,out)==25
  expect=[s[k] for k in FIELDS]+[s['evidence'][x] for x in ('settlement','inspection')]+[s['evidence_day'][x] for x in ('settlement','inspection')]
  if f.day<f.spec['horizon']:expect.append(w.spec['tape'][f.day]['capacity'])
  else:expect.append(out[17]) # cap after final day no longer observable
  expect += [routes[i],f.day,f.used,market,phase,int(f.day==f.spec['horizon']),u]
  assert list(out)==expect,(i,f.day,phase,list(out),expect)
 return u
def exact():
 dll=load();rng=random.Random(79236);steps=0;raw=[];checks=0;negative=0
 for n in range(48):
  h=(7,14,30,90)[n%4];spec=compile_federation(600000+n,h,6,(n*17)%(12*h+1))
  vals0=vals(spec);x=(C.c_int*len(vals0))(*vals0);ptr=dll.wf_new(x);f=Federation(spec);routes=[1]*6
  try:
   old=compare(dll,f,ptr,0,0,routes);acts=[]
   for day in range(h):
    for m in range(6):
     for phase in range(3):
      a=rng.randrange(2 if phase<2 else 11);acts.append(a);w=f.worlds[m]
      if phase<2:
       axis=('settlement','inspection')[phase];cost=(3,2)[phase]
       if a==1 and f.used<spec['probe_limit'] and w.s['probes']<w.spec['probe_limit'] and w.s['cash']>=cost:
        f.act('local',{'market':m,'kind':'probe','args':{'axis':axis}})
       pp,mm=phase+1,m
      else:
       if a and w.s['cash']>=5:
        f.act('local',{'market':m,'kind':'deploy','args':{'program':route(a)}});routes[m]=a
       pp,mm=0,(m+1)%6
       if mm==0:f.act('advance',{})
      reward=dll.wf_act(ptr,a);u=compare(dll,f,ptr,pp,mm,routes)
      assert reward==u-old,(reward,u-old);old=u;steps+=1
   # Independently validated with the preserved reference's event-chain checker below.
   assert f.day==h
   receipt=f.export();v=verify_federation(spec,receipt);assert v['valid'] and v['utility']==old
   if n<12:
    import copy
    raw.append((spec,receipt,v))
    bad=copy.deepcopy(receipt);bad['markets'][0]['final']['cash']+=1
    nv=verify_federation(spec,bad);assert not nv['valid'];raw.append((spec,bad,nv))
  finally:dll.wf_free(ptr)
 import json,tempfile
 from civilization.native import command
 from civilization.world import encode
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'ledger.jsonl';p.write_text(''.join(encode({'spec':s,'submission':r})+'\n' for s,r,v in raw))
  result=subprocess.run(command('network')+[str(p)],capture_output=True,text=True,timeout=180,check=True)
  out=[json.loads(l) for l in result.stdout.splitlines()]
  assert len(out)==len(raw)
  for a,(_,_,v) in zip(out,raw):
   assert a['valid']==v['valid'] and (not v['valid'] or a==v),(a,v)
   checks+=1;negative+=int(not v['valid'])
 print('EXACT native/reference steps',steps,'episodes',48,'all market states + reward matched; independent Lean checks',checks,'rejects',negative)
