"""The calm observer on recorded readings, pictures left out from every second on: replay.py <rec files> [NAME=value ...]"""
import sys,numpy as np; from calm import Calm,G0
for a in sys.argv[1:]:
    if '=' in a: k,v=a.split('='); setattr(Calm,k,float(v))
F=[a for a in sys.argv[1:] if '=' not in a]; TS=(.5,1,2,3,4); res={}; rec=[]
def load(f):
    Z=np.load(f); D=dict((k,Z[k]) for k in Z.files); t=D['T_t']; E=D['T_est']; b=D['T_base'][:,:2]; q0=np.median(E[:,2]-D['T_turn']); R=np.array([[np.cos(q0),-np.sin(q0)],[np.sin(q0),np.cos(q0)]]); B=b@R.T
    age=np.interp(t,D['IMU'][:,0],D['IMU'][:,-1]); D['true']=B+np.median((E[:,:2]-B)[age<.12],0); return D
def run(c,D,a,b,pics,rings,cross,blind):
    I,P,N,X=D['IMU'],D['PIC'],D['RING'],D['CROSS']; ip=np.searchsorted(P[:,0],I[a,0]+1e-6); iN=np.searchsorted(N[:,0],I[a,0]+1e-6); ix=np.searchsorted(X[:,0],I[a,0]+1e-6)
    for k in range(a+1,b):
        r=I[k]
        if np.isfinite(r[2:8]).all(): c.step(r[0],r[1],r[2:8],r[8],r[9],r[-2])
        if iN<len(N) and N[iN,0]<=r[0]+1e-6:
            while iN<len(N) and N[iN,0]<=r[0]+1e-6: n=N[iN]; iN+=1
            if rings: c.ring(n[1:3]+n[4:6],n[6])
        while ix<len(X) and X[ix,0]<=r[0]+1e-6:
            x=X[ix]; ix+=1
            if cross: c.crossing(x[1:3],x[1:3]@x[3:5]+x[6],x[5])
        while ip<len(P) and P[ip,0]<=r[0]+1e-6:
            p=P[ip]; ip+=1
            if pics: c.picture(p[1],p[2:4] if p[8] else None,p[6:8] if p[9] else None,bool(p[10]))
        yield k,c
for f in F:
    D=load(f); I=D['IMU']; t=I[:,0]; T=np.c_[[np.interp(t,D['T_t'],D['true'][:,i]) for i in (0,1)]].T; i0=np.nonzero(I[:,-1]<.05)[0][0]
    c=Calm(I[i0,12:14],I[i0,15:17],I[i0,20:22],I[i0,18:20],I[i0,23:25]); snaps={}; nxt=t[i0]+4; 
    for k,c in run(c,D,i0,len(I),True,True,True,False):
        if t[k]>=nxt and I[k,-1]<.15: snaps[k]=c.copy(); nxt=t[k]+1.0
    for k,s in snaps.items():
        fast=Calm(I[k,12:14],I[k,15:17],I[k,20:22],I[k,18:20],I[k,23:25]); fast.old=list(s.old)
        b=min(len(I),k+int(4/.008)+2)
        for name,cc,ring,cr in (('fast start, motion sensor',fast,False,False),('calm, motion sensor',s.copy(),False,False),('calm + ring tilt',s.copy(),True,False),('calm + ring + crossings',s.copy(),True,True)):
            for j,q in run(cc,D,k,b,False,ring,cr,True):
                for h in TS:
                    if abs(t[j]-t[k]-h)<.004: res.setdefault((name,h),[]).append(1000*np.r_[q.x[:2]-T[j],np.sqrt(np.diag(q.P)[:2])])
for name in dict.fromkeys(k[0] for k in res):
    print('%-26s'%name,' | '.join('%.1f s: rms %4.1f 95 %% %4.1f max %4.1f (says %4.1f)'%(h,np.sqrt((A[:,:2]**2).sum(1).mean()),np.percentile(np.hypot(A[:,0],A[:,1]),95),np.hypot(A[:,0],A[:,1]).max(),np.sqrt((A[:,2:]**2).sum(1).mean())) for h in TS if (name,h) in res for A in [np.array(res[name,h])]),'n',len(res[name,TS[0]]))
