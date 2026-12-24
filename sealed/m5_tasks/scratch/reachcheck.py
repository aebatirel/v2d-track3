"""Scratch: top-down reachability of TCP poses (r, z, closing azimuth relative to radial) for the SO-101."""
import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from sim.scene import base_spec
from sim.control import Robot, topdown_R
from sim.pick_place import HOME
m = base_spec().compile(); d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
rb = Robot(m, d)
def seed(p):
    q = HOME.copy(); q[:4] = [-np.arctan2(p[1], p[0]), -0.3, 0.6, 1.2]; return q
def ok(p, az, loose=False):
    q, ep, er = rb.ik(p, topdown_R(az), seed(p), w_rot=0.08 if loose else 0.25)
    return ep < 0.003 and er < (0.35 if loose else 0.05), q, ep, er
if __name__ == '__main__':
    for a_off in (0, 45, 90, 135):
        print('closing az - radial az =', a_off)
        print('   z\\r ' + ' '.join(f'{r:6.3f}' for r in np.arange(0.20, 0.281, 0.01)))
        for z in (0.015, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07):
            row = []
            for r in np.arange(0.20, 0.281, 0.01):
                a = np.radians(-20)
                p = np.array([r * np.cos(a), r * np.sin(a), z])
                res = ok(p, a + np.radians(a_off))
                row.append('     T' if res[0] else f'{res[2]*1000:6.1f}')
            print(f'{z:6.3f} ' + ' '.join(row))
