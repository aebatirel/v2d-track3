"""air.py <run dirs>: belief wrong while blind, the real iron in the air and on the metal, coming back."""
import sys,json,numpy as np; sys.path.insert(0,'..')

from stray import pauses
import warnings; warnings.simplefilter('ignore')
W=[];S=[];M=[];V=[];F=[];n=0;late=[]
for p in sys.argv[1:]:
    Z=np.load(p.rstrip('/')+'/run.npz'); t=Z['t']
    see=Z['trust'][:,0]&(Z['usable']>.3)
    # reference for "wrong": here from good moments of the run itself, the first second of it is well seen or not: use the smallest over the turn of the map
    E,b,tu=Z['est'],Z['base'][:,:2],Z['turn']; q0=np.median(E[:,2]-tu); R=np.array([[np.cos(q0),np.sin(q0)],[-np.sin(q0),np.cos(q0)]]); d=E[:,:2]@R.T-b
    g=see.copy()
    ref=np.median(d[g],0) if g.sum()>20 else np.median(d[:20],0)
    w=1000*np.hypot(*(d-ref).T); W.append(w.max()); e=1000*Z['err']; M.append(e[Z['work']].max() if Z['work'].any() else 0)
    P=pauses(p.rstrip('/')); S+=list(P[:,3]); V+=list(P[:,4]); F.append(Z['jolt'].max()); n+=1
W,S,M,V,F=map(np.array,(W,S,M,V,F)); q=lambda a:'median %.1f 90 %% %.1f max %.1f'%(np.median(a),np.percentile(a,90),a.max())
print('%d moments | belief wrong, worst of each: %s mm, >10: %d >20: %d | iron strays in the air (%d pauses): %s, >10: %d >20: %d | on the metal worst: %s, >3: %d | in the air mm/s: %s | foot: %s'%(n,q(W),(W>10).sum(),(W>20).sum(),len(S),q(S),(S>10).sum(),(S>20).sum(),q(M),(M>3).sum(),q(V),q(F)))
