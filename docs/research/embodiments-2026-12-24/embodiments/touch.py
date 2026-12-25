"""Diagnostic (reads the simulator): one body's pose and what touches it, in any harness4 task.
touch.py <robot> <task.py> <prog.py> <seed> <body> <t0> <t1>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, task, prog, seed, body, t0, t1 = sys.argv[1:8]
run.use_robot(robot, os.environ.get('LIB', 'stock'))
import numpy as np, harness4
last, made = [None], []
Base, load = harness4.Robot, harness4.load_program


def _robot(*a, **kw):
    made.append(Base(*a, **kw))
    return made[-1]


def _load(path):                                      # as the scored runs: the queue is run out at the program's end
    p = load(path)

    class P:
        @staticmethod
        def run(rp, sk, **kw):
            x = p.run(rp, sk, **kw)
            getattr(made[0], 'flush', lambda: None)()
            return x
    return P


harness4.Robot, harness4.load_program = _robot, _load


class Rec:
    size = (960, 720); inset = None
    def begin(self, m, d, rb): self.m = m
    def hook(self, rb):
        m, d = self.m, rb.d
        if not float(t0) <= rb.t <= float(t1): return
        T = {}
        for i, c in enumerate(d.contact[:d.ncon]):
            b = [m.body(m.geom_bodyid[g]).name for g in (c.geom1, c.geom2)]
            if body in b and b[0] != b[1]: T[[x for x in b if x != body][0]] = T.get([x for x in b if x != body][0], 0) + 1
        k = tuple(sorted(T))
        if k != last[0] or round(rb.t * 100) % 50 == 0:
            B = d.body(body); last[0] = k
            up = B.xmat.reshape(3, 3)[2, 2]
            tip = d.site('attachment_site').xpos if robot.startswith('ur') else d.site('tcp').xpos
            print('%.2f pos %s tilt %.1f flange %s gap %.1f' % (rb.t, (B.xpos * 1000).round(1), np.degrees(np.arccos(np.clip(up, -1, 1))), (tip * 1000).round(0), 1000 * rb.gap_of(rb.jaw_now()) if hasattr(rb, 'gap_of') else 0), T)
    def __getattr__(self, k): return lambda *a, **b: None


print(harness4.run_trial(task, int(seed), prog, recorder=Rec(), time_limit=60)['failure'])
