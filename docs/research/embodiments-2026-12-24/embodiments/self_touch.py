"""Does the arm touch itself? (diagnosis, reads the simulator): python3 self_touch.py <robot> <lib> <task or path.py> <seed0> <n>
push_force.py leaves contacts between the robot's own bodies out; here only those count: per scene the largest force (N), the seconds over 5 N, which two bodies, and the worst tracking error (rad) meanwhile."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, task, seed0, n = sys.argv[1:6]
prog = task[:-3] + '_prog.py' if task.endswith('.py') else os.path.join(run.PARENT, 'programs5', task + '.py')
run.CFG.update(robot=robot, lib=lib, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog), time_limit=60)
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import json
import mujoco, numpy as np, harness4, programs.harness as K
BIG, S = {}, dict(t=0.0, q=0.0)
FING = {'left_finger', 'right_finger', 'hand'}


def hook(a):
    m, d = a.m, a.d; tot = 0.0
    for i in range(d.ncon):
        b = {m.body(int(m.geom_bodyid[g])).name for g in (d.contact[i].geom1, d.contact[i].geom2)}
        if all(x.startswith('link') or x in FING for x in b) and not b <= FING:
            f = np.zeros(6); mujoco.mj_contactForce(m, d, i, f); tot += float(f[0]); k = '-'.join(sorted(b)); BIG[k] = max(BIG.get(k, 0.0), float(f[0]))
    if tot > 5: S['t'] += a.ctrl_dt; S['q'] = max(S['q'], float(np.abs(d.qpos[:7] - a.a_des).max()))


for h in (harness4, K):
    def mk(B):
        def rb(*a, **k):
            r = B(*a, **k); r._arm.hooks.append(hook); return r
        return rb
    h.Robot = mk(h.Robot)
for s in range(int(seed0), int(seed0) + int(n)):
    BIG.clear(); S.update(t=0.0, q=0.0); r = run.one(s)
    print(json.dumps(dict(task=os.path.basename(task).replace('.py', ''), seed=s, ok=bool(r['success']), self_n=round(max(BIG.values(), default=0.0)), over5_s=round(S['t'], 2), off_rad=round(S['q'], 2), pair=max(BIG, key=BIG.get) if BIG else '')), flush=True)
