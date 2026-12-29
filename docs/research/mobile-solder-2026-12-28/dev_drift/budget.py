"""Where the wrong place at the end of a blind stretch comes from (mm, along x and y of the map): budget.py <who dirs>. For each stretch without a picture >= 1 s: first place error, first speed error x time, then what each source did to the speed (x time left) and to the place."""
import sys,numpy as np,mujoco,warnings; warnings.simplefilter('ignore'); import scene
R=lambda a:np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]); dt=.02; ALL=[]
for p in sys.argv[1:]:
    l=int(p.rstrip('/').split('_')[-2]); spec,S=scene.build(l,shake=True); m=spec.compile(); d=mujoco.MjData(m); b=m.body('base').id
    Z=np.load(p+'/run.npz'); H=np.load(p+'/who.npz'); W,L,LAS=H['ST'],H['LOG'],H['LAS']; t=Z['t']; ok=t>=W[0,0]; n0=np.argmax(ok); A=np.zeros((len(t),2))
    for i in range(n0,len(t)):
        d.qpos[:]=Z['q'][i]; mujoco.mj_kinematics(m,d); n=d.xmat[b].reshape(3,3).T@[0,0,1.]; A[i]=n[0]/n[2],n[1]/n[2]
    E,bb,tu=Z['est'],Z['base'][:,:2],Z['turn']; q0=np.median((E[:,2]-tu)[n0:]); D=E[:,:2]-bb@R(q0).T; see=Z['trust'][:,0]&(Z['usable']>.3); g=see&ok; ref=np.median(D[g],0) if g.sum()>20 else D[n0]
    w=1000*(D-ref); vt=np.gradient(bb@R(q0).T,dt,axis=0); k=np.searchsorted(W[:,0],t).clip(0,len(W)-1); K=W[k]; ve=1000*(K[:,4:6]-vt)
    td=np.interp(t,LAS[:,0],LAS[:,-1]) if len(LAS) else np.zeros(len(t))
    P=L[L[:,1]==1]; sg=K[:,8]; seen=np.zeros(len(t),bool)                      # a picture was used: the belief's sigma along or across falls
    for x in P[:,0][np.hypot(P[:,2],P[:,3])>0]: seen[np.searchsorted(t,x).clip(0,len(t)-1)]=1
    i=n0
    while i<len(t):
        if seen[i]: i+=1; continue
        j=i
        while j+1<len(t) and not seen[j+1]: j+=1
        if t[j]-t[i]>=1:
            a,z=i,j; T=t[z]-t[a]; left=t[z]-t[a:z]; 
            tilt=9810*np.array([R(K[q,3])@(K[q,17:19]-A[q]) for q in range(a,z)]); dtl=(tilt*dt*left[:,None]).sum(0)
            q=(L[:,0]>t[a])&(L[:,0]<=t[z]); f=lambda c:1000*(L[q&(L[:,1]==c)][:,2:4]*(t[z]-L[q&(L[:,1]==c)][:,:1])+L[q&(L[:,1]==c)][:,4:6]).sum(0)
            las,us=f(0),f(2); tot=w[z]-w[a]; v0=ve[a]*T; rest=tot-v0-las-us+0; rest=rest-dtl
            ALL.append(np.r_[l,t[a],T,w[z],v0,dtl,rest,las,us,1000*K[a,14:16]*0]); r=ALL[-1]
            print('%d at %5.1f s, %.1f s: wrong %6.1f %6.1f = speed at the start %6.1f %6.1f + tilt %6.1f %6.1f + rest of the sensor %6.1f %6.1f + laser %6.1f %6.1f + usual %6.1f %6.1f'%tuple(r[:15]))
        i=j+1
A=np.array(ALL); r=lambda k:np.sqrt((A[:,k:k+2]**2).mean()); print('%d stretches, rms: wrong %.1f = start %.1f, tilt %.1f, rest %.1f, laser %.1f, usual %.1f'%(len(A),*(r(k) for k in (3,5,7,9,11,13))))
