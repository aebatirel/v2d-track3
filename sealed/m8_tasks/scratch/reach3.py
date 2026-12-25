"""Scratch: where the gripper can point outwards at pitch theta: forward-kinematics scan of (lift, elbow, flex)."""
import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from sim.scene import base_spec
from sim.control import Robot
from sim.pick_place import HOME
spec = base_spec(); m = spec.compile(); d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
rb = Robot(m, d)
N = 45
g = [np.linspace(rb.lo[k], rb.hi[k], N) for k in (1, 2, 3)]
out = []
q = np.zeros(6)
for a in g[0]:
    for b in g[1]:
        for c in g[2]:
            q[1:4] = a, b, c
            p, R = rb.fk(q)
            t = -R[:, 2]
            out.append((p[0], p[1], p[2], np.degrees(np.arctan2(t[0], -t[2]))))
O = np.array(out)

for th in (-20, 0, 20, 45, 60, 75, 90, 100):
    S = O[np.abs(((O[:, 3] - th + 180) % 360) - 180) < 3]
    print('theta', th)
    for z0 in (0.02, 0.04, 0.06, 0.08, 0.10, 0.14):
        Z = S[np.abs(S[:, 2] - z0) < 0.008]
        r = Z[:, 0]
        h, e = np.histogram(r, bins=np.arange(-0.1, 0.45, 0.02))
        print(f'  z {z0:.2f}: r', ' '.join(f'{x*100:.0f}' for x, k in zip(e, h) if k))
