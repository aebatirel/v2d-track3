"""How far does the hand dip on moves straight in the joints? (diagnosis): python3 dips.py <robot> <lib> <task or path.py> <seed0> <n>
Per move_joints: the lowest point of the hand on the way against the lower of its two ends. One line per dip over 10 mm."""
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
C, add, mj, home = T.C, T.SmoothTwoFinger._add, T.SmoothTwoFinger.move_joints, T.SmoothTwoFinger.home
now = dict(on=False, home=False, n=0, s=0)


def _add(self, S):
    if now['on']:
        now['n'] += 1; e = self._end(); low = lambda c: float(self.hand_points(self._pack(np.asarray(c)[:C.N], np.asarray(c)[C.N]))[:, 2].min())
        z = [low(c) for c in S[::max(1, len(S) // 25)]]; dip = min(low(e), low(S[-1])) - min(z)
        if dip > 0.010: print(json.dumps(dict(task=os.path.basename(task).replace('.py', ''), seed=now['s'], t=round(self._arm.t, 2), home=now['home'], dip_mm=round(1000 * dip), lowest_mm=round(1000 * min(z)), held=bool(self._holding))), flush=True)
    return add(self, S)


def move_joints(self, *a, **k):
    now['on'] = True
    try: return mj(self, *a, **k)
    finally: now['on'] = False


def go_home(self, *a, **k):
    now['home'] = True
    try: return home(self, *a, **k)
    finally: now['home'] = False


T.SmoothTwoFinger._add, T.SmoothTwoFinger.move_joints, T.SmoothTwoFinger.home = _add, move_joints, go_home
for s in range(int(seed0), int(seed0) + int(n)):
    now['s'] = s; run.one(s)
print(json.dumps(dict(moves=now['n'])))
