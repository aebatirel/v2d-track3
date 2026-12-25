"""Scratch: where an upright part can be held with the gripper pitched by theta (IK by continuation from theta 0, the
arm plane solved with tilt_pose), and where a vertical / leaning top-down grasp reaches, against the distance."""
import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from actions2 import tilt_pose, topdown_R
from sim.scene import base_spec
from sim.control import Robot
from sim.pick_place import HOME
spec = base_spec(); m = spec.compile(); d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
rb = Robot(m, d)
rs = np.arange(0.20, 0.31, 0.01)
for side in (1, -1):
  for th1 in (80, 85, 90):
    print('side', side, 'theta', th1, ': r of the part', ' '.join(f'{r*100:4.0f}' for r in rs))
    for z in (0.03, 0.04, 0.05, 0.06, 0.07):
        row = []
        for r1 in rs:
            q = HOME.copy(); q[:5] = [0, -0.3, 0.6, 1.2, side * np.pi / 2]
            for u in np.linspace(0, 1, 40):
                at = np.array([0.18 + u * (r1 - 0.18), 0, 0.08 + max(0, (u - 0.7) / 0.3) * (z - 0.08)])
                th = np.radians(th1) * min(1, u / 0.7)
                tcp, R, _ = tilt_pose(at, th, np.array([0.0145, 0, -0.0055]), side, 0.0)
                q, ep, er = rb.ik(tcp, R, q, iters=100)
            row.append(f'{ep*1000:4.1f}' if ep > 0.001 or er > 0.02 else '  ok')
        print(f'   z {z:.2f}', ' '.join(row))
print('top-down at az 0, closing radial: tilt needed (deg)')
for z in (0.025, 0.05, 0.06):
    row = []
    for r1 in rs:
        q = HOME.copy(); q[:5] = [0, -0.3, 0.6, 1.2, 0]
        q, ep, er = rb.ik(np.array([r1, 0, z]), topdown_R(0.0), q, w_rot=0.25)
        q2, ep2, er2 = rb.ik(np.array([r1, 0, z]), topdown_R(0.0), q, w_rot=0.03, iters=200)
        row.append('  ok' if ep < 0.003 and er < 0.05 else (f'{np.degrees(er2):4.0f}' if ep2 < 0.003 else '   x'))
    print(f'   z {z:.3f}', ' '.join(row))
