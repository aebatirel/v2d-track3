"""Pictures of one trial (4 columns x 3 rows, evenly spaced): python3 film.py <task> <seed> <out.png> [robot] [t0 t1]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
task, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
robot = sys.argv[4] if len(sys.argv) > 4 else 'ur5e'
t0, t1 = (float(sys.argv[5]), float(sys.argv[6])) if len(sys.argv) > 6 else (0, 1e9)
run.use_robot(robot, os.environ.get('LIB', 'stock'))
import cv2, mujoco, numpy as np


class Rec:
    size = (960, 720)
    inset = None
    def begin(self, m, d, rb): self.r, self.f, self.n = mujoco.Renderer(m, 360, 480), [], 0
    def hook(self, rb):
        self.n += 1
        if self.n % 25 == 0 and t0 <= rb.t <= t1:
            c = mujoco.MjvCamera(); c.lookat[:] = [0.15, 0, 0.08]; c.distance = 0.95 if t1 > 1e8 else 0.45; c.azimuth = 140; c.elevation = -25
            self.r.update_scene(rb.d, c); im = cv2.cvtColor(self.r.render(), cv2.COLOR_RGB2BGR)
            cv2.putText(im, f'{rb.t:.1f}s', (8, 24), 0, 0.8, (255, 255, 255), 2); self.f.append(im)
    def __getattr__(self, k): return lambda *a, **b: None


rec = Rec()
prog = os.path.join(run.PARENT, 'programs5', task + '.py')
if task in run.KIT_TASKS:
    from programs.harness import run_trial
    res = run_trial(task, seed, recorder=rec, program=prog, strict=True, time_limit=60, diagnostics=False, api='v2')
else:
    import harness4
    res = harness4.run_trial(os.path.join(run.SEALED, task + '.py'), seed, prog, recorder=rec, time_limit=60)
F = [rec.f[int(i)] for i in np.linspace(0, len(rec.f) - 1, 12)]
cv2.imwrite(out, np.vstack([np.hstack(F[4 * k:4 * k + 4]) for k in range(3)]))
print(res['success'], res['failure'])
