#pragma once
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
typedef float obs_t;
#include "pufferenv.h"
#include "residual_core.h"
#define OBS_SIZE WF_RES_OBS
#define ACT_SIZES {WF_RES_ACT}
#define NUM_ATNS 1
#define WF_TRACE_MAX WF_SC_TRACE_MAX
struct Log {float perf,score,losses,fulfilled,utility,n;};
struct Env {
 Log log;int num_agents;unsigned int rng;
 Agent agents[1];int tag,boundary_reached;
 WF w;int id,case_id,trace_n,finished,eval_mode;
 uint8_t trace[WF_TRACE_MAX];
};
static int *wf_bank=NULL;static uint32_t wf_bank_count=0;
static void wf_load_bank(){
 if(wf_bank)return;
 const char *p=getenv("WF_CASE_FILE");assert(p&&"WF_CASE_FILE required");
 FILE*f=fopen(p,"rb");assert(f&&"case file unavailable");
 uint32_t head[3];assert(fread(head,4,3,f)==3&&head[0]==0x57464331&&head[1]>0&&head[1]<=4096&&head[2]==WF_SPEC_SIZE);
 wf_bank_count=head[1];wf_bank=(int*)malloc((size_t)wf_bank_count*WF_SPEC_SIZE*sizeof(int));assert(wf_bank);
 assert(fread(wf_bank,sizeof(int),(size_t)wf_bank_count*WF_SPEC_SIZE,f)==(size_t)wf_bank_count*WF_SPEC_SIZE);
 assert(fgetc(f)==EOF);fclose(f);
 for(uint32_t k=0;k<wf_bank_count;k++){const int*spec=wf_bank+k*WF_SPEC_SIZE;assert(spec[0]>0&&spec[0]<=WF_MAXDAY&&spec[1]>=0&&spec[1]<=2*WF_N*spec[0]);}
}
static void wf_observe_agent(Env*e){
 Agent*a=e->agents;wf_sched_obs(&e->w,a->observations);
 if(a->action_mask){for(int i=0;i<WF_RES_ACT;i++)a->action_mask[i]=e->finished?(i==0):1;}
}
void puf_init(Env*env,Dict*kwargs){
 (void)kwargs;wf_load_bank();env->num_agents=1;env->agents[0].policy=0;env->id=(int)env->rng;
 env->eval_mode=getenv("WF_TRACE_DIR")!=NULL;
}
static void wf_start(Env*env){
 env->case_id=env->eval_mode?env->id%(int)wf_bank_count:(int)(rand_r(&env->rng)%wf_bank_count);
 env->trace_n=0;wf_reset(&env->w,wf_bank+(size_t)env->case_id*WF_SPEC_SIZE);wf_observe_agent(env);
}
void puf_reset(Env*env){env->finished=0;wf_start(env);}
static void wf_dump(Env*e,int u,int losses,int fulfilled){
 const char*p=getenv("WF_TRACE_DIR");char path[1024];
 int n=snprintf(path,sizeof(path),"%s/%06d.txt",p,e->id);assert(n>0&&n<(int)sizeof(path));
 FILE*f=fopen(path,"w");assert(f);fprintf(f,"%d %d %d %d %d\n",e->case_id,e->trace_n,u,losses,fulfilled);
 for(int i=0;i<e->trace_n;i++)fprintf(f,"%d ",(int)e->trace[i]);
 fprintf(f,"\n");assert(fclose(f)==0);
}
void puf_step(Env*e){
 Agent*a=e->agents;a->rewards[0]=0;a->terminals[0]=0;
 if(e->finished){a->terminals[0]=1;return;}
 int x=(int)a->actions[0];assert(x>=0&&x<WF_RES_ACT);
 a->rewards[0]=wf_res_day(&e->w,x,e->eval_mode?e->trace:NULL,&e->trace_n,WF_TRACE_MAX)/100.0f;
 if(e->w.done){
  int u=wf_utility(&e->w),loss=0,ful=0,units=WF_N*e->w.day;
  for(int i=0;i<WF_N;i++){loss+=e->w.m[i].losses;ful+=e->w.m[i].fulfilled;}
  e->log.n+=1;e->log.score+=(float)u/units;e->log.utility+=u;
  e->log.losses+=(float)loss/units;e->log.fulfilled+=(float)ful/(2*units);
  e->log.perf+=(loss==0&&ful>=units&&u>0)?1.0f:0.0f;a->terminals[0]=1;
  if(e->eval_mode){wf_dump(e,u,loss,ful);e->finished=1;wf_observe_agent(e);}
  else wf_start(e);
 }else wf_observe_agent(e);
}
void puf_log(Log*log,Dict*out){
 dict_set(out,"score",log->score);dict_set(out,"perf",log->perf);dict_set(out,"utility",log->utility);
 dict_set(out,"losses_per_market_day",log->losses);dict_set(out,"fulfillment",log->fulfilled);
}
void puf_render(Env*e){(void)e;}
void puf_close(Env*e){(void)e;}
