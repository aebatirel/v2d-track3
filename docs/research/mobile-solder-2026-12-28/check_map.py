"""Is the seam in the picture where the scoring thinks it is? python3 check_map.py  (wanted: 1.0 and about 0)"""
import scene, mujoco, numpy as np, cv2, warnings; warnings.simplefilter('ignore')
spec,S=scene.build(1); spec.worldbody.add_camera(name='top',pos=[.4,0,scene.TOP+1.0],xyaxes=[1,0,0,0,1,0],fovy=50)
m=spec.compile(); d=mujoco.MjData(m); d.qpos[m.joint('shoulder_pan_joint').qposadr[0]]=-1.57; mujoco.mj_forward(m,d)
r=mujoco.Renderer(m,900,1600); r.update_scene(d,'top'); im=r.render()[...,::-1].copy()
f=450/np.tan(np.radians(25)); P=S[0]; 
dens=np.vstack([np.linspace(P[i],P[i+1],60) for i in range(len(P)-1)])
u=800+f*(dens[:,0]-.4); v=450-f*dens[:,1]
ok=(u>5)&(u<1595)&(v>5)&(v<895)
g=im.mean(2)
print('dark on the seam as computed:', np.mean([g[int(round(b)),int(round(a))]<60 for a,b in zip(u[ok],v[ok])]), ' y flipped:', np.mean([g[int(round(900-b)),int(round(a))]<60 for a,b in zip(u[ok],v[ok])]))
