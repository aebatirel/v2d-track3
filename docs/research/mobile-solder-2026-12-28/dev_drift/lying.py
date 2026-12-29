"""A camera that lies: from T on, for D seconds, every picture that is used says the foot moves V mm/s more than it does. Does the iron stay where it is, and does the arm find back? lying.py <state.pkl> <until> <out> <T> <D> <V> [sim options]
Not a real fault, only a way to make a belief run on purpose. And: from T on nothing fits for 5 s (V = 0), as over bare metal at the end of the panel, then a flash."""
import sys,os,io,contextlib,numpy as np
pk,until,out,T,D,V=sys.argv[1:7]; T,D,V=float(T),float(D),float(V)/1000; ex=sys.argv[7:]
import arm3,sim
E=arm3.Eye3; look=E.look; st={'new':None}
def l2(self,rgb,depth,q,pose):
    t=self.t
    if V==0 and T<=t<T+D and self.new==st.get('n0',self.new):          # no match: hide the picture's texture from the matcher
        st.setdefault('n0',self.new); acc,wh=self.accept,self.where; self.accept=lambda p,f: setattr(self,'fit',0.0 if f is None else f) or setattr(self,'taken',False) or False; self.where=lambda *a: (np.array(a[2][:2]),0.0,0.0,1.0)
        try: return look(self,rgb,depth,q,pose)
        finally: del self.accept,self.where
    r=look(self,rgb,depth,q,pose)
    if V and T<=t<T+D and self.taken and self.new==st.setdefault('n0',self.new):
        p=np.array(pose)+[V*.1,0,0]; self.moved=p-pose; return p,r[1]
    return r
E.look=l2; AG=[]
a0=arm3.ArmController3._again
def a1(self): AG.append(round(self.t,2)); a0(self)
arm3.ArmController3._again=a1
l=os.path.basename(os.path.dirname(pk)).split('_')[0]; sys.argv=['sim.py',l,out,'--shake','1','--arm','3','--light','1','--until',until,'--resume',pk]+ex
with contextlib.redirect_stdout(io.StringIO()): sim.main()
import json; f=json.load(open(out+'/score.json'))['fault']; print('FAULT' if f else 'no fault',f or ''); Z=np.load(out+'/run.npz'); t=Z['t']; tip=1000*(Z['tip'][:,:2]-Z['base'][:,:2]); v=np.hypot(*np.gradient(1000*Z['tip'][:,:2],axis=0).T)*50; print('given up at',AG)
q=Z['est'][:,2]-Z['turn']; a=-np.median(q[:20]); d=1000*(Z['est'][:,:2]@np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]).T-Z['base'][:,:2]); d-=np.median(d[:20],0)
on=Z['work']&(Z['force']>.4)&(Z['tip'][:,2]<.7012)
for k in range(0,len(t),max(1,len(t)//int(os.environ.get('ROWS',26)))): print('%.2f %-8s used %d belief off %s tip from foot %s speed %.0f jolt %.1f err %.1f on %d arc %d'%(t[k],Z['state'][k],Z['trust'][k,0],d[k].round(0),tip[k].round(0),v[max(0,k-5):k+1].max(),Z['jolt'][k],1000*Z['err'][k],on[k],Z['arc'][k]))
w=t>=T; print('after T: iron at most %.0f mm/s, jolt %.1f, on the metal at most %.1f mm beside'%(np.percentile(v[w],99.5),Z['jolt'][w].max(),(1000*Z['err'][w&on]).max() if (w&on).any() else 0))
