"""Which sense moved the belief: who.py <state.pkl> <until s> <t0 of the blind time> [sim options]. Runs from the state on and adds up, per source, the changes of the believed speed and place in the map."""
import sys,os,json,numpy as np
sys.argv0=sys.argv
pk,until,t0=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]); extra=sys.argv[4:]
import arm3, sim
A=arm3.ArmController3; LOG=[]; FIX=[]
src=['imu']
def wrap(name,tag):
    f=getattr(A,name)
    def g(self,*a):
        s0,src[0]=src[0],tag; v,p,o=self.vb.copy(),self.pose.copy(),self.oa.copy(); r=f(self,*a)
        if tag!='imu': LOG.append((self.t,tag,*(self.vb-v),*(self.pose[:2]-p[:2]),*(self.oa[:2]-o[:2])))
        src[0]=s0; return r
    setattr(A,name,g)
wrap('_see','see')
mend=A._mend
def m2(self,u):
    if src[0]=='imu': LOG.append((self.t,'usual',u[2],u[3],u[0],u[1],0,0))
    else: FIX.append((self.t,*u[:4]))
    mend(self,u)
A._mend=m2
learn=arm3.Trust.learn; ST=[]; NN=[]
def l2(self,H,r):
    if src[0]=='laser': NN.append((AR.t,H[0],H[1]))
    return learn(self,H,r)
arm3.Trust.learn=l2
pred=A._predict; AR=None
import laser as LZ
LAS=[]
las0=A._laser
def l3(self,r,q):
    ph,rr=r; ok=np.isfinite(rr); p,R,_,_=self.own.fk(q); P=p-R[:,2]*LZ.RISE+np.where(ok,rr,0)[:,None]*(LZ.aim(ph)[0]@R.T); c,a,b=self.pl; z=P[:,2]-(c+a*P[:,0]+b*P[:,1]); near=ok&(abs(z)<.006)
    seam=self._seam_near(self.pose[:2]+P[:,:2]@arm3.rot(self.pose[2]).T); plain=near&~seam; pl0=self.pl.copy(); tl=self.t_laser
    las0(self,r,q); LAS.append((self.t,ok.sum(),near.sum(),plain.sum(),(plain&(abs(z-np.median(z[plain]))<.0003)).sum() if plain.any() else 0,np.median(z[near]) if near.any() else np.nan,np.median(z[ok]) if ok.any() else np.nan,self.t_laser>tl,*(self.pl-pl0),self.eye.t_depth))
A._laser=l3
def p2(self,dt):
    global AR
    AR=self; v=self.vb.copy(); pred(self,dt); P=self.know.P
    ST.append((self.t,*self.pose,*self.vb,*self.oa[:2],*np.sqrt(np.diag(P)),*(self.usualv if self.usualv is not None else (np.nan,np.nan)),*self.pl,P[0,1]/np.sqrt(P[0,0]*P[1,1]),*getattr(self,'ah',np.zeros(2))))
A._predict=p2
wrap('_laser','laser')
l=os.path.basename(os.path.dirname(pk)); out='t/Y_%s_%s'%(l,os.path.basename(pk)[3:-4])
sys.argv=['sim.py',l,out,'--shake','1','--arm','3','--light','1','--flash_knocks','1','--until',str(until),'--resume',pk]+extra
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): sim.main()
ST=np.array(ST); NN=np.array(NN).reshape(-1,3)
np.savez(out+'/who.npz',LAS=np.array(LAS),ST=ST,NN=NN,FIX=np.array(FIX),LOG=np.array([(a[0],['laser','see','usual'].index(a[1]),*a[2:]) for a in LOG]))
Z=np.load(out+'/run.npz'); sys.path.insert(0,'..'); from eps import wrong
w,_=wrong(Z); t=Z['t']; L=np.array([(a[0],['laser','see','usual'].index(a[1]),*a[2:]) for a in LOG])
print('seam near the tip, plan etc. | place wrong (mm), sigma x y (mm), speed (mm/s), usual speed, offsets of the sensor (mm/s2) | change of speed since t0 from laser, usual; of place from laser (mm)')
for x in np.arange(t0,until-.1,.2):
    i=np.searchsorted(t,x); k=min(np.searchsorted(ST[:,0],x),len(ST)-1); s=ST[k]; q=(L[:,0]>=t0)&(L[:,0]<=x)
    f=lambda c,a,b:1000*L[q&(L[:,1]==c)][:,a:b].sum(0)
    n=NN[(NN[:,0]>x-.2)&(NN[:,0]<=x)]; nn='n %3d |nx| %.2f |ny| %.2f'%(len(n),abs(n[:,1]).mean() if len(n) else 0,abs(n[:,2]).mean() if len(n) else 0)
    print('%.1f %-6s wrong %5.1f %5.1f | sig %4.1f %4.1f r %.2f| v %5.1f %5.1f | us %5.1f %5.1f | oa %4.0f %4.0f | dv las %6.1f %6.1f us %6.1f %6.1f | dp las %5.1f %5.1f | %s'%(x,Z['state'][i],*w[i],*(1000*s[8:10]),s[19],*(1000*s[4:6]),*(1000*s[14:16]),*(1000*s[6:8]),*f(0,2,4),*f(2,2,4),*f(0,4,6),nn))
