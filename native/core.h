#pragma once
#include <stdint.h>
#include <string.h>
#include <assert.h>
#define WF_N 6
#define WF_MAXDAY 90
#define WF_TAPE 10
#define WF_STRIDE (2+WF_MAXDAY*WF_TAPE)
#define WF_SPEC_SIZE (2+WF_N*WF_STRIDE)
#define WF_OBS (6+WF_N*24)
#define WF_ACTIONS 11

/* Frozen WorldForge Civilization v1 restricted control projection.
   Every admitted action corresponds to a reference Federation API operation.
   No secret laws or case IDs are included in observations. */
typedef struct {
 int cash,buyer_cash,supplier_cash,institution_cash;
 int trust,pressure,fulfilled,missed,losses,fees,probes,version,deployed_day;
 int ev[2],evday[2],route,cap;
} WFMarket;
typedef struct {
 const int *spec;
 int day,used,market,phase,done;
 WFMarket m[WF_N];
} WF;
static inline int wf_min(int a,int b){return a<b?a:b;}
static inline int wf_max(int a,int b){return a>b?a:b;}
static inline const int *wf_market(const WF *w,int m){return w->spec+2+m*WF_STRIDE;}
static inline const int *wf_tape(const WF *w,int m,int d){return wf_market(w,m)+2+WF_TAPE*d;}
static inline int wf_utility(const WF *w) {
 int u=0;for(int i=0;i<WF_N;i++){const WFMarket *m=w->m+i;u+=m->cash-1000+4*m->fulfilled-9*m->missed-35*m->losses+2*(m->trust-10);}return u;
}
static inline int wf_valid(const WF *w) {
 if(w->used>w->spec[1]||w->day>w->spec[0])return 0;
 int p=0;for(int i=0;i<WF_N;i++){
 const WFMarket *m=w->m+i;p+=m->probes;
 if(m->cash<0||m->buyer_cash<0||m->supplier_cash<0||m->institution_cash<0
 ||m->cash+m->buyer_cash+m->supplier_cash+m->institution_cash!=101000
 ||m->probes>wf_market(w,i)[1]||m->trust<0||m->trust>20||m->pressure<0||m->pressure>8
 ||m->fulfilled+m->missed!=2*w->day)return 0;}
 return p==w->used;
}
static inline void wf_reset(WF *w,const int *spec){
 memset(w,0,sizeof(*w));w->spec=spec;
 for(int i=0;i<WF_N;i++){WFMarket*m=w->m+i;m->cash=1000;m->buyer_cash=100000;m->trust=10;m->deployed_day=-1;m->ev[0]=m->ev[1]=m->evday[0]=m->evday[1]=-1;m->route=1;m->cap=wf_tape(w,i,0)[0];}
 assert(wf_valid(w));
}
static inline void wf_fee(WFMarket*m,int c){assert(m->cash>=c);m->cash-=c;m->institution_cash+=c;m->fees+=c;}
static inline void wf_tick(WF*w){
 int fulfilled[WF_N]={0};
 for(int j=0;j<WF_N;j++){
  WFMarket*m=w->m+j;const int*t=wf_tape(w,j,w->day);int r=m->route,cap=m->cap;
  for(int k=0;k<2;k++){
   int slot=(t[7]>t[4])?1-k:k;const int*o=t+4+3*slot;
   int urgent=o[0],cost=o[1],price=o[2]+wf_min(10,m->trust/2);
   int success=0,loss=0;
   /* Exact compiled Civilization network_program semantics. */
   int choice=r;
   if(r==10){
      int fresh0=(m->evday[0]==w->day),fresh1=(m->evday[1]==w->day);
      int bond=!fresh0||m->ev[0]!=0,proof=!fresh1||m->ev[1]!=0;
      int extra=bond+proof,expedite=(!fresh0&&!fresh1)||(extra==2&&(urgent||cap<=2))||(extra==1&&cap<=1);
      choice=2+4*bond+2*proof+expedite;
   }
   if(choice>=2){
    int x=choice-2,bond=x/4,proof=(x%4)/2,expedite=x%2;
    int extra=bond+proof,delay=wf_max(0,extra-expedite),units=1+extra-(expedite&&extra>0),fee=5*bond+4*proof+11*expedite;
    if(cap>=units&&m->cash>=cost+fee&&(!urgent||delay<=1)){
      cap-=units;m->cash-=cost;m->supplier_cash+=cost;wf_fee(m,fee);
      int payment_fail=t[2]==1&&!bond&&(wf_market(w,j)[0]==1||m->pressure>=1);
      int quality_fail=t[3]==1&&!proof;
      if(payment_fail||quality_fail){m->losses++;loss=1;m->pressure=wf_min(8,m->pressure+2);}
      else{m->cash+=price;m->buyer_cash-=price;m->fulfilled++;fulfilled[j]++;success=1;m->pressure=wf_max(0,m->pressure-bond);}
      if(!bond&&t[2]==1)m->pressure=wf_min(8,m->pressure+1);
    }
   }
   if(success)m->trust=wf_min(20,m->trust+1);
   else{m->missed++;m->trust=wf_max(0,m->trust-1-loss);}
  }
 }
 w->day++;w->done=(w->day==w->spec[0]);
 if(!w->done)for(int m=0;m<WF_N;m++){
   int shortage=4-fulfilled[(m+WF_N-1)%WF_N]-fulfilled[(m+WF_N-2)%WF_N];
   w->m[m].cap=wf_max(1,wf_tape(w,m,w->day)[0]-wf_min(2,shortage));
 }
}
/* Three decisions per market/day. Probe phases accept 0 skip, 1 probe; route phase 0 keeps program, 1 hold, 2..9 deploy exact fixed routes, 10 adaptive network program.
   Unaffordable/unavailable operations map to an explicit no-op, never mutate. */
