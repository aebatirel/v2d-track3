import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from sim.scene import base_spec
from sim.control import Robot, topdown_R
from sim.pick_place import HOME
spec = base_spec(); m = spec.compile(); d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
rb = Robot(m, d)
def seed(p):
    q = HOME.copy(); q[:4] = [-np.arctan2(p[1], p[0]), -0.3, 0.6, 1.2]; return q
a = 0.0
rs = np.arange(0.10, 0.27, 0.01)
print('   z\\r ' + ' '.join(f'{r:5.2f}' for r in rs))
for z in np.arange(0.08, 0.106, 0.005):
    row = []
    for r in rs:
        p = np.array([r*np.cos(a), r*np.sin(a), z])
        q, ep, er = rb.ik(p, topdown_R(a + np.pi/2), seed(p))
        ok = 'T' if (ep < 0.003 and er < 0.05) else '.'
        q, ep, er = rb.ik(p, topdown_R(a + np.pi/2), seed(p), w_rot=0.08)
        ok += 'l' if (ep < 0.003 and er < 0.35) else '.'
        row.append(f'{ok:>5}')
    print(f'{z:6.3f} ' + ' '.join(row))
print(m.jnt_range[:6])
