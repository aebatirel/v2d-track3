"""What each knock does: kn.py <run dirs>. True error of the pressed iron and of the arm's belief in the 4 s after it."""
import sys, os, json, numpy as np; sys.path.insert(0,'/home/user/v2d-track3/docs/research/mobile-solder-2026-12-28')
import scene, warnings; warnings.simplefilter('ignore')
from shake import Shake
import io, contextlib
R=lambda a:np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
T=[]
for d in sys.argv[1:]:
    J=json.load(open(d+'/score.json')); l=J['layout']
    Z=np.load(d+'/run.npz'); t,e,st,fo=Z['t'],1000*Z['err'],Z['state'],Z['force']; pr=Z['work']&(fo>.4)&(Z['tip'][:,2]<.7012)
    b,E,tu=Z['base'],Z['est'],Z['turn']; i0=np.searchsorted(t,4.5); r=1000*((b[:,:2]-b[i0,:2])@R(tu[i0]-E[i0,2])-(E[:,:2]-E[i0,:2]))
    if os.path.exists(d+'.knocks'): KK=json.load(open(d+'.knocks'))
    else: spec,S=scene.build(l,shake=True); m=spec.compile(); KK=[(k[0],np.linalg.norm(k[2])*k[1]*2/np.pi) for k in Shake(m,l).knocks]
    print('==',d[-20:], 'soldered',J['soldered_share'],'err',J['error_mm'],J['fault'] or '')
    for k in KK:
        if k[0]>t[-1]-.5: break
        i=(t>=k[0]-.05)&(t<k[0]+4); q=i&pr; n0=np.searchsorted(t,k[0]-3.0)
        bl=np.linalg.norm(r[i]-np.median(r[max(0,n0-50):n0+1],0),axis=1); arc=Z['arc'][(t>=k[0]-.05)&(t<k[0]+.2)].any(); f=t[np.nonzero(i)[0]]
        lost=np.nonzero(i&(Z['usable']<.3))[0]
        T.append((l,k[0],arc,e[q].max() if q.any() else 0,(q&(e>1)).sum()*.02,(q&(e>3)).sum()*.02,bl.max()))
        print('  %.1f s %2.0f Ns flash %d %-7s| pressed iron: worst %5.1f mm, >1 mm %.2f s, >3 mm %.2f s | belief worst %5.1f mm'%(k[0],k[1],arc,st[i][0],T[-1][3],T[-1][4],T[-1][5],T[-1][6]))
A=np.array(T,float)
for f in (0,1):
    B=A[A[:,2]==f]
    if len(B): print('flash' if f else 'no flash',len(B),'knocks: worst error median %.1f, max %.1f mm; >1 mm %.2f s, >3 mm %.2f s per knock; more than 5 mm in %d; belief worst median %.1f max %.1f, >10 mm in %d'%(np.median(B[:,3]),B[:,3].max(),B[:,4].mean(),B[:,5].mean(),(B[:,3]>5).sum(),np.median(B[:,6]),B[:,6].max(),(B[:,6]>10).sum()))
# how far the belief of the tilt is off, whenever the camera has been out for more than 0.3 s (not recorded: only the place)
