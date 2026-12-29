"""drift.py <npz> <from> <to> <step>: true and believed place, speeds, laser corrections and time since a crossing"""
import sys, numpy as np
A=np.load(sys.argv[1]); L=A['L']; a0,b0,dt=map(float,sys.argv[2:5]); t=L[:,0]
pose,vb,oa,pl,rd,lp,lv,lo,ll,lc=L[:,1:4],L[:,4:6],L[:,6:9],L[:,9:12],L[:,12:18],L[:,18:21],L[:,21:23],L[:,23:26],L[:,26:29],L[:,29]
b,R,fv,bl,uv=L[:,30:33],L[:,33:42].reshape(-1,3,3),L[:,42:45],L[:,45],L[:,46:48]
i0=np.searchsorted(t,a0); c,s=np.cos,np.sin; th=np.arctan2(R[:,1,0],R[:,0,0]); q=pose[i0,2]-th[i0]; Q=np.array([[c(q),-s(q)],[s(q),c(q)]])
B=(b[:,:2]-b[i0,:2])@Q.T*1000; E=(pose[:,:2]-pose[i0,:2])*1000; V=np.gradient(B,axis=0)/np.gradient(t)[:,None]; n=R[:,2,:]; sl=-n[:,:2]/n[:,2:3]
for a in np.arange(a0,b0,dt):
    m=(t>=a)&(t<a+dt); k=np.nonzero(m)[0][0]; W=vb[m]; w=np.stack([c(pose[m,2])*W[:,0]-s(pose[m,2])*W[:,1],s(pose[m,2])*W[:,0]+c(pose[m,2])*W[:,1]],1)
    print('%.2f belief-true %5.1f %5.1f mm | speed true %5.1f %5.1f belief %5.1f %5.1f usual %4.1f %4.1f | laser moved %5.2f %5.2f mm speed %5.1f %5.1f crossings %2d of %2d | tilt error %5.2f %5.2f mrad | acc offset %.3f %.3f | blind %.2f'%(a,*(E-B)[k],*V[m].mean(0),*(1000*w.mean(0)),*(1000*uv[k]),*(1000*lp[m][:,:2].sum(0)),*(1000*lv[m].sum(0)),lc[m].sum(),m.sum(),*(1000*(pl[m][:,1:]-sl[m]).mean(0)),*oa[k,:2],bl[k]))
