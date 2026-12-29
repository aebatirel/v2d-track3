"""Where is solder missing: gaps.py <run dirs>: stretches of a seam farther than 1.5 mm from every place where the iron was pressed on the metal"""
import sys,numpy as np; from scipy.spatial import cKDTree
sys.path.insert(0,'/home/user/v2d-track3/docs/research/mobile-solder-2026-12-28'); import scene; from sim import dense
for f in sys.argv[1:]:
    Z=np.load(f+'/run.npz'); l=int(f.rstrip('/').split('/')[-1].split('_')[-1].rstrip('f')); on=Z['work']&(Z['force']>.4)&(Z['tip'][:,2]<.7012); X=Z['tip'][on,:2]; T=Z['t'][on]; tr=cKDTree(X)
    for k,P in enumerate(scene.seams(l)):
        P=dense(P); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]*1000; d,i=tr.query(P); m=d>.0015
        for g in np.split(np.nonzero(m)[0],np.nonzero(np.diff(np.nonzero(m)[0])>3)[0]+1):
            if len(g) and s[g[-1]]-s[g[0]]>.2: print('%-12s seam %d: %.1f mm missing at %.0f..%.0f of %.0f mm, closest %.1f mm, about %.1f s'%(f[-12:],k,s[g[-1]]-s[g[0]],s[g[0]],s[g[-1]],s[-1],1000*d[g].max(),T[i[g[len(g)//2]]]))
