"""Every 8 ms step of the belief, with what the laser changed, beside the truth. st.py <code> <seed or 0> <out.npz> <sim args>"""
import sys; sys.path.insert(0,sys.argv[1]); seed=int(sys.argv[2]); out=sys.argv[3]
import numpy as np, mujoco; from arm import rot
src=open('/tmp/claude-0/s/075597499440/scratchpad/li/kd.py').read().split("if seed:")[0].replace('OUT=sys.argv[6]','OUT=out').replace('a,b,seed=float(sys.argv[2]),float(sys.argv[3]),int(sys.argv[4]); ','').replace('code=sys.argv[1]; sys.path.insert(0,code)','')
exec(src)
if seed: shake.Shake.__init__=init
S={}; fw=mujoco.mj_step
def step(m,d,*x): S['m'],S['d']=m,d; return fw(m,d,*x)
mujoco.mj_step=step
L=[]; RAW=[]; C=arm3.ArmController3; la=C._laser; pr=C._predict
def laser(self,*x):
    p,v,o,l=self.pose.copy(),self.vb.copy(),self.oa.copy(),self.pl.copy(); tc=self.t_cross; RAW.append(np.r_[self.t,x[0][0],x[0][1],x[1],self.pl,S['d'].qpos[[S['m'].joint(n).qposadr[0] for n in __import__('scene').JOINTS]],S['d'].xmat[S['m'].body('base').id],S['d'].xpos[S['m'].body('base').id]]); la(self,*x); self._L=np.r_[self.pose-p,self.vb-v,self.oa-o,self.pl-l,self.t_cross>tc]
M=np.zeros(6)
if hasattr(C,'_mend'):
    me=C._mend
    def mend(self,u): M[:]+=u; me(self,u)
    C._mend=mend
def predict(self,dt):
    M[:]=0; v0=self.vb.copy()
    self._L=np.zeros(12); r=self.reading; pr(self,dt); m,d=S['m'],S['d']; b=m.body('base').id; s=m.site('foot').id; R=d.site_xmat[s].reshape(3,3)
    L.append(np.r_[self.t,self.pose,self.vb,self.oa,np.zeros(3) if self.pl is None else self.pl,np.zeros(6) if r is None else r,self._L,d.xpos[b],R.ravel(),d.sensordata[m.sensor('foot_vel').adr[0]:][:3],self.t-self.eye.t_ok,self.usualv if self.usualv is not None else (np.nan,np.nan),M,self.shake,v0,np.sqrt(np.diag(self.know.P)) if hasattr(self,'know') else np.zeros(6),self.t-self.t_cross])
C._laser=laser; C._predict=predict
sys.argv=['sim.py']+sys.argv[4:]
try: sim.main()
finally: np.savez(out,L=np.array(L),RAW=np.array(RAW))
