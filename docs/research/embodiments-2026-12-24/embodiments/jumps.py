"""Does the solver jump on lines, and how far does the hand swing then? (diagnosis): python3 jumps.py <robot> <lib> <task or path.py> <seed0> <n>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, task, seed0, n = sys.argv[1:6]
prog = task[:-3] + '_prog.py' if task.endswith('.py') else os.path.join(run.PARENT, 'programs5', task + '.py')
run.CFG.update(robot=robot, lib=lib, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog), time_limit=60)
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import json
import numpy as np
from embodiments import twofinger as T
C, now, J = T.C, dict(s=0), []
go = T.Arm.may_go


def may_go(self, a, b):
    r = go(self, a, b); far = float(np.abs(b - a).max())
    if far > 0.1:
        p, q = self.flange(a)[0], self.flange(b)[0]
        J.append((round(self.t, 2), round(far, 2), round(1000 * max(np.linalg.norm(self.flange(a + (b - a) * u)[0] - p - u * (q - p)) for u in np.linspace(0, 1, 9)))))
    return r


T.Arm.may_go = may_go
mj = T.SmoothTwoFinger._round
T.SmoothTwoFinger._round = lambda self, *a: (setattr(T.Arm, 'may_go', go), mj(self, *a), setattr(T.Arm, 'may_go', may_go))[1]
for s in range(int(seed0), int(seed0) + int(n)):
    J.clear(); r = run.one(s)
    if J: print(json.dumps(dict(task=os.path.basename(task).replace('.py', ''), seed=s, ok=bool(r['success']), failure=r.get('failure'), jumps=len(J), swing_mm=max(j[2] for j in J), first=J[0])), flush=True)
