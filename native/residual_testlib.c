#include "scheduler_testlib.c"
#include "residual_core.h"
int residual_day(WF*w,int a,uint8_t*out,int*n){return wf_res_day(w,a,out,n,WF_SC_TRACE_MAX);}
int residual_pick(WF*w,int a){return wf_res_greedy(w,a);}
