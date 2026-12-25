"""Development probe: look_held's `across` on the hanging plate against its true middle, inside my rack program.
python3 probes/heldrack8.py <lib> <seed0> <n>"""
import sys, numpy as np, importlib, importlib.util
sys.path[:0]=['.','probes']; import primitives7 as PR; L=importlib.import_module(sys.argv[1]); o=L.look_held; ctx={}
def lh(r,held,near,axis,*a,**k):
    q=o(r,held,near,axis,*a,**k); m,d,b=ctx['x']; u=np.asarray(axis)/np.linalg.norm(axis); v=np.array([-u[1],u[0]])
    t=float((PR.pose(m,d,b)[0][:2]-np.asarray(near)[:2])@v)
    H=r.hand_points(r.q) if hasattr(r,'hand_points') else None
    print(ctx['s'],'across',None if q is None else round(q.across*1000,1),'true',round(t*1000,1),'error',None if q is None else round((q.across-t)*1000,1),'lean',None if q is None else round(np.degrees(q.lean),1),flush=True); return q
L.look_held=lh
src=open('programs6/rack.py').read().replace('lib6',sys.argv[1]); open(f'/tmp/claude-0/s/075597499440/scratchpad/rack_{sys.argv[1]}_{sys.argv[2]}.py','w').write(src)
sp=importlib.util.spec_from_file_location('p',f'/tmp/claude-0/s/075597499440/scratchpad/rack_{sys.argv[1]}_{sys.argv[2]}.py'); p=importlib.util.module_from_spec(sp); sp.loader.exec_module(p)
import harness4; SK=harness4.load_skill('rack')['main']
for seed in range(int(sys.argv[2]),int(sys.argv[2])+int(sys.argv[3])):
    s,m,d,r,ev,raw=PR.start('rack',seed); names=[m.body(i).name for i in range(m.nbody) if m.body_jntnum[i] and m.jnt_type[m.body_jntadr[i]]==0]
    b=next((n for n in names if n=='plate'),None) or min(names,key=lambda n:np.hypot(*PR.pose(m,d,n)[0][:2])); ctx.update(x=(m,d,b),s=seed); print(seed,'->',p.run(r,SK))
