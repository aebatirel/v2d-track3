"""Are the ring's tilt readings honest? ringerr.py <recs>: error of single readings and of their mean over 0.1, 0.3, 1 s, by number of readings on plain metal. White noise would shrink with the root of the number."""
import sys,numpy as np
W=[1,5,15,50]; R=[]; SEG=[]
for f in sys.argv[1:]:
    Z=np.load(f); t=Z['T_t']; q=Z['T_q']; r=Z['RING']; w,x,y,z=q[:,3:7].T; yaw=Z['T_turn']
    up=np.c_[2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)]                      # world's vertical seen from the foot
    tr=np.c_[-up[:,0]/up[:,2],-up[:,1]/up[:,2]]                          # slopes of the level metal in the foot's frame
    T=np.c_[[np.interp(r[:,0],t,tr[:,i]) for i in (0,1)]].T; m=r[:,1:3]+r[:,4:6]; e=1000*(m-T); n=r[:,6]
    e-=np.median(e[n>70] if (n>70).sum()>200 else e,0)
    R.append(np.c_[r[:,0],e,n]); SEG.append((f,R[-1]))
print('rms mrad, mean of x and y; "white" = single / root of the number')
for a,b in ((15,25),(25,35),(35,45),(45,70),(70,130)):
    o=[]
    for w in W:
        v=[]
        for r in R:
            for i in range(0,len(r)-w,w):
                s=r[i:i+w]
                if (s[:,3]>=a).all() and (s[:,3]<b).all() and s[-1,0]-s[0,0]<w*.02+.1: v.append((s[:,1:3].mean(0)**2).mean())
        o.append((np.sqrt(np.mean(v)) if v else np.nan,len(v)))
    print('%3d-%3d readings: '%(a,b)+'  '.join('%d: %.2f (%d; white %.2f)'%(w,x,n,o[0][0]/np.sqrt(w)) for w,(x,n) in zip(W,o)))
B=[]
for f,r in SEG:
    for i in range(0,len(r)-25,25):
        s=r[i:i+25]; B.append((np.hypot(*s[:,1:3].mean(0)),f,s[0,0],s[:,1:3].mean(0).round(1),s[:,3].mean()))
B.sort(key=lambda b:-b[0]); print('worst half seconds:'); [print('  %-18s %.1f s: %s mrad, %.0f readings'%(b[1],b[2],b[3],b[4])) for b in B[:12]]
