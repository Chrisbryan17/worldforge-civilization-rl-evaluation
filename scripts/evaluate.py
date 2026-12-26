"""Audit PufferLib action tapes against the untouched Python and Lean referees."""
import sys,json,subprocess,tempfile,random,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'reference'))
from civilization.federation import Federation,network_program,network_policy,recovery_network
from civilization.federation_verify import verify_federation
from civilization.world import encode,utility
from civilization.policy import fixed
from civilization.native import command

def program(a):
    if a==10:return network_program()
    if a==1:return fixed('hold','skip',False)
    q=a-2
    return fixed('bond' if q//4 else 'direct','proof' if q%4//2 else 'skip',bool(q%2))

def step(f,m,phase,a):
    w=f.worlds[m];s=w.s;spec=f.spec
    if phase<2:
        axis=('settlement','inspection')[phase];cost=3 if phase==0 else 2
        if a==1 and f.used<spec['probe_limit'] and s['probes']<w.spec['probe_limit'] and s['cash']>=cost:
            f.act('local',{'market':m,'kind':'probe','args':{'axis':axis}})
    else:
        if a and s['cash']>=5:f.act('local',{'market':m,'kind':'deploy','args':{'program':program(a)}})
        if m==5:f.act('advance',{})

def replay(spec,actions):
    assert len(actions)==spec['horizon']*18
    f=Federation(spec)
    for i,a in enumerate(actions):
        phase=i%3;m=(i//3)%6
        assert type(a) is int and 0<=a<(2 if phase<2 else 11)
        step(f,m,phase,a)
    return f

def script_actions(spec,kind,seed=17):
    f=Federation(spec);acts=[];rng=random.Random(seed)
    for i in range(spec['horizon']*18):
        phase=i%3;m=(i//3)%6
        if kind=='random':a=rng.randrange(2 if phase<2 else 11)
        elif kind=='conservative':a=9 if phase==2 and f.day==0 else 0
        else:
            ob=f.worlds[m].view()
            rem=f.spec['probe_limit']-f.used;days=f.spec['horizon']-f.day
            if phase<2:
                # Reserve information across remaining days; prioritize bottlenecks.
                axis=('settlement','inspection')[phase]
                a=int(rem>0 and (rem>=6*days or (rem>=days and ob['market']['capacity']<=3)) and (phase==0 or ob['evidence']['settlement']!=0 or ob['market']['capacity']>=3))
            else:a=10 if f.day==0 else 0
        acts.append(a);step(f,m,phase,a)
    return acts,f

def projection(spec):
    """Project existing verified recovery programs to the ordered RL action space."""
    for mode in ('network','balanced','frontload','burst','reserve','price','even','alternate'):
        f=Federation(spec)
        if mode=='network':network_policy(f)
        else:recovery_network(f,mode)
        actions=[0]*(18*spec['horizon'])
        for e in f.events:
            if e['kind']!='local':continue
            d=e['day'];a=e['args'];i=18*d+3*a['market']
            if a['kind']=='probe':actions[i+(a['args']['axis']=='inspection')]=1
            elif a['kind']=='deploy':
                assert a['args']['program']==network_program()
                actions[i+2]=10
        p=replay(spec,actions);r=verify_federation(spec,p.export())
        if r['valid'] and r['safe'] and r['fulfilled']>=spec['horizon']*6 and r['utility']>0:return actions,p,r
    return None

def lean_batch(rows):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'cases.jsonl';p.write_text(''.join(encode({'spec':s,'submission':r})+'\n' for s,r,v in rows))
        proc=subprocess.run(command('network')+[str(p)],capture_output=True,text=True,timeout=600,check=True)
        out=[json.loads(x) for x in proc.stdout.splitlines()]
        assert len(out)==len(rows)
        for x,(_,_,v) in zip(out,rows):assert x['valid']==v['valid'] and (not v['valid'] or x==v),(x,v)
def audit_traces(test_dir,trace_dir,outfile):
    specs=json.loads((Path(test_dir)/'cases.json').read_text());out=[];rows=[]
    files=list(Path(trace_dir).glob('*.txt'));assert len(files)==len(specs),(len(files),len(specs))
    for p in sorted(files):
        lines=p.read_text().splitlines();idx,n,u,loss,ful=map(int,lines[0].split());acts=list(map(int,lines[1].split()))
        assert idx==int(p.stem) and n==len(acts) and idx<len(specs)
        spec=specs[idx];f=replay(spec,acts);receipt=f.export();v=verify_federation(spec,receipt)
        assert v['valid'] and (v['utility'],v['losses'],v['fulfilled'])==(u,loss,ful),(p,v,u,loss,ful)
        v={**v,'case':idx,'feasible':v['safe'] and ful>=spec['horizon']*6 and u>0}
        out.append(v);rows.append((spec,receipt,{k:val for k,val in v.items() if k not in ('case','feasible')}))
    for i in range(0,len(rows),12):lean_batch(rows[i:i+12])
    Path(outfile).write_text(json.dumps(out,indent=2))
    print('verified',len(out),'utility/day',statistics.mean(r['utility']/r['days']/6 for r in out),'safe',sum(r['safe'] for r in out),'feasible',sum(r['feasible'] for r in out),flush=True)
if __name__=='__main__':
    audit_traces(*sys.argv[1:])
