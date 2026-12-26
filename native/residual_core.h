#pragma once
#include "scheduler_core.h"
/* One learned decision per day: choose a scarcity-price adjustment, then
   perform exact public-information greedy allocation and safe settlement.
   Action zero is precisely the preregistered tau=2, lambda=24 comparator. */
#define WF_RES_ACT 8
#define WF_RES_OBS WF_SC_OBS
static inline float wf_res_offset(int action){
 static const float v[WF_RES_ACT]={0,-5,5,-10,10,-18,18,100000};
 assert(action>=0&&action<WF_RES_ACT);return v[action];
}
static inline int wf_res_greedy(const WF*w,int action){
 float ratio=(float)(w->spec[1]-w->used)/(float)(w->spec[0]-w->day)/12;
 float threshold=2+24*(ratio<1?1-ratio:0)+wf_res_offset(action);
 float best=-1e9f;int pick=0;
 for(int a=1;a<WF_SC_ACT;a++)if(wf_sched_can(w,a)){
  float value=100.0f*(wf_info_gain(w,(a-1)/2,(a-1)%2)/100.0f);
  if(value>=best){best=value;pick=a;}
 }
 return best>threshold?pick:0;
}
static inline int wf_res_day(WF*w,int action,uint8_t*trace,int*count,int cap){
 assert(!w->done&&action>=0&&action<WF_RES_ACT);int old=wf_utility(w),n=0;
 for(;;){int a=wf_res_greedy(w,action);if(trace){assert(*count<cap);trace[(*count)++]=(uint8_t)a;}wf_sched_step(w,a);n++;assert(n<=WF_SC_ACT);if(a==0)break;}
 return wf_utility(w)-old;
}
