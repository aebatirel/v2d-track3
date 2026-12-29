import numpy as np, glob, sys
F=[f for g in sys.argv[1:] for f in glob.glob(g)]
rot=lambda a:np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
AC={k:[] for k in (0,.2,.4,.6,1.0,1.5,2,3,5)}; EV={}; EP={}
sp=[]
for f in F:
    Z=np.load(f); t=Z['t']; dt=np.median(np.diff(t)); b=Z['base'][:,:2]; e=Z['est']; n=int(round(.3/dt))
    if len(t)<400: continue
    v=(b[n:]-b[:-n])/(.3); tv=t[n:]                               # speed over the last 0.3 s
    m=tv>8; v=v[m]; tv=tv[m]; med=np.median(v[:,0]); sp.append((f.split('/')[-2],med*1000,v[:,0].std()*1000,np.percentile(np.abs(v[:,0]-med),68)*1000))
    x=np.clip(v[:,0]-med,-.02,.02)
    for k in AC:
        j=int(round(k/dt)); a=x[:-j] if j else x; c=x[j:]; AC[k].append((np.mean(a*c)/np.mean(x*x)))
    cam=Z['trust'][:,0]; off=Z['turn']-e[:,2]
    B=np.array([rot(-o)@p for o,p in zip(off,b)])                 # truth turned into the belief's map
    d=e[:,:2]-B
    i=np.nonzero(cam[:-1]&~cam[1:])[0]
    for i0 in i:
        if t[i0]<8: continue
        i1=i0+1
        while i1<len(cam) and not cam[i1]: i1+=1
        for T in (.3,.5,.8,1.0,1.5,2,3):
            j=i0+int(round(T/dt))
            if j<i1:
                q=(d[j]-d[i0]); EP.setdefault(T,[]).append(1000*q)
print('speed of the cart: panel, median, std, 68%% : %s'%[(a,round(b,1),round(c,1),round(d,1)) for a,b,c,d in sp])
print('autocorrelation of the speed about its median:',{k:round(float(np.mean(v)),2) for k,v in AC.items()})
for T,v in EP.items():
    v=np.array(v); print('blind for %.1f s: n %d, drift of the belief: along x rms %.2f median|.| %.2f p90 %.2f max %.1f, across y rms %.2f p90 %.2f max %.1f mm'%(T,len(v),np.sqrt((v[:,0]**2).mean()),np.median(abs(v[:,0])),np.percentile(abs(v[:,0]),90),abs(v[:,0]).max(),np.sqrt((v[:,1]**2).mean()),np.percentile(abs(v[:,1]),90),abs(v[:,1]).max()))
