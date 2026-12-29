"""Same scene, same events? python3 same.py <folder a> <folder b>    every trials.jsonl below each, keyed by task (and Gemma program) and scene; b's scenes must all be in a"""
import json,os,sys,collections,re  # noqa
SKIP={'wall_s','wall','traceback'}
def strip(x): return {k:strip(v) for k,v in x.items() if k not in SKIP} if isinstance(x,dict) else [strip(v) for v in x] if isinstance(x,list) else x
def load(d):
    R={}
    for p,_,fs in os.walk(d):
        if 'trials.jsonl' in fs:
            k=re.sub(r'_\d{5}$','',os.path.basename(p)).replace('_gemma','_rep')
            for l in open(p+'/trials.jsonl'):
                x=json.loads(l); R[k,x['seed']]=x
    return R
A,B=load(sys.argv[1]),load(sys.argv[2]); T=collections.defaultdict(lambda:[0,0,0,0,[]])
for k,b in sorted(B.items()):
    a=A.get(k); t=T[k[0]]; t[0]+=1; t[2]+=b['success']
    if a is None: t[4].append((k[1],'not in a')); continue
    t[1]+=a['success']; t[3]+=strip(a)==strip(b)
    if strip(a)!=strip(b):
        ea,eb=a['log'].get('events',[]),b['log'].get('events',[]); i=next((i for i,(x,y) in enumerate(zip(ea,eb)) if x!=y),min(len(ea),len(eb)))
        t[4].append((k[1],a['success'],b['success'],'first different event',i,str(ea[i] if i<len(ea) else None)[:150],str(eb[i] if i<len(eb) else None)[:150], [q for q in a if q!='log' and strip(a[q])!=strip(b.get(q))][:4]))
for k,t in T.items(): print(f'{k:16s} n {t[0]:3d}  solved a {t[1]:3d} b {t[2]:3d}  identical {t[3]:3d}',*t[4][:3],sep='\n      ' if t[4] else ' ')
print('ALL', sum(t[0] for t in T.values()),'solved',sum(t[1] for t in T.values()),sum(t[2] for t in T.values()),'identical',sum(t[3] for t in T.values()))
