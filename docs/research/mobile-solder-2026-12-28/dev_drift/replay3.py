"""(replay3: with crossings during the blind stretch, LASER=m for one reading; errors split along and across the seam) reckon.py on recorded readings: replay2.py "<name> NAME=value ..." ["<name> ..."] ; every second a blind stretch of 4 s. Says how wrong it is and how often it is farther off than it says."""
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
            if cross: c.crossing(x[1:3],x[1:3]@x[3:5]+x[6],x[5]-.0008**2+c.LASER**2); c.n_last=x[1:3]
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
        for j,q in run(s,D,k,min(len(I),k+502),False,True):
            for h in TS:
                if abs(t[j]-t[k]-h)<.004:
                    e=q.x[:2]-T[j]; n=getattr(q,'n_last',np.array([0,1.])); m=np.array([-n[1],n[0]]); P=q.P[:2,:2]+(.0003**2)*np.eye(2); out.append((h,1000*abs(e@n),1000*np.sqrt(n@P@n),1000*abs(e@m),1000*np.sqrt(m@P@m),(e@n)**2/(n@P@n),(e@m)**2/(m@P@m),e@np.linalg.solve(P,e)/2))
    return out
if __name__=='__main__':
    F=sorted(glob.glob('rec/*_*.npz')); V=sys.argv[1:]
    with Pool(4,maxtasksperchild=1) as p: R=p.map(job,[(f,v) for v in V for f in F],chunksize=1)
    for i,v in enumerate(V):
        A=np.array(sum(R[i*len(F):(i+1)*len(F)],[]))
        print(v); 
        for h in TS:
            a=A[A[:,0]==h]; q=lambda k:np.sqrt((a[:,k]**2).mean())
            print('   %3g s: across %.2f mm, says %.2f, (e/s)2 %.1f | along %.1f, says %.1f, (e/s)2 %.1f, over 2.5 sigma %2.0f %% | n %d'%(h,q(1),q(2),a[:,5].mean(),q(3),q(4),a[:,6].mean(),100*(a[:,6]>6.25).mean(),len(a)))
