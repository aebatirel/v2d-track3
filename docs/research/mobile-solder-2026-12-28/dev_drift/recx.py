"""Which crossings the reckoner is fed: recx.py <state.pkl> <until> <out.npz> [sim options]: time, normal, what it says, noise, believed place of the foot"""
import sys,os,io,contextlib,numpy as np
pk,until,out=sys.argv[1:4]; ex=sys.argv[4:]
import arm3,sim,reckon
C=[]; c0=reckon.Reckoner.crossing; AR=[None]; pr=arm3.ArmController3._predict
def p2(self,dt): AR[0]=self; pr(self,dt)
arm3.ArmController3._predict=p2
def c1(self,n,along,r):
    x=self.x.copy(); c0(self,n,along,r); C.append((AR[0].t,*n,1000*(along-n@x[:2]),1000*np.sqrt(r),*(1000*(self.x[:2]-x[:2])),*(1000*(self.x[2:4]-x[2:4])),1000*AR[0].s))
reckon.Reckoner.crossing=c1; arm3.Reckoner.crossing=c1
l=os.path.basename(os.path.dirname(pk)); o=out[:-4]+'_run'; sys.argv=['sim.py',l,o,'--shake','1','--arm','3','--light','1','--until',until,'--resume',pk]+ex
with contextlib.redirect_stdout(io.StringIO()): sim.main()
np.savez(out,C=np.array(C))
C=np.array(C)
for a in np.arange(C[0,0],C[-1,0],.1):
    s=C[(C[:,0]>=a)&(C[:,0]<a+.1)]
    for sgn,q in (('along travel',s[abs(s[:,1])>.7]),('across',s[abs(s[:,1])<=.7])):
        if len(q): print('%.2f %-12s %2d crossings, normal %5.2f %5.2f, off by %5.2f mm (noise %.2f), moved place %5.2f %5.2f, speed %5.2f %5.2f, tip at %.0f'%(a,sgn,len(q),*q[:,1:3].mean(0),q[:,3].mean(),q[:,4].mean(),*q[:,5:7].sum(0),*q[:,7:9].sum(0),q[:,9].mean()))
