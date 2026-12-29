"""How wrong are pictures? picerr.py <rec files>: error of the place each used picture gives, against the truth, by how much of it was usable and how well it fits."""
import sys,numpy as np
A=[]
for f in sys.argv[1:]:
    Z=np.load(f); t=Z['T_t']; E=Z['T_est']; B=Z['T_base'][:,:2]; q0=np.median(E[:,2]-Z['T_turn']); R=np.array([[np.cos(q0),-np.sin(q0)],[np.sin(q0),np.cos(q0)]]); B=B@R.T; P=Z['PIC']; P=P[P[:,8]>0]
    e=1000*(P[:,2:4]-np.c_[[np.interp(P[:,1],t,B[:,i]) for i in (0,1)]].T); g=(P[:,12]>.8)&(P[:,10]>0); e-=np.median(e[g],0); e=e-0
    A.append(np.c_[np.hypot(*e.T),P[:,10:],P[:,1],np.full(len(P),float(Z['layout']))])
A=np.vstack(A); e,clean,fit,us,usual,found,gap=A[:,:7].T; rel=fit/usual
s=lambda m:'n %4d rms %.2f median %.2f 95 %% %.2f max %.1f'%(m.sum(),np.sqrt((e[m]**2).mean()),np.median(e[m]),np.percentile(e[m],95),e[m].max()) if m.sum() else 'none'
for a,b in ((.3,.4),(.4,.5),(.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,1.01)):
    m=(us>=a)&(us<b); print('usable %.1f-%.1f clean: %s | doubtful: %s'%(a,b,s(m&(clean>0)),s(m&(clean==0))))
for a,b in ((0,1),(1,1.3),(1.3,1.6),(1.6,2),(2,3),(3,9)): m=(rel>=a)&(rel<b); print('fit/usual %.1f-%.1f clean: %s | doubtful: %s'%(a,b,s(m&(clean>0)),s(m&(clean==0))))
for a,b in ((0,.15),(.15,.4),(.4,1),(1,9)): m=(gap>a)&(gap<=b); print('gap before it %.1f-%.1f s: %s'%(a,b,s(m)))
for r in A[np.argsort(-A[:,0])][:15]: print('panel %d at %.1f s: wrong %.1f mm, clean %d, fit %.1f (usual %.1f), usable %.2f, found %d, %.1f s after the last'%(r[9],r[8],r[0],r[1],r[2],r[4],r[3],r[5],r[6]))
