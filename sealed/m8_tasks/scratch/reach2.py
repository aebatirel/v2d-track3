"""Scratch: as reach.py, IK by continuation in theta from 0 (several starting joint vectors)."""
import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from actions2 import tilt_R
from actions.robot import HandPoints
from sim.scene import base_spec
from sim.control import Robot
from sim.pick_place import HOME
spec = base_spec(); m = spec.compile(); d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
rb = Robot(m, d)
H = HandPoints(m)
seeds = []
for lift in (-1.2, -0.6, 0.0, 0.6):
    for elb in (-0.6, 0.2, 0.9, 1.4):
        for fl in (-1.2, -0.4, 0.4, 1.2):
            seeds.append([lift, elb, fl])
def solve(p, R):
    best = None
    for s in seeds:
        for roll in (np.pi/2, -np.pi/2):
            q = HOME.copy(); q[0] = -np.arctan2(p[1], p[0]); q[1:4] = s; q[4] = roll
            q, ep, er = rb.ik(p, R, q, iters=60)
            if ep < 0.003 and er < 0.05:
                return q
    return None
if __name__ == '__main__':
    rs = np.arange(0.12, 0.42, 0.03)
    for th in (45, 60, 75, 90, 100):
        print('theta', th, ' (min z of the hand in mm where reachable)')
        print('   z\\r ' + ' '.join(f'{r:5.2f}' for r in rs))
        for z in (0.03, 0.045, 0.06, 0.08, 0.10, 0.13):
            row = []
            for r in rs:
                q = solve(np.array([r, 0.0, z]), tilt_R(0.0, np.radians(th), 1))
                row.append('    .' if q is None else f'{H(q)[:, 2].min()*1000:5.0f}')
            print(f'{z:6.3f} ' + ' '.join(row), flush=True)
