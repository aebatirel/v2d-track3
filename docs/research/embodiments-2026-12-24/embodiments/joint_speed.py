"""Where a run asks for fast joints: python3 joint_speed.py <robot> <task> <seed>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, task, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
run.use_robot(robot, os.environ.get('LIB', 'stock'))
import numpy as np
from embodiments import ur5e as U
rec = []


class Rec:
    size = (960, 720); inset = None
    def begin(self, m, d, rb): pass
    def hook(self, rb): rec.append(np.r_[rb.t, rb.a_des])
    def __getattr__(self, k): return lambda *a, **b: None


from programs.harness import run_trial
r = run_trial(task, seed, recorder=Rec(), program=os.path.join(run.PARENT, 'programs5', task + '.py'), strict=True, time_limit=60, diagnostics=False, api='v2')
A = np.array(rec); dq = np.diff(A[:, 1:], axis=0) / 0.01
print(robot, task, seed, r['success'], 'peak per joint (pan lift elbow w1 w2 w3)', np.abs(dq).max(0).round(2))
i = np.flatnonzero(np.abs(dq).max(1) > 2.2)
for b in np.split(i, np.flatnonzero(np.diff(i) > 20) + 1) if len(i) else []:
    k = b[int(np.argmax(np.abs(dq[b]).max(1)))]
    print('  t %.2f-%.2f joint %d peak %.1f rad/s; joints there' % (A[b[0], 0], A[b[-1], 0], int(np.argmax(np.abs(dq[k]))), np.abs(dq[k]).max()), A[k, 1:].round(2), 'moved', (A[b[-1] + 1, 1:] - A[b[0], 1:]).round(2))
