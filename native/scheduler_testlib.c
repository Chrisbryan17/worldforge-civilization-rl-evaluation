#include "testlib.c"
#include "scheduler_core.h"
int sched_act(WF*w,int a){return wf_sched_step(w,a);}
int sched_can(WF*w,int a){return wf_sched_can(w,a);}
void sched_obs(WF*w,float*o){wf_sched_obs(w,o);}
