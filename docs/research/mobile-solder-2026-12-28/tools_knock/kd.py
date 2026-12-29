"""Practice only: a knock every 5 s, each inside a flash. kd.py <code dir> <from> <to> <seed> <sim args...>  (from-to: print every picture)"""
import sys; code=sys.argv[1]; sys.path.insert(0,code)
import numpy as np, sim, shake, arm3, light, json, os
OUT=sys.argv[6]
a,b,seed=float(sys.argv[2]),float(sys.argv[3]),int(sys.argv[4]); g=np.random.default_rng(seed)
o=shake.Shake.__init__
def init(self,*x,**k):
    o(self,*x,**k); self.knocks=[]; t=7.0
    while t<290:
        T,J,q=g.uniform(.05,.11),g.uniform(10,24),g.uniform(0,2*np.pi)
        self.knocks.append((t,T,J*np.pi/2/T*np.array([np.cos(q),np.sin(q),g.uniform(-.5,.2)]),np.array([g.uniform(-.4,.4),g.uniform(-.2,.2),.55]))); t+=g.uniform(4.5,6.0)
    json.dump([[k[0],float(np.linalg.norm(k[2])*k[1]*2/np.pi)] for k in self.knocks],open(OUT+'.knocks','w'))
if seed: shake.Shake.__init__=init
if b>a:
    from arm import rot
    wh=arm3.Eye3.where
    def where(self,*A):
        r=wh(self,*A); self._w.append('%s peak %.2f here %.2f second %.2f shift %s'%('near' if len(A)>4 and A[4]==.012 else 'far',r[1],r[2],r[3],(1000*(r[0]-A[2][:2])).round(0))); return r
    arm3.Eye3.where=where
    lk=arm3.Eye3.look
    def look(self,*A):
        self._w=[]; p=A[3]; o=lk(self,*A)
        if a<=self.t<=b: print('%.2f us %.2f clean %d fit %.1f/%.1f %s d %s turn %+.3f found %d new %d | %s'%(self.t,self.usable,self.clean,getattr(self,'fit',-1),self.usual(),'TAKEN' if self.taken and self.t_ok==self.t else '-----',(1000*(o[0]-np.array(p))[:2]).round(1),o[0][2]-p[2],self.found,self.new,'; '.join(self._w)))
        return o
    arm3.Eye3.look=look
    se=arm3.ArmController3._see
    def see(self):
        p=self.pose.copy(); v=self.vb.copy(); pl=self.pl; se(self)
        if a<=self.t<=b: print('      belief moved %s mm turn %+.3f, speed %s -> %s mm/s, usual %s, acc offset %s, height %.1f mm'%((1000*(self.pose-p)[:2]).round(1),self.pose[2]-p[2],(1000*v).round(0),(1000*self.vb).round(0),None if self.usualv is None else (1000*self.usualv).round(0),self.oa.round(2),0 if pl is None else 1000*(self.pl[0]-pl[0])))
    arm3.ArmController3._see=see
sys.argv=['sim.py']+sys.argv[5:]; sim.main()
