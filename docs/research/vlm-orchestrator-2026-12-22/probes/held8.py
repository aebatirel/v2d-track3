"""Development probe: look_held's `across` (middle of a hanging part) against the true pose, for parts of the existing tasks.
python3 probes/held8.py <lib> <task:seedblock:kind> <seed0> <n>"""
import sys, numpy as np, importlib
sys.path[:0]=['.','probes']; import primitives7 as PR; L=importlib.import_module(sys.argv[1])
task,sb,kind=sys.argv[2].split(':'); E=[]
for seed in range(int(sb)+int(sys.argv[3]),int(sb)+int(sys.argv[3])+int(sys.argv[4])):
    s,m,d,r,ev,raw=PR.start(task,seed); sc=L.see(r); names=[m.body(i).name for i in range(m.nbody) if m.body_jntnum[i] and m.jnt_type[m.body_jntadr[i]]==0]
    c=[p for p in sc.all(kind) if p.length<0.11]
    if not c: print(task,seed,'no part'); continue
    p=c[seed%len(c)]; b=min(names,key=lambda n:np.linalg.norm(PR.pose(m,d,n)[0][:2]-p.center)); off=PR.pose(m,d,b)[0][:2]-p.center
    if np.linalg.norm(off)>0.012: print(task,seed,'body not centred',np.round(off*1000)); continue
    pl=L.place_aside(r,p,scene=sc)
    if pl is None: print(task,seed,'no spot'); continue
    held,why=L.pick_for(r,p,pl)
    if why: print(task,seed,why); continue
    L.carry(r,held,np.r_[pl.xy,0.05],turn=held.plan.info.get('turn',0.0),clear=[]); r.hold(0.3); raw.flush()
    now=held.where(r)[:2]
    for a in (0.0,np.pi/2,np.arctan2(now[1],now[0]),np.arctan2(now[1],now[0])+np.pi/2):
        u=np.array([np.cos(a),np.sin(a)]); q=L.look_held(r,held,now,u,sc.P_all)
        if q is None: continue
        true=float((PR.pose(m,d,b)[0][:2]-now)@np.array([-u[1],u[0]])); E.append((q.across-true)*1000)
        x=q.get('covered','-') if hasattr(q,'get') else '-'
        print(task,seed,p.kind,round(p.width*1000),'axis',round(np.degrees(a)),'across',round(q.across*1000,1),'true',round(true*1000,1),'error',round(E[-1],1),x,flush=True)
E=np.abs(E); print(task,'n',len(E),'median',np.median(E).round(1) if len(E) else None,'max',E.max().round(1) if len(E) else None)
