"""Development probe: points of a blob that no part's outline explains, first looks of all 12 tasks (dev scenes), v6.1."""
import sys, numpy as np, importlib
sys.path[:0]=['.','probes']; import primitives7 as PR; lib=importlib.import_module(sys.argv[1])
for x in sys.argv[4:]:
    t,sb=x.split(':')
    for seed in range(int(sb)+int(sys.argv[2]),int(sb)+int(sys.argv[3])):
        s,m,d,r,ev,raw=PR.start(t,seed); sc=lib.see(r); T=[p for p in sc.parts]
        A=np.vstack([p.P for p in T]) if T else np.zeros((0,3)); out=[]
        for p in T:
            if p.box is None: continue
            q=p.P[:,:2]-p.box['center']; a,b=np.abs(q@p.box['u']),np.abs(q@p.box['v']); L,W=np.asarray(p.box['size'])/2
            k=(a>L+0.006)|(b>W+0.006)
            if k.sum()>=30:
                B=lib._blob(p.P[k]); out.append((p.kind,int(k.sum()),round(B['length']*1000),round(B['width']*1000),round(B['top']*1000)))
        print(t,seed,[p.kind for p in T],'LEFT' if out else '',out,flush=True)
