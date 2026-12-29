"""How wrong the motion sensor's own speed change is over 0.25 s, against the strongest shake in that window; and what makes it wrong: tilt belief, sensor offset, the rest"""
import numpy as np,sys
from collections import defaultdict
G=9.81; out=defaultdict(list)
for f in sys.argv[1:]:
    L=np.load(f)['L']; t=L[:,0]; pose=L[:,1:4]; vb=L[:,4:6]; oa=L[:,6:9]; pl=L[:,9:12]; rd=L[:,12:18]; lv=L[:,21:23]; b=L[:,30:33]; R=L[:,33:42].reshape(-1,3,3); bl=L[:,45]; M=L[:,48:54]; sh=L[:,54]; v0=L[:,55:57]
    th=np.unwrap(np.arctan2(R[:,1,0],R[:,0,0])); q=pose[:,2]-th
    ok=(bl<.3); q0=np.interp(t,t[ok],q[ok])                       # map against world, slowly
    q0=np.median(q0[t>8]); Q=np.array([[np.cos(q0),-np.sin(q0)],[np.sin(q0),np.cos(q0)]])
    B=b[:,:2]@Q.T; V=np.gradient(B,axis=0)/np.gradient(t)[:,None]
    corr=np.where((bl>.15)[:,None],M[:,2:4],lv); din=vb-v0-corr
    n=R[:,2,:]; sl=-n[:,:2]/n[:,2:3]; dt=np.diff(t,prepend=t[0]-.008)
    te=-G*(pl[:,1:]-sl)                                            # sign checked below
    for a in np.arange(8,t[-1]-.3,.125):
        m=(t>=a)&(t<a+.25); k=np.nonzero(m)[0]
        e=din[m].sum(0)-(V[k[-1]]-V[k[0]]); te_=(te[m]*dt[m,None]).sum(0)
        out['sh'].append(sh[m].max()); out['e'].append(e); out['te'].append(te_); out['bl'].append(bl[k[0]])
sh=np.array(out['sh']); e=1000*np.array(out['e']); te=1000*np.array(out['te']); bl=np.array(out['bl'])
print('correlation of the error with the tilt error times g: x %.2f y %.2f'%tuple(np.corrcoef(e[:,i],te[:,i])[0,1] for i in (0,1)))
for a,b in ((0,.3),(.3,.6),(.6,1),(1,1.6),(1.6,2.5),(2.5,4),(4,9)):
    m=(sh>=a)&(sh<b)
    if m.sum()>3: print('shake %.1f-%.1f n %3d | speed error gained in 0.25 s: rms %5.1f %5.1f p90 %5.1f mm/s | from tilt: rms %5.1f %5.1f | rest after best sign: rms %5.1f %5.1f'%(a,b,m.sum(),*np.sqrt((e[m]**2).mean(0)),np.percentile(np.abs(e[m]),90),*np.sqrt((te[m]**2).mean(0)),*np.minimum(np.sqrt(((e[m]-te[m])**2).mean(0)),np.sqrt(((e[m]+te[m])**2).mean(0)))))
