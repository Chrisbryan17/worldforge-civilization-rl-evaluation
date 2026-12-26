#pragma once
#include "core.h"
#define WF_SC_ACT (1+WF_N*2)
#define WF_SC_OBS (WF_OBS+WF_N*5+3)
#define WF_SC_TRACE_MAX (WF_MAXDAY*WF_SC_ACT)
static inline int wf_sched_can(const WF*w,int a){
 if(w->done||a<0||a>=WF_SC_ACT)return 0;
 if(a==0)return 1;
 int i=(a-1)/2,axis=(a-1)%2;const WFMarket*m=w->m+i;
 return m->evday[axis]!=w->day&&w->used<w->spec[1]&&m->probes<wf_market(w,i)[1]&&m->cash>=(axis?2:3);
}
static inline int wf_sched_step(WF*w,int a){
 if(!wf_sched_can(w,a))return 0;
 int old=wf_utility(w);
 if(a==0){
  for(int i=0;i<WF_N;i++){WFMarket*m=w->m+i;if(m->version==0&&m->cash>=5){wf_fee(m,5);m->route=10;m->version++;m->deployed_day=w->day;}}
  wf_tick(w);
 }else{
  int i=(a-1)/2,axis=(a-1)%2;WFMarket*m=w->m+i;int cost=axis?2:3;
  wf_fee(m,cost);w->used++;m->probes++;m->ev[axis]=wf_tape(w,i,w->day)[2+axis];m->evday[axis]=w->day;
 }
 assert(wf_valid(w));return wf_utility(w)-old;
}
/* Counterfactual one-day return under an assumed observation. This routine
   may read public capacity and orders only: NEVER latent tape indices 2/3
   or the buyer regime. Risk-free institution guarantees no default even
   when an axis remains unknown. */
static inline int wf_shadow(const WF*w,int i,int axis,int observed,int *fulfilled){
 WFMarket m=w->m[i];int prior=m.cash+4*m.fulfilled-9*m.missed-35*m.losses+2*m.trust;
 const int*t=wf_tape(w,i,w->day);int cap=m.cap;
 if(axis>=0){int fee=axis?2:3;m.cash-=fee;m.evday[axis]=w->day;m.ev[axis]=observed;}
 if(m.version==0){if(m.cash>=5)m.cash-=5;else{*fulfilled=0;return -22;}}
 *fulfilled=0;
 for(int k=0;k<2;k++){
  int slot=t[7]>t[4]?1-k:k;const int*o=t+4+3*slot;
  int f0=m.evday[0]==w->day,f1=m.evday[1]==w->day;
  int bond=!f0||m.ev[0]!=0,proof=!f1||m.ev[1]!=0;
  int extra=bond+proof,exp=(!f0&&!f1)||(extra==2&&(o[0]||cap<=2))||(extra==1&&cap<=1);
  int delay=wf_max(0,extra-exp),units=1+extra-(exp&&extra>0),fee=5*bond+4*proof+11*exp;
  if(cap>=units&&m.cash>=o[1]+fee&&(!o[0]||delay<=1)){
   cap-=units;m.cash+=o[2]+wf_min(10,m.trust/2)-o[1]-fee;m.fulfilled++;(*fulfilled)++;m.trust=wf_min(20,m.trust+1);
  }else{m.missed++;m.trust=wf_max(0,m.trust-1);}
 }
 return m.cash+4*m.fulfilled-9*m.missed-35*m.losses+2*m.trust-prior;
}
static inline float wf_pzero(const WF*w,int i,int axis){
 const WFMarket*m=w->m+i;if(m->ev[axis]<0)return .5f;
 int age=w->day-m->evday[axis];float hazard=(float)age*1.5f/(float)w->spec[0];if(hazard>.5f)hazard=.5f;
 return m->ev[axis]==0?1.0f-hazard:hazard;
}
static inline float wf_info_gain(const WF*w,int i,int axis){
 if(!wf_sched_can(w,1+i*2+axis))return -100.0f;
 int fb,f0,f1;int vb=wf_shadow(w,i,-1,0,&fb),v0=wf_shadow(w,i,axis,0,&f0),v1=wf_shadow(w,i,axis,1,&f1);
 float p=wf_pzero(w,i,axis);
 /* Small downstream externality estimate, explicitly heuristic feature. */
 return p*(v0+4*f0)+(1-p)*(v1+4*f1)-(vb+4*fb);
}
static inline void wf_sched_obs(const WF*w,float*o){
 wf_obs(w,o);float*p=o+WF_OBS;memset(p,0,(WF_SC_OBS-WF_OBS)*sizeof(float));
 if(w->done)return;
 float best=-100;
 for(int i=0;i<WF_N;i++){
  int f;int u=wf_shadow(w,i,-1,0,&f);p[i*5]=(float)u/100;
  for(int axis=0;axis<2;axis++){float x=wf_info_gain(w,i,axis);p[i*5+1+axis]=x/100;p[i*5+3+axis]=wf_pzero(w,i,axis);if(x>best)best=x;}
 }
 p[WF_N*5]=best/100;p[WF_N*5+1]=(float)(w->spec[1]-w->used)/(float)(w->spec[0]-w->day)/12;
 p[WF_N*5+2]=(float)(w->spec[0]-w->day)/90;
}
