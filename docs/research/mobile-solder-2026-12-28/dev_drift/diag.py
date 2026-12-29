"""diag.py <who dir> <from> <to>: errors of the belief against the truth, in the map's axes: place, speed, and where the wrong acceleration comes from (tilt; the rest: sensor's offset)."""
import sys,numpy as np,mujoco,warnings; warnings.simplefilter('ignore'); import scene
p=sys.argv[1]; l=int(p.split('_')[-2]); spec,S=scene.build(l,shake=True); m=spec.compile(); d=mujoco.MjData(m); b=m.body('base').id
Z=np.load(p+'/run.npz'); H=np.load(p+'/who.npz'); W=H['ST']; L=H['LOG']; LAS=H['LAS']; t=Z['t']; dt=.02
A=[]
for i in range(len(t)):
    d.qpos[:]=Z['q'][i]; mujoco.mj_kinematics(m,d); n=d.xmat[b].reshape(3,3).T@[0,0,1.]; A.append((n[0]/n[2],n[1]/n[2]))
A=np.array(A); R=lambda a:np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
E,bb,tu=Z['est'],Z['base'][:,:2],Z['turn']; q0=np.median(E[:,2]-tu); see=Z['trust'][:,0]&(Z['usable']>.3); D=E[:,:2]-bb@R(q0).T; ref=np.median(D[see],0) if see.sum()>20 else D[0]
w=1000*(D-ref); vt=np.gradient(bb@R(q0).T,dt,axis=0); k=np.searchsorted(W[:,0],t).clip(0,len(W)-1); K=W[k]; ve=1000*(K[:,4:6]-vt)
turn=1000*(E[:,2]-tu-q0)
print('time state see | place wrong | speed wrong | usual speed | sigma | tilt wrong -> mm/s2 | turn wrong mrad | in these 0.2 s speed changed by: laser, picture, usual, REST (=motion sensor against truth) | crossings, ring flat, share')
for x in np.arange(float(sys.argv[2]),float(sys.argv[3]),.2):
    i=np.searchsorted(t,x); j=min(i+10,len(t)-1); e=(K[i:j,17:19]-A[i:j]).mean(0); a=9810*(R(K[i,3])@e)
    q=(L[:,0]>=t[i])&(L[:,0]<t[j]); f=lambda c:1000*L[q&(L[:,1]==c)][:,2:4].sum(0); s=[f(c) for c in (0,1,2)]; rest=ve[j]-ve[i]-sum(s)
    nn=H['NN']; n=((nn[:,0]>=t[i])&(nn[:,0]<t[j])).sum(); g=LAS[(LAS[:,0]>=t[i])&(LAS[:,0]<t[j])]
    c=lambda v:'%6.1f %6.1f'%tuple(v)
    print('%.1f %-6s %d | %s | %s | %s | %4.1f %4.1f | %s (%4.1f %4.1f) | %4.1f | L %s P %s U %s R %s | %2d %3.0f %.2f jolt %.1f'%(x,Z['state'][i],see[i:j].sum(),c(w[i]),c(ve[i:j].mean(0)),c(1000*K[i,14:16]),*(1000*K[i,8:10]),c(a),*(1000*(K[i:j,17:19]).mean(0)),turn[i],c(s[0]),c(s[1]),c(s[2]),c(rest),n,g[:,4].mean() if len(g) else 0,Z['share'][i],Z['jolt'][i]))
