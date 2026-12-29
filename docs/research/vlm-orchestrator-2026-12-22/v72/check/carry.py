"""Does the gentle grip of a dish stay on for the next thing? Franka, any task: python3 carry.py <plain|patched|final> <task.py> <program.py> <seed0> <n>
Prints per scene: result and, for every grip that does not go through pick_for (slide, turn, move_along), the finger force limit in N at that moment. plain: v7.1, patched: the patch as delivered, final: v7.2"""
import json, os, sys
O='/tmp/franka_patch'; B='/tmp/franka_patch/emb/docs/research/embodiments-2026-12-24/handover/bench/'
KIND, task, prog, s0, n = sys.argv[1:6]
os.environ.setdefault('FORCE_NOISE','1'); os.environ.setdefault('YIELD_N','15')
os.environ['V71'] = {'plain':'/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/v71','patched':O+'/v72','final':'/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/v72'}[KIND]
src = open(B+'run7.py').read(); src = src[:src.index("if robot != 'panda':")].replace('os.path.abspath(__file__)', repr(B+'run7.py'))
sys.argv = ['run7.py','panda','plain',task,prog,s0,n]; exec(src)
run.CFG.update(robot='panda', lib='stock', time_limit=60, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog))
run.use_robot('panda','stock'); run.use_robot = lambda *a: None
import lib7
from lib7 import core, paths
SEEN=[]; ARM={}
import harness4, programs.harness as K
for h in (harness4, K):
    def mk(B):
        def rb(*a, **k):
            r = B(*a, **k); ARM['a'] = r._arm; return r
        return rb
    h.Robot = mk(h.Robot)
def watch(mod, name):
    f=getattr(mod,name)
    def g(r,*a,**k):
        arm=ARM['a']
        SEEN.append((name, k.get('tag'), round(float(arm.m.actuator_forcerange[arm.act][...,1].ravel()[0])/2.0,1)))
        return f(r,*a,**k)
    setattr(mod,name,g)
watch(core,'pick'); watch(paths,'pick')
for s in range(int(s0), int(s0)+int(n)):
    SEEN.clear(); r=run.one(s)
    print(json.dumps(dict(kind=KIND, task=os.path.basename(task), seed=s, ok=bool(r['success']), failure=r.get('failure'), error=r.get('error'), grips=SEEN, res={k:v for k,v in r.items() if isinstance(v,(int,float)) and k not in ('seed',)}), default=str), flush=True)
