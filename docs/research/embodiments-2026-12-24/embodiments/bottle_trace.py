"""Diagnostic (reads the simulator): the bottle task, true offset from the coaster against the one the program saw. bottle_trace.py <robot> <seed>..."""
import os, sys
sys.path.insert(0,'/home/user/v2d-track3/docs/research/embodiments-2026-12-24/embodiments')
import run
robot=sys.argv[1]; run.use_robot(robot, os.environ.get('LIB','stock'))
import numpy as np, harness4
U='/home/user/v2d-track3/docs/research/unseen-tasks-2026-12-25-a/'
for seed in map(int,sys.argv[2:]):
    rec=[]
    class Rec:
        size=(960,720); inset=None
        def begin(self,m,d,rb): pass
        def hook(self,rb):
            d=rb.d; B=d.body('bottle'); rec.append((rb.t,B.xpos.copy(),d.body('coaster').xpos.copy(),np.degrees(np.arccos(np.clip(B.xmat[8],-1,1)))))
        def __getattr__(self,k): return lambda *a,**b: None
    r=harness4.run_trial(U+'bottle.py',seed,U+'bottle_prog.py',recorder=Rec(),time_limit=60)
    T=np.array([x[0] for x in rec]); at=lambda t: rec[min(int(np.searchsorted(T,t)),len(rec)-1)]
    out=[]
    for e in r['log']['events']:
        if e['ev'] in('reorient','foot') :
            x=at(e['t']); o=(x[1]-x[2])[:2]*1000; out.append(f"{e['ev']}: true off {o.round(1).tolist()} seen {e.get('off_mm')} tilt {x[3]:.1f} n {e.get('n')}")
    # just before the descent touches: lowest approach
    j=[i for i,x in enumerate(rec) if x[1][2]<0.021 and x[3]<20 and x[0]>8]
    x=rec[j[0]] if j else rec[-1]
    s=r['log']['scene']
    print(robot,seed,r['failure'] or 'OK','play %.1f'%r['play_mm'],'| at the rim: off %.1f mm tilt %.1f'%(np.linalg.norm((x[1]-x[2])[:2])*1000,x[3]),'|',' | '.join(out),flush=True)
