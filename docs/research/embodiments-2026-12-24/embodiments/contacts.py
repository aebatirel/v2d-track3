"""Diagnostic (reads the simulator, never used by the layer): which robot parts touch what, when, in one trial.
python3 contacts.py <task> <seed> [body to trace]"""
import os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
task, seed = sys.argv[1], int(sys.argv[2])
trace = sys.argv[3] if len(sys.argv) > 3 else None
run.use_robot('ur5e', os.environ.get('LIB', 'stock'))
import numpy as np
C = collections.OrderedDict()


class Rec:
    size = (960, 720); inset = None
    def begin(self, m, d, rb):
        self.m = m
        self.robot = {b for b in range(m.nbody) if m.body(m.body_rootid[b]).name == 'base'}
    def hook(self, rb):
        m, d = self.m, rb.d
        for c in d.contact[:d.ncon]:
            b = [m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]]
            r = [x in self.robot for x in b]
            if r[0] == r[1]: continue
            o = m.body(b[r.index(False)]).name
            k = (m.body(b[r.index(True)]).name, 'bead' if o.startswith('bead') else o)
            C.setdefault(k, []).append(rb.t)
        if trace and round(rb.t * 100) % 50 == 0:
            b = m.body(trace).id; z = d.xmat[b].reshape(3, 3)[2, 2]
            print(f't {rb.t:.1f} {trace}', (d.xpos[b] * 1000).round(1), 'tilt %.0f' % np.degrees(np.arccos(np.clip(abs(z), 0, 1))), 'F', (rb.force()).round(1))
    def __getattr__(self, k): return lambda *a, **b: None


prog = os.path.join(run.PARENT, 'programs5', task + '.py')
if task in run.KIT_TASKS:
    from programs.harness import run_trial
    res = run_trial(task, seed, recorder=Rec(), program=prog, strict=True, time_limit=60, diagnostics=False, api='v2')
else:
    import harness4
    res = harness4.run_trial(os.path.join(run.SEALED, task + '.py'), seed, prog, recorder=Rec(), time_limit=60)
for k, t in C.items(): print(k, 'ticks', len(t), 'from %.2f to %.2f' % (t[0], t[-1]))
print(res['success'], res['failure'])
