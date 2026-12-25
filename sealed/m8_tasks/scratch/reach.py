"""Scratch: reach maps for a gripper pitched by theta (0 = pointing down, 90 = pointing outwards, away from the base;
negative = pointing back towards the base), and the hand's extent around the TCP."""
import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from actions2 import tilt_R
from actions.robot import HandPoints
from sim.scene import base_spec
from sim.control import Robot, topdown_R
from sim.pick_place import HOME
spec = base_spec(); m = spec.compile(); d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
rb = Robot(m, d)
H = HandPoints(m)
def seed(p):
    q = HOME.copy(); q[:4] = [-np.arctan2(p[1], p[0]), -0.3, 0.6, 1.2]; return q
rs = np.arange(0.10, 0.36, 0.02)
for th in (0, -20, 20, 45, 70, 80, 90):
    print('theta', th, ' (min z of the hand in mm where reachable)')
    print('   z\\r ' + ' '.join(f'{r:5.2f}' for r in rs))
    for z in (0.02, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10, 0.12, 0.14):
        row = []
        for r in rs:
            p = np.array([r, 0.0, z])
            best = '    .'
            for side in (1, -1):
                R = tilt_R(0.0, np.radians(th), side)
                q, ep, er = rb.ik(p, R, seed(p), iters=200)
                if ep < 0.003 and er < 0.05:
                    P = H(q)
                    best = f'{P[:, 2].min()*1000:5.0f}'
                    break
            row.append(best)
        print(f'{z:6.3f} ' + ' '.join(row))
# hand extent in the gripper frame, jaw open to several gaps
for gap in (0.0, 0.02, 0.05):
    q = seed(np.array([0.2, 0, 0.1])); q[5] = rb.q_for_gap(gap)
    P = H(q); p, R = rb.fk(q)
    L = (P - p) @ R
    print('gap', gap)
    for z0, z1 in ((-0.02, 0.0165), (0.0165, 0.03), (0.03, 0.05), (0.05, 0.08), (0.08, 0.12), (0.12, 0.2)):
        S = L[(L[:, 2] >= z0) & (L[:, 2] < z1)]
        if len(S): print(f'  z {z0*1000:.0f}..{z1*1000:.0f}: x {S[:,0].min()*1000:.0f}..{S[:,0].max()*1000:.0f}  y {S[:,1].min()*1000:.0f}..{S[:,1].max()*1000:.0f}')
print(m.jnt_range[:6])
