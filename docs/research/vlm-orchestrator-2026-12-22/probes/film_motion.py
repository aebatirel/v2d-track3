import os,sys,time,json; sys.path.insert(0,'/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import types; v2=types.ModuleType('imageio.v2'); io=types.ModuleType('imageio'); io.v2=v2; sys.modules.update({'imageio':io,'imageio.v2':v2})
import numpy as np, mujoco, harness4 as H
task,ses,k,seed,out=sys.argv[1:6]
class Rec:
    fps=15; size=(960,720); title=''; frames=(); inset=None; caption=''
    def begin(s,m,d,rb): s.m,s.d,s.t,s.Q=m,d,0.0,[]
    def camera_frame(s,*a): pass
    def hook(s,rb):
        if rb.t+1e-9>=s.t: s.t+=1/s.fps; s.Q.append((rb.t,s.d.qpos.copy(),s.d.mocap_pos.copy()))
    def end(s,res): pass
t0=time.time(); rec=Rec(); res=H.run_trial(task,int(seed),f'{ses}/program_{k}.py',recorder=rec,time_limit=60)
old=next(r for r in map(json.loads,open(f'{ses}/final/trials.jsonl')) if r['seed']==int(seed))
np.savez(out,t=[q[0] for q in rec.Q],q=np.array([q[1] for q in rec.Q]),ok=res['success'],fail=str(res['failure']))
print(os.path.basename(out),'replayed',res['success'],res['failure'],'| scored',old['success'],old['failure'],'|',len(rec.Q),'frames',round(time.time()-t0,1),'s',flush=True)
for w,h in ((640,480),(960,720)):
    r=mujoco.Renderer(rec.m,h,w); t1=time.time()
    for i in range(4): r.update_scene(rec.d,camera='view'); r.render()
    print(w,h,round((time.time()-t1)/4,3),'s per frame', 'offsamples',rec.m.vis.quality.offsamples,'shadow',rec.m.vis.quality.shadowsize); r.close()
