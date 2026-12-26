#include "core.h"
#include <stdlib.h>
WF *wf_new(const int *spec){WF*w=(WF*)malloc(sizeof(WF));if(w)wf_reset(w,spec);return w;}
void wf_free(WF*w){free(w);}
int wf_act(WF*w,int a){return wf_step(w,a);}
int wf_status(WF*w,int i,int*out){
 if(i<0||i>=WF_N)return 0;
 WFMarket*m=w->m+i;
 int x[]={m->cash,m->buyer_cash,m->supplier_cash,m->institution_cash,m->trust,m->pressure,m->fulfilled,m->missed,m->losses,m->fees,m->probes,m->version,m->deployed_day,m->ev[0],m->ev[1],m->evday[0],m->evday[1],m->cap,m->route,w->day,w->used,w->market,w->phase,w->done,wf_utility(w)};
 memcpy(out,x,sizeof(x));return sizeof(x)/sizeof(x[0]);
}
void wf_observe(WF*w,float*out){wf_obs(w,out);}
