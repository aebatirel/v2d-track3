"""Diagnostic (reads the simulator): the grip on the plate over time, in the hand frame (mm): x closing, z up the hand,
origin the pads' middle. python3 grip.py <robot> <seed> <t0> <t1>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, seed, t0, t1 = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
run.use_robot(robot, 'changed')
import mujoco, numpy as np
PADS = ('g_left_pad1', 'g_left_pad2', 'g_right_pad1', 'g_right_pad2') if robot == 'ur5e' else ('pad_fixed', 'pad_moving')


class Rec:
    size = (960, 720); inset = None
    def begin(self, m, d, rb): self.m = m
    def hook(self, rb):
        m, d = self.m, rb.d
        if not t0 <= rb.t <= t1 or round(rb.t * 100) % 25: return
        if robot == 'ur5e':
            R = d.site('attachment_site').xmat.reshape(3, 3) @ np.diag([1, -1, -1.0])
            c = np.mean([d.geom(p).xpos for p in PADS], 0)
        else:
            R = d.body('gripper').xmat.reshape(3, 3); c = d.geom('pad_fixed').xpos.copy()
        out = []
        for i, k in enumerate(d.contact[:d.ncon]):
            n = [m.geom(k.geom1).name, m.geom(k.geom2).name]; b = [m.body(m.geom_bodyid[g]).name for g in (k.geom1, k.geom2)]
            if 'plate' in b and any(x in PADS for x in n):
                f = np.zeros(6); mujoco.mj_contactForce(m, d, i, f)
                p = [x for x in n if x in PADS][0]
                out.append(f"{p[2:] if robot == 'ur5e' else p} {np.round((k.pos - c) @ R * 1000, 1).tolist()} N{f[0]:.1f} T{np.hypot(f[1], f[2]):.1f}")
        P = d.body('plate')
        print(f'{rb.t:.2f} plate in hand', np.round((P.xpos - c) @ R * 1000, 1), 'axis', np.round(P.xmat.reshape(3, 3)[:, 2] @ R, 2), ' | '.join(out))
    def __getattr__(self, k): return lambda *a, **b: None


from programs.harness import run_trial
r = run_trial('rack', seed, recorder=Rec(), program=os.path.join(run.PARENT, 'programs5', 'rack.py'), strict=True, time_limit=t1 + .5, diagnostics=False, api='v2')
print(r['failure'])
