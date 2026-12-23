import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from sim.scene import base_spec
from sim.control import Robot, topdown_R
from sim.pick_place import HOME
spec = base_spec(); m = spec.compile(); d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
rb = Robot(m, d)
def seed(p):
    q = HOME.copy(); q[:4] = [-np.arctan2(p[1], p[0]), -0.3, 0.6, 1.2]; return q
for az_deg in (-40, 0, 30):
    print('azimuth', az_deg)
    a = np.radians(az_deg)
    print('   z\\r ' + ' '.join(f'{r:5.2f}' for r in np.arange(0.08, 0.37, 0.02)))
    for z in (0.01, 0.02, 0.03, 0.05, 0.07, 0.09, 0.11, 0.13, 0.15, 0.18):
        row = []
        for r in np.arange(0.08, 0.37, 0.02):
            p = np.array([r*np.cos(a), r*np.sin(a), z])
            ok = ''
            for caz in (a, a + np.pi/2):
                q, ep, er = rb.ik(p, topdown_R(caz), seed(p))
                ok += 'T' if (ep < 0.003 and er < 0.05) else ('l' if ep < 0.003 and er < 0.35 else '.')
            row.append(f'{ok:>5}')
        print(f'{z:6.2f} ' + ' '.join(row))
