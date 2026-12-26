import ctypes as C,sys,random,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'reference'));sys.path.insert(0,str(R/'scripts'))
from civilization.federation import compile_federation,Federation
from civilization.federation_verify import verify_federation
from civilization.world import utility
from cases import vals
from evaluate_scheduler import step_sched
from evaluate import lean_batch
from test_support import compare
def load():
 p=R/'native/scheduler_testlib.so';subprocess.run(['gcc','-Wall','-Wextra','-Werror','-O2','-std=c11','-shared','-fPIC',str(R/'native/scheduler_testlib.c'),'-o',str(p)],check=True)
 d=C.CDLL(str(p));d.wf_new.argtypes=[C.POINTER(C.c_int)];d.wf_new.restype=C.c_void_p;d.wf_free.argtypes=[C.c_void_p];d.wf_status.argtypes=[C.c_void_p,C.c_int,C.POINTER(C.c_int)];d.wf_status.restype=C.c_int;d.sched_act.argtypes=[C.c_void_p,C.c_int];d.sched_act.restype=C.c_int;d.sched_can.argtypes=[C.c_void_p,C.c_int];d.sched_can.restype=C.c_int;d.sched_obs.argtypes=[C.c_void_p,C.POINTER(C.c_float)];return d
def verify_scheduler():
 d=load();rng=random.Random(1121);steps=0;rows=[]
 for n in range(24):
  h=(7,14,30,90)[n%4];spec=compile_federation(930000+n,h,6,(n*17)%(12*h+1));v=vals(spec);arr=(C.c_int*len(v))(*v);w=d.wf_new(arr);f=Federation(spec);routes=[1]*6
  # Flip every hidden law and buyer flag, leaving initial observations and legal masks identical.
  m=v[:]
  for i in range(6):
   m[2+i*902]^=1
   for day in range(h):
    off=2+i*902+2+10*day;m[off+2]^=1;m[off+3]^=1
  marray=(C.c_int*len(v))(*m);other=d.wf_new(marray)
  o1=(C.c_float*183)();o2=(C.c_float*183)();d.sched_obs(w,o1);d.sched_obs(other,o2);assert bytes(o1)==bytes(o2)
  d.wf_free(other)
  try:
   while f.day<h:
    candidates=[a for a in range(13) if d.sched_can(w,a)]
    # Reference legal actions, independently constructed.
    ref=[0]
    for m,q in enumerate(f.worlds):
     for axis,key in enumerate(('settlement','inspection')):
      if q.s['evidence_day'][key]!=f.day and f.used<spec['probe_limit'] and q.s['probes']<q.spec['probe_limit'] and q.s['cash']>=(3,2)[axis]:ref.append(1+2*m+axis)
    assert candidates==ref
    a=0 if rng.random()<.25 else rng.choice(candidates);old=sum(utility(q.s) for q in f.worlds);step_sched(f,a)
    if a==0:routes=[10]*6
    reward=d.sched_act(w,a);u=compare(d,f,w,0,0,routes);assert reward==u-old;steps+=1
   raw=f.export();r=verify_federation(spec,raw);assert r['valid'] and r['safe']
   if n<8:rows.append((spec,raw,r))
  finally:d.wf_free(w)
 lean_batch(rows);print('Dynamic scheduler:',steps,'exact decisions, 24 initial hidden-law noninterference checks, 8 Lean dual traces')
