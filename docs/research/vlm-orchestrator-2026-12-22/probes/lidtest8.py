"""Development probe: a lid lying beside its box and boxes nudged by a few mm: what see() makes of them (toybox, no arm motion)."""
import sys, numpy as np, mujoco
sys.path[:0]=['.','probes']; import primitives7 as PR, lib61
bad=0; n=0
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    s,m,d,r,ev,raw=PR.start('toybox',seed); g=np.random.default_rng(seed)
    names=[m.body(i).name for i in range(m.nbody) if m.body_jntnum[i] and m.jnt_type[m.body_jntadr[i]]==0]
    def put(b,xy,z,yaw=None):
        j=m.jnt_qposadr[m.body_jntadr[m.body(b).id]]; d.qpos[j:j+2]=xy; d.qpos[j+2]=z
        d.qvel[m.jnt_dofadr[m.body_jntadr[m.body(b).id]]:][:6]=0
    sc=lib61.see(r); lid=sc.find('lid')
    if lid is None: print(seed,'no lid at first'); continue
    L=next(x for x in names if 'lid' in x); T=next(x for x in names if x not in (L,) and 'box' not in x); B=next(x for x in names if 'box' in x)
    j=lambda b: m.jnt_qposadr[m.body_jntadr[m.body(b).id]]
    spot=lib61.place_aside(r,lid,z=0.007)
    put(L,spot.xy,0.012); mujoco.mj_forward(m,d); raw.hold(0.5)
    k1=[p.kind for p in lib61.see(r).parts]
    for step in range(3):                       # the box (and what is in it) is nudged by 6 mm, three times
        a=g.uniform(0,2*np.pi); d.qpos[j(B):j(B)+2]+=0.006*np.array([np.cos(a),np.sin(a)])
        if step==0: put(T,d.qpos[j(B):j(B)+2]+0.005,0.02)
        else: d.qpos[j(T):j(T)+2]+=0.006*np.array([np.cos(a),np.sin(a)])
        mujoco.mj_forward(m,d); raw.hold(0.4); ks=sorted(p.kind for p in lib61.see(r).parts); n+=1
        ok=ks.count('lid')==1 and ks.count('tray')==1 and len(ks)<=3
        bad+=not ok
        if not ok: print(seed,'after nudge',step,ks,'(before',k1,')')
print('looks',n,'wrong',bad)
