"""Best stable settings for the forecast in arm2.py, from ident.py and the shake of a still arm (ride*.npy). python3 design.py results/rough <seed> <delay s> <margin>. For DEVELOPMENT."""
import sys, numpy as np
from scipy.optimize import differential_evolution
dirn=sys.argv[1]; tau=float(sys.argv[3])
D=[np.load(f'{dirn}/ident{a}.npy') for a in range(3)]
A=D[0][0].real; f=np.geomspace(1,45,240); w=2*np.pi*f; s=1j*w
def ip(z): return np.interp(np.log(f),np.log(A),np.abs(z))*np.exp(1j*np.interp(np.log(f),np.log(A),np.unwrap(np.angle(z))))
Ht=[ip(D[a][1]) for a in range(3)]; G=np.array([[ip(D[a][2+i]) for a in range(3)] for i in range(3)])
from scipy.signal import welch, detrend
Sd=0
for l in (1,2,3,4):
    X=np.load(f'results/rough/ride{l}.npy')[300:-100]; ff,p=welch(X[:,:3],100,nperseg=1024,axis=0,detrend='linear'); Sd=Sd+np.interp(f,ff,p.sum(1))/4
dw=np.gradient(f)
lp=lambda fc,z:1/(1+2*z*s/(2*np.pi*fc)+(s/(2*np.pi*fc))**2)
def P(p):
    Tv,Ta,fv,zv=p
    return 1+(Tv*s+.5*Ta*Ta*s*s)*lp(fv,zv)
SM=float(sys.argv[4])
K=np.array([-1,-1,1.]); d=np.exp(-1j*w*tau)
def cost(p,full=False):
    p_=P(p); L=G*K[None,:,None]*(p_*d)[None,None]
    M=np.moveaxis(np.eye(3)[:,:,None]-L,2,0); sm=np.linalg.svd(M,compute_uv=False)[:,-1]; wind=np.unwrap(np.angle(np.linalg.det(M)))
    err=np.max([np.abs(1-p_*d*h) for h in Ht],0); left=err/sm
    if full: return dict(rms_in=np.sqrt((Sd*dw).sum()).round(2),rms_left=np.sqrt((Sd*left**2*dw).sum()).round(2),smin=sm.min().round(2),at=f[sm.argmin()].round(1),wind=(wind[-1]-wind[0]).round(1),left={q:left[np.argmin(abs(f-q))].round(2) for q in (1,2,3.2,4.5,5.5,7,10,15)},P28=np.abs(p_[np.argmin(abs(f-28))]).round(1))
    return np.sqrt((Sd*left**2*dw).sum())+.02*left[f>8].mean()+20*max(0,SM-sm.min())+5*max(0,abs(wind[-1]-wind[0])-1.6)
r=differential_evolution(cost,[(.0,.09),(0,.09),(2,60),(.4,1.2)],seed=int(sys.argv[2]),maxiter=150,popsize=14,tol=1e-6)
np.set_printoptions(precision=3,suppress=True); print(dirn[-5:],r.x,round(r.fun,2),cost(r.x,True))
