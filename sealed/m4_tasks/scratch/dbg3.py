"""Print robot-vs-scene contacts over time for one oracle trial."""
import sys
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np, mujoco
import harness4
task, prog, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
t0, t1 = float(sys.argv[4]), float(sys.argv[5])
ROBOT = None
class Rec:
    size = (960, 720)
    def begin(self, m, d, rb):
        self.m, self.d = m, d
        global ROBOT
        ROBOT = {m.body(i).name for i in range(m.nbody) if m.body(i).name in ('base','shoulder','upper_arm','lower_arm','wrist','gripper','moving_jaw_so101_v1')}
        self.k = 0
    def hook(self, rb):
        self.k += 1
        if not (t0 < rb.t < t1) or self.k % 5: return
        m, d = self.m, self.d
        out = set()
        for c in d.contact[:d.ncon]:
            b1, b2 = m.body(m.geom_bodyid[c.geom1]).name, m.body(m.geom_bodyid[c.geom2]).name
            if (b1 in ROBOT) != (b2 in ROBOT):
                out.add(f'{b1}/{m.geom(c.geom1).name}-{b2}/{m.geom(c.geom2).name}')
        if out:
            tcp = d.site_xpos[m.site('tcp').id]
            print(f't={rb.t:.2f} tcp={np.round(tcp,3)} cab={np.round(d.xpos[m.body(sys.argv[6]).id],3) if len(sys.argv)>6 else ""} {sorted(out)}')
    def end(self, result): pass
res = harness4.run_trial(task, seed, prog, recorder=Rec(), oracle=True, time_limit=60)
res.pop('log'); print(res)
