"""Are the crossings independent readings? crosserr.py <recs>: error of single crossings against the truth and of their mean over 0.1 .. 2 s. Independent ones would shrink with the root of their number."""
import sys,numpy as np; sys.path.insert(0,'.'); from replay2 import load
S=[]
for f in sys.argv[1:]:
    D=load(f); C=D['CROSS']; t=D['T_t']; T=np.c_[[np.interp(C[:,0],t,D['true'][:,i]) for i in (0,1)]].T
    e=1000*(C[:,6]+((C[:,3:5]-T)*C[:,1:3]).sum(1)); S.append(np.c_[C[:,0],e])
E=np.concatenate([s[:,1] for s in S]); print(len(E),'crossings: rms %.2f median |e| %.2f 95 %% %.2f mm, mean %.2f'%(np.sqrt((E**2).mean()),np.median(abs(E)),np.percentile(abs(E),95),E.mean()))
for w in (.02,.05,.1,.2,.5,1,2,4):
    v=[];n=[]
    for s in S:
        for a in np.arange(s[0,0],s[-1,0]-w,w):
            q=s[(s[:,0]>=a)&(s[:,0]<a+w)]
            if len(q)>.3*w*60 and len(q)>0: v.append(q[:,1].mean()); n.append(len(q))
    v=np.array(v); print('mean over %.2f s (%.0f crossings): rms %.2f mm; independent would be %.2f; one reading must count as %.1f mm'%(w,np.mean(n),np.sqrt((v**2).mean()),np.sqrt((E**2).mean()/np.mean(n)),np.sqrt((v**2).mean()*np.mean(n))))