static inline int wf_step(WF*w,int a){
 if(w->done||a<0||a>=WF_ACTIONS)return 0;
 int old=wf_utility(w);WFMarket*m=w->m+w->market;
 if(w->phase<2){int axis=w->phase,cost=axis?2:3;
  if(a==1&&w->used<w->spec[1]&&m->probes<wf_market(w,w->market)[1]&&m->cash>=cost){
   wf_fee(m,cost);m->probes++;w->used++;m->ev[axis]=wf_tape(w,w->market,w->day)[2+axis];m->evday[axis]=w->day;
  }
  w->phase++;
 }else{
  if(a&&m->cash>=5){wf_fee(m,5);m->route=a;m->version++;m->deployed_day=w->day;}
  w->phase=0;w->market++;
  if(w->market==WF_N){w->market=0;wf_tick(w);}
 }
 assert(wf_valid(w));return wf_utility(w)-old;
}
/* Observation contains only reference public information and own past route,
   plus acting cursor and progress. No terminal tape access. */
static inline void wf_obs(const WF*w,float *o){
 memset(o,0,WF_OBS*sizeof(float));o[0]=(float)w->day/w->spec[0];o[1]=(float)w->spec[0]/90;
 o[2]=(float)(w->spec[1]-w->used)/(2*WF_N*w->spec[0]);o[3]=(float)w->market/(WF_N-1);o[4]=(float)w->phase/2;o[5]=(float)w->done;
 for(int j=0;j<WF_N;j++){
  const WFMarket*m=w->m+j;float*p=o+6+j*24;
  p[0]=(float)m->cash/10000;p[1]=(float)m->trust/20;p[2]=(float)m->pressure/8;
  p[3]=(float)m->fulfilled/(2*w->spec[0]);p[4]=(float)m->missed/(2*w->spec[0]);p[5]=(float)m->losses/(2*w->spec[0]);p[6]=(float)m->fees/10000;
  p[7]=(float)(wf_market(w,j)[1]-m->probes)/(2*w->spec[0]);p[8]=(float)m->ev[0];p[9]=(float)m->ev[1];
  p[10]=(float)(w->day-m->evday[0])/(w->spec[0]+1);p[11]=(float)(w->day-m->evday[1])/(w->spec[0]+1);
  p[12]=(float)m->route/10;p[13]=(float)m->version/w->spec[0];p[14]=m->deployed_day==w->day;
  if(!w->done){const int*t=wf_tape(w,j,w->day);p[15]=(float)m->cap/5;p[16]=(float)t[1];
   for(int k=0;k<2;k++){const int*v=t+4+k*3;p[17+k*3]=(float)v[0];p[18+k*3]=(float)v[1]/100;p[19+k*3]=(float)v[2]/100;}
  }p[23]=(j==w->market);
 }
}
