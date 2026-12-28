"""How much does the cart move when the arm moves? The arm wiggles at 15 frequencies on a standing cart. python3 ident.py <0|1|2> (x, y, z) -> results/rough/ident*.npy. For DEVELOPMENT."""
import sys
import numpy as np, mujoco, warnings, scene
warnings.simplefilter('ignore')
from arm import Own, rot
ax=int(sys.argv[1]); A=np.array([1.,1.6,2.4,3.2,4,4.8,6,8,10,13,17,22,28,36,45])
spec,S=scene.build(1,shake=True); spec.body('cart').pos[0]=-.1; m=spec.compile(); d=mujoco.MjData(m); own=Own()
qa=[m.joint(n).qposadr[0] for n in scene.JOINTS]; act=[m.actuator(n).id for n in ('shoulder_pan','shoulder_lift','elbow','wrist_1','wrist_2','wrist_3')]
q=np.array([-1.9,-1.7,2.2,-2.0,-1.57,1.2]); home=np.array([.02,.46,.15])
for _ in range(60): q,e=own.ik(home,q,1)
d.qpos[qa]=q; d.ctrl[act]=q
for _ in range(2500): mujoco.mj_step(m,d)
g=np.random.default_rng(ax); ph=g.uniform(0,6.28,len(A)); amp=.0025/np.maximum(A,2)*2   # m, falls with frequency
T=40.; f0=1/20.; A=np.round(A/f0)*f0
ref=lambda t:(amp*np.sin(2*np.pi*A*t+ph)).sum()
cart=m.body('cart').id; Y=[]; wait=[]
for k in range(int((T+4)*500)):
    t=k*.002
    if k%4==0:
        r=[]
        for dt in (0,.008):
            p=home.copy(); p[ax]+=ref(t+dt); r.append(own.ik(p,q if not r else r[0],2)[0])
        q=r[0]; d.ctrl[act]=r[0]+.2*(r[1]-r[0])/.008
        R=d.xmat[cart].reshape(3,3); o=d.xpos[cart]+R@np.array(scene.ARM_ON_CART); c=(scene.TOP-o[2])/R[2,2]; n=R.T@[0,0,1.]
        P=o+R[:,2]*c; tip,_,_,_=own.fk(d.qpos[qa]); 
        Y.append(np.r_[t,ref(t),P[0],P[1],c-n[0]/n[2]*home[0]-n[1]/n[2]*home[1],tip-home])
    mujoco.mj_step(m,d)
Y=np.array(Y); Y=Y[Y[:,0]>=4]; t=Y[:,0]
F=lambda y:np.array([2*np.mean((y-y.mean())*np.exp(-2j*np.pi*a*t)) for a in A])
U=F(Y[:,1]); np.set_printoptions(precision=3,suppress=True,linewidth=200)
print('axis','xyz'[ax],'Hz',A)
H=[]
for n,c in (('tip in foot frame',5+ax),('foot x',2),('foot y',3),('metal height at tip',4)):
    G=F(Y[:,c])/U; H.append(G); print(f'{n:20s} gain',np.abs(G),'\n','                     phase',np.degrees(np.angle(G)).round(0))
np.save(f'results/rough/ident{ax}.npy',np.vstack([A,H]))
