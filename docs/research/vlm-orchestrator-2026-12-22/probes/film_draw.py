import os,sys,time,subprocess; sys.path.insert(0,'/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np, mujoco, cv2, harness4 as H
task,seed,npz,out,title,part,parts=sys.argv[1:8]; part,parts=int(part),int(parts)
z=np.load(npz); mod=H.task_module(task); s=mod.sample_scene(np.random.default_rng(int(seed)),None); m=mod.build(s); d=mujoco.MjData(m)
m.vis.quality.shadowsize=1024; m.vis.quality.offsamples=2
r=mujoco.Renderer(m,720,960); idx=list(range(0,len(z['q']),2)); t0=time.time()
n=len(idx); lo,hi=n*part//parts,n*(part+1)//parts
for j in range(lo,hi):
    if os.path.exists(f'{out}_{j:05d}.jpg') and os.path.getsize(f'{out}_{j:05d}.jpg')>1000 and j<n-1: continue
    i=idx[j]; d.qpos[:]=z['q'][i]; mujoco.mj_forward(m,d); r.update_scene(d,camera='view'); f=cv2.cvtColor(r.render(),cv2.COLOR_RGB2BGR)
    for txt,y,sc in ((title,36,0.9),(f"simulated time {z['t'][i]:4.1f} s   (2x speed)",702,0.6)):
        cv2.putText(f,txt,(16,y),cv2.FONT_HERSHEY_SIMPLEX,sc,(0,0,0),5,cv2.LINE_AA); cv2.putText(f,txt,(16,y),cv2.FONT_HERSHEY_SIMPLEX,sc,(255,255,255),2,cv2.LINE_AA)
    if j==n-1:
        ok=bool(z['ok']); t='SUCCESS' if ok else 'FAILED: pillar knocked over'; c=(70,220,70) if ok else (70,70,255)
        cv2.putText(f,t,(16,84),cv2.FONT_HERSHEY_SIMPLEX,1.1,(0,0,0),7,cv2.LINE_AA); cv2.putText(f,t,(16,84),cv2.FONT_HERSHEY_SIMPLEX,1.1,c,3,cv2.LINE_AA)
        for k in range(30): cv2.imwrite(f'{out}_{n+k:05d}.jpg',f,[1,93])
    cv2.imwrite(f'{out}_{j:05d}.jpg',f,[1,93])
print(out,part,hi-lo,'frames',round((time.time()-t0)/max(1,hi-lo),3),'s each')
