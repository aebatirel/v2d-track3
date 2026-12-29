"""honest_score.py <names under s/>: in the live loop, while blind: true error against what the arm says, along the seam and across it"""
import sys,os,numpy as np; sys.path.insert(0,'.'); from drift import wrong
MS=[(l,m) for l in (1,3,22,24) for m in (20,50,80,110,140,170,200)]; common=[k for k in MS if all(os.path.exists(f's/{v}/{k[0]}_{k[1]}/honest.npy') for v in sys.argv[1:])]
for v in sys.argv[1:]:
    A=[]
    for l,m in common:
        Z=np.load(f's/{v}/{l}_{m}/run.npz'); H=np.load(f's/{v}/{l}_{m}/honest.npy'); W=wrong(Z); t=Z['t']; q=Z['est'][:,2]-Z['turn']; k=np.searchsorted(H[:,0],t-1e-6).clip(0,len(H)-1); h=H[k]
        ok=np.isfinite(h[:,1])&(t>t[0]+1.0); d=h[:,4:6]; al=abs((W*d).sum(1)); ac=abs(W[:,0]*-d[:,1]+W[:,1]*d[:,0]); C=np.array([[[x[6]**2,x[8]],[x[8],x[7]**2]] for x in h]); sa=1000*np.sqrt(np.einsum('ni,nij,nj->n',d,C,d)); n=np.c_[-d[:,1],d[:,0]]; sc=1000*np.sqrt(np.einsum('ni,nij,nj->n',n,C,n))
        A.append(np.c_[h[:,3],al,sa,ac,sc,Z['state']=='solder',np.full(len(t),l*1000+m),t][ok])
    A=np.vstack(A); print(v,len(common),'moments')
    for a,b in ((.4,1),(1,2),(2,3),(3,5)):
        x=A[(A[:,0]>=a)&(A[:,0]<b)]; r=lambda c:np.sqrt((c**2).mean()); s=x[x[:,5]>0]
        if len(x): print('  blind %.1f-%.0f s: along %.1f mm, says %.1f, (e/s)2 %.1f, over 2.5 sigma %2.0f %% | across %.2f, says %.2f, (e/s)2 %.1f | %.0f s, of these soldering %.0f s, then along %.1f across %.2f'%(a,b,r(x[:,1]),r(x[:,2]),(x[:,1]**2/(x[:,2]**2+.09)).mean(),100*(x[:,1]>2.5*np.sqrt(x[:,2]**2+.09)).mean(),r(x[:,3]),r(x[:,4]),(x[:,3]**2/(x[:,4]**2+.09)).mean(),len(x)*.02,len(s)*.02,r(s[:,1]) if len(s) else 0,r(s[:,3]) if len(s) else 0))
