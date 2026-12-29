"""reckon.py on recorded readings: replay2.py "<name> NAME=value ..." ["<name> ..."] ; every second a blind stretch of 4 s. Says how wrong it is and how often it is farther off than it says."""
import sys,copy,glob,numpy as np
from multiprocessing import Pool
import reckon; C=reckon.Reckoner; TS=(.5,1,2,3,4)
def load(f):
    Z=np.load(f); D={k:Z[k] for k in Z.files}; t=D['T_t']; E=D['T_est']; b=D['T_base'][:,:2]; q0=np.median(E[:,2]-D['T_turn']); R=np.array([[np.cos(q0),-np.sin(q0)],[np.sin(q0),np.cos(q0)]]); B=b@R.T
    age=np.interp(t,D['IMU'][:,0],D['IMU'][:,-1]); D['true']=B+np.median((E[:,:2]-B)[age<.12],0); return D
def run(c,D,a,b,pics,cross):
    I,P,N,X=D['IMU'],D['PIC'],D['RING'],D['CROSS']; s=lambda A:np.searchsorted(A[:,0],I[a,0]+1e-6); ip,iN,ix=s(P),s(N),s(X)
    for k in range(a+1,b):
        r=I[k]; now=r[0]+1e-6
        if np.isfinite(r[2:8]).all(): c.step(r[0],r[1],r[2:8],r[8],r[9],r[-2])
        while iN<len(N) and N[iN,0]<=now: n=N[iN]; iN+=1; c.ring(n[1:3]+n[4:6],n[6])
        while ix<len(X) and X[ix,0]<=now:
            x=X[ix]; ix+=1
            if cross: c.crossing(x[1:3],x[1:3]@x[3:5]+x[6],x[5])
        while ip<len(P) and P[ip,0]<=now:
            p=P[ip]; ip+=1
            if pics: c.picture(p[1],p[2:4] if p[8] else None,p[6:8] if p[9] else None,bool(p[10]),p[11]/p[13] if len(p)>13 and p[8] else 1.0)
        yield k,c
def job(a):
    f,opt=a
    for o in opt.split()[1:]: k,v=o.split('='); setattr(C,k,float(v))
    D=load(f); I=D['IMU']; t=I[:,0]; T=np.c_[[np.interp(t,D['T_t'],D['true'][:,i]) for i in (0,1)]].T; i0=np.nonzero(I[:,-1]<.05)[0][0]; out=[]
    c=C(I[i0,12:14],I[i0,15:17],I[i0,20:22],I[i0,18:20],I[i0,23:25]); S=[]; nxt=t[i0]+4
    for k,c in run(c,D,i0,len(I),True,True):
        if t[k]>=nxt and I[k,-1]<.15: S.append((k,copy.deepcopy(c))); nxt=t[k]+1
    for k,s in S:
        for j,q in run(s,D,k,min(len(I),k+502),False,False):
            for h in TS:
                if abs(t[j]-t[k]-h)<.004:
                    e=q.x[:2]-T[j]; out.append((h,1000*np.hypot(*e),1000*np.sqrt(np.trace(q.P[:2,:2])),e@np.linalg.solve(q.P[:2,:2]+(.0003**2)*np.eye(2),e)/2,I[max(0,k-190):j+1,-2].max()))
    return out
if __name__=='__main__':
    F=sorted(glob.glob('rec/*_*.npz')+glob.glob('rec2/*.npz')+glob.glob('rec3/*.npz')); V=sys.argv[1:]
    with Pool(4,maxtasksperchild=1) as p: R=p.map(job,[(f,v) for v in V for f in F],chunksize=1)
    for i,v in enumerate(V):
        A=np.array(sum(R[i*len(F):(i+1)*len(F)],[]))
        print(v); 
        for name,m in (('quiet',A[:,4]<1.0),('knocked',A[:,4]>=1.0)):
            print('   %-8s'%name,' | '.join('%g s: %.1f rms, says %.1f; (e/sigma)2 %.1f, over 2.5 sigma %2.0f %%'%(h,np.sqrt((a[:,1]**2).mean()),np.sqrt((a[:,2]**2).mean()),a[:,3].mean(),100*(a[:,3]*2>9.2-3).mean()) for h in TS[1:] for a in [A[m&(A[:,0]==h)]]),' n',int((m&(A[:,0]==1)).sum()))
