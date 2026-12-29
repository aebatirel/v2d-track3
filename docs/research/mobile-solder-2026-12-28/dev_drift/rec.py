"""Record what the arm's sensors say, for work on the observer without the simulation: rec.py <state.pkl> <until s> <out.npz> [sim options]. Truth is stored apart (names T_...), for scoring only."""
import sys,os,io,contextlib,numpy as np
pk,until,out=sys.argv[1:4]; ex=sys.argv[4:]
import arm3,arm2,sim; from arm import rot
A=arm3.ArmController3; IMU=[];PIC=[];RING=[];CROSS=[]
pr=A._predict
def p2(self,dt):
    r=self.reading.copy() if self.reading is not None else np.full(6,np.nan); y=self.pose[2]; pl=self.pl.copy() if self.pl is not None else np.full(3,np.nan)
    pr(self,dt); IMU.append((self.t,dt,*r,y,*pl,*self.pose,*self.vb,*(self.pl if self.pl is not None else (np.nan,)*3),*self.oa,*self.ow,self.shake,self.t-self.eye.t_ok))
A._predict=p2
see=A._see
def s2(self):
    t0=self.shots[0][0]; ok=self.eye.t_ok; td=self.eye.t_depth; then=min(self.old,key=lambda r:abs(r[0]-t0)); g=self.eye.gain; LK.clear(); see(self)
    if LK:
        pose,fit,prior,pl0,pl1=LK[0]; PIC.append((self.t,t0,*pose,*(then[2]+(pl1-pl0)/g),self.eye.t_ok>ok,self.eye.t_depth>td,bool(self.eye.clean),np.nan if fit is None else fit,self.eye.usable,self.eye.usual(),self.eye.found,t0-OKT[0],self.eye.sharp if hasattr(self.eye,"sharp") else 0)); OKT[0]=t0 if self.eye.t_ok>ok else OKT[0]
A._see=s2; OKT=[0.0]; LK=[]; look=arm3.Eye3.look
def l2(self,rgb,depth,q,prior):
    pl0=self.plane.copy() if self.plane is not None else np.zeros(3); r=look(self,rgb,depth,q,prior); LK.append((np.array(r[0]),r[1],np.array(prior),pl0,self.plane.copy())); return r
arm3.Eye3.look=l2
las=A._laser; learn=arm3.Trust.learn; IN=[False]; SELF=[None]
def l3(self,r,q):
    pl=self.pl.copy(); tl=self.t_laser; IN[0]=True; SELF[0]=self; las(self,r,q); IN[0]=False
    if self.t_laser>tl: RING.append((self.t,*pl[1:],*E[-1],*(self.pl-pl)))
A._laser=l3; E=[(0,0,0,0)]
ls=np.linalg.lstsq
def l4(M,y,rcond=None):
    r=ls(M,y,rcond=rcond)
    if IN[0] and M.shape[1]==3: E.append((*r[0],len(y)))
    return r
arm3.np.linalg.lstsq=l4
class Gain(np.ndarray):
    def __mul__(self,e):
        CROSS.append((*self.tag,e)); return np.asarray(self)*e
def l5(self,H,r):
    K=learn(self,H,r)
    if IN[0]: K=K.view(Gain); K.tag=(SELF[0].t,H[0],H[1],*SELF[0].pose[:2],r)
    return K
arm3.Trust.learn=l5
l=os.path.basename(os.path.dirname(pk)); o=out[:-4]+'_run'; sys.argv=['sim.py',l,o,'--shake','1','--arm','3','--light','1','--until',until,'--resume',pk]+ex
with contextlib.redirect_stdout(io.StringIO()): sim.main()
Z=np.load(o+'/run.npz')
np.savez(out,IMU=np.array(IMU),PIC=np.array(PIC),RING=np.array(RING),CROSS=np.array(CROSS),**{'T_'+k:Z[k] for k in ('t','q','base','turn','est','state','jolt','tip')},layout=int(l))
