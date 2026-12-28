"""How far off the seen table area is, before and after SelfCal (diagnosis: reads the true camera): python3 cal_check.py panda changed5 <task> <seed0> <n>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, task, s0, n = sys.argv[1:6]
prog = task[:-3] + '_prog.py' if task.endswith('.py') else os.path.join(run.PARENT, 'programs5', task + '.py')
run.CFG.update(robot=robot, lib=lib, time_limit=60, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog))
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import mujoco, numpy as np
from embodiments import twofinger as T
from sim.pick_place import CAM_NOMINAL
fit, R = T.SelfCal.fit, []


def spy(self, P, q):
    ok = fit(self, P, q); d = self.robot._d; c = self.robot._cam.cid
    Rt, pt = d.cam_xmat[c].reshape(3, 3), d.cam_xpos[c]
    X = np.array([[x, y, 0.03] for x in (0.1, 0.17, 0.24) for y in (-0.15, 0, 0.13)])       # true places
    seen = (X - pt) @ Rt @ T.RCAL.T + CAM_NOMINAL['pos']                                     # where the nominal camera puts them
    a, b = seen - X, self.apply(seen) - X
    R.append((np.linalg.norm(a[:, :2], axis=1), np.linalg.norm(b[:, :2], axis=1))); print(ok, 'before %.1f mm  after %.1f mm (worst place %.1f)' % (1000 * R[-1][0].mean(), 1000 * R[-1][1].mean(), 1000 * R[-1][1].max()), self.info, flush=True)
    raise KeyboardInterrupt


T.SelfCal.fit = spy
for s in range(int(s0), int(s0) + int(n)):
    try: run.one(s)
    except KeyboardInterrupt: pass
A = 1000 * np.array(R); print(task, 'median before %.2f after %.2f; 95 %% before %.2f after %.2f; worst before %.2f after %.2f mm' % tuple(f(A[:, k]) for f in (np.median, lambda v: np.percentile(v, 95), np.max) for k in (0, 1)))
