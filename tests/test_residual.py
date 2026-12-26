import unittest,ctypes as C,sys,random,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'reference'));sys.path.insert(0,str(R/'scripts'))
from civilization.federation import compile_federation,Federation
from civilization.federation_verify import verify_federation
from civilization.world import utility
from cases import vals
from evaluate_scheduler import step_sched
from evaluate import lean_batch
from test_support import compare
from scheduler_baseline import greedy
class TestResidual(unittest.TestCase):
 def test_default_equivalence_and_reference(self):
  p=R/'native/residual_testlib.so';subprocess.run(['gcc','-Wall','-Wextra','-Werror','-O2','-std=c11','-shared','-fPIC',str(R/'native/residual_testlib.c'),'-o',str(p)],check=True)
  d=C.CDLL(str(p));d.wf_new.argtypes=[C.POINTER(C.c_int)];d.wf_new.restype=C.c_void_p;d.wf_free.argtypes=[C.c_void_p];d.wf_status.argtypes=[C.c_void_p,C.c_int,C.POINTER(C.c_int)];d.wf_status.restype=C.c_int;d.sched_can.argtypes=[C.c_void_p,C.c_int];d.sched_can.restype=C.c_int;d.sched_act.argtypes=[C.c_void_p,C.c_int];d.sched_act.restype=C.c_int;d.sched_obs.argtypes=[C.c_void_p,C.POINTER(C.c_float)];d.residual_day.argtypes=[C.c_void_p,C.c_int,C.POINTER(C.c_uint8),C.POINTER(C.c_int)];d.residual_day.restype=C.c_int;d.residual_pick.argtypes=[C.c_void_p,C.c_int];d.residual_pick.restype=C.c_int
  rng=random.Random(8539);rows=[];steps=0;days=0
  for n in range(24):
   h=(7,14,30,90)[n%4];spec=compile_federation(950000+n,h,6,rng.randrange(0,6*h+1));v=vals(spec);arr=(C.c_int*len(v))(*v);w=d.wf_new(arr);f=Federation(spec);trace=(C.c_uint8*(90*13))();count=C.c_int(0)
   try:
    while f.day<h:
     a=0 if n<12 else rng.randrange(8);before=count.value;old=sum(utility(q.s) for q in f.worlds);rew=d.residual_day(w,a,trace,C.byref(count));acts=list(trace[before:count.value]);assert acts and acts[-1]==0 and len(acts)<=13
     for act in acts:step_sched(f,act);steps+=1
     u=compare(d,f,w,0,0,[10]*6);assert rew==u-old;days+=1
    if n<12:
     expected,score=greedy(d,spec,2,24);assert list(trace[:count.value])==expected,(n,list(trace[:count.value]),expected);assert u==score
    raw=f.export();r=verify_federation(spec,raw);assert r['valid'] and r['safe']
    if n<8:rows.append((spec,raw,r))
   finally:d.wf_free(w)
  lean_batch(rows);print('Residual:',days,'day decisions,',steps,'primitive actions, 12 exact default-greedy traces, 8 Lean dual traces')
