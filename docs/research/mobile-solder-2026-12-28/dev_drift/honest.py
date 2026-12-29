"""One moment, and what the arm says about its own error: honest.py <panel> <state> <LASER mm> <out dir>. Logs, while blind, the arm's sigma (across and along the seam) beside the true error."""
import sys,os,io,contextlib,numpy as np
l,s,L,out=int(sys.argv[1]),int(sys.argv[2]),float(sys.argv[3])/1000,sys.argv[4]
import arm3,reckon,sim
arm3.ArmController3.LASER=L; pr=arm3.ArmController3._predict; H=[]
def p2(self,dt):
    pr(self,dt); a,b=self.unsure(self.s) if len(self.path)>2 else (np.nan,np.nan); i=self._at(self.s) if len(self.path)>2 else 0; P=np.array(self.path[max(0,i-3):i+4]) if len(self.path)>2 else np.zeros((2,2)); d=P[-1]-P[0]; H.append((self.t,a,b,self.t-self.eye.t_ok,*d/max(np.linalg.norm(d),1e-9),*(np.sqrt(np.diag(self.know.P)[:2])),self.know.P[0,1]))
arm3.ArmController3._predict=p2
sys.argv=['sim.py',str(l),out,'--shake','1','--arm','3','--light','1','--resume',f'../v4/f/{l}/at_{s}.pkl','--until',str(s+12),'--arcs',str(s+1),'4.5',str(s+7),'4.5']
with contextlib.redirect_stdout(io.StringIO()): sim.main()
np.save(out+'/honest.npy',np.array(H))
