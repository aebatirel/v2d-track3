"""Franka, scenes +440..: python3 franka.py <kind> <kind> ...   (folders e/panda_<kind>)"""
import json,glob,sys,collections
O='/tmp/franka_patch/'
K=sys.argv[1:]; R={k:{(x['task'],x['seed']):x for f in glob.glob(O+f'e/panda_{k}/*.txt') for x in map(json.loads,open(f))} for k in K}
T=['rack','pour','lid','slot','mug','tower','drawer','sorter']
print(f"{'':8s}"+''.join(f'{k:>30s}' for k in K))
for t in T+['ALL']:
    row=''
    for k in K:
        X=[x for (a,s),x in R[k].items() if t in (a,'ALL')]
        row+=f"{sum(x['ok'] for x in X):6d}/{len(X):<4d} push max {max(x['peak'] for x in X):5.0f} N   "
    print(f'{t:8s}'+row)
a,b=R[K[0]],R[K[-1]]
print('gained',sum(b[k]['ok'] and not a[k]['ok'] for k in a if k in b),'lost',[(k,b[k]['failure']) for k in a if k in b and a[k]['ok'] and not b[k]['ok']])
for k in K: print(k,'failures',dict(collections.Counter((x['task'],x['failure']) for x in R[k].values() if not x['ok'])),'errors',[(x['task'],x['seed'],x['error'][:120]) for x in R[k].values() if x.get('error')][:5])
for k in K: X=R[k].values(); print(k,'scenes over 100 N',sum(x['peak']>100 for x in X),'own links touching (N)',max(x.get('self_n') or 0 for x in X))
