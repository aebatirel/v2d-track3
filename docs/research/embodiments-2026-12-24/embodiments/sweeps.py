"""How far does the hand move sideways while low on moves straight in the joints? (diagnosis): python3 sweeps.py <robot> <lib> <task or path.py> <seed0> <n>
Per move_joints whose hand is below DIP_LOW somewhere: sweep_mm = the farthest a low point of the hand gets, sideways, from both its places at the two ends. detour: _round chose the way."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, task, seed0, n = sys.argv[1:6]
assert 70000 <= int(seed0) < 80000, 'seeds 70000-79999 only (PLAN.md)'
prog = task[:-3] + '_prog.py' if task.endswith('.py') else os.path.join(run.PARENT, 'programs5', task + '.py')
run.CFG.update(robot=robot, lib=lib, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog), time_limit=60)
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import json
import numpy as np
from embodiments import twofinger as T
C, X = T.C, T.SmoothTwoFinger
rd, add, mj = X._round, X._add, X.move_joints
now = dict(on=False, det=False, s=0, n=0)


def sweep(self, S, low=0.10):
    P = np.array([self.hand_points(self._pack(np.asarray(c)[:C.N], np.asarray(c)[C.N])) for c in S])
    far = np.minimum(np.linalg.norm(P[:, :, :2] - P[0, :, :2], axis=2), np.linalg.norm(P[:, :, :2] - P[-1, :, :2], axis=2))
    return float(np.where(P[:, :, 2] < low, far, 0).max()), float(P[:, :, 2].min())


def _round(self, *a):
    w = rd(self, *a); now['det'] = w is not None; return w


def _add(self, S):
    if now['on']:
        now['n'] += 1; A = np.atleast_2d(S); w, z = sweep(self, np.vstack([self._end(), A[::max(1, len(A) // 40)], A[-1]]))
        if w > 0.005: print(json.dumps(dict(task=os.path.basename(task).replace('.py', ''), seed=now['s'], t=round(self._arm.t, 2), detour=now['det'], sweep_mm=round(1000 * w), lowest_mm=round(1000 * z), held=bool(self._holding))), flush=True)
    return add(self, S)


def move_joints(self, *a, **k):
    now['on'], now['det'] = True, False
    try: return mj(self, *a, **k)
    finally: now['on'] = False


X._round, X._add, X.move_joints = _round, _add, move_joints
for s in range(int(seed0), int(seed0) + int(n)):
    now['s'] = s; r = run.one(s); print(json.dumps(dict(seed=s, ok=bool(r['success']))), flush=True)
print(json.dumps(dict(moves=now['n'])))
