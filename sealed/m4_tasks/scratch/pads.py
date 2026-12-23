import sys; sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
import numpy as np, mujoco
from sim.scene import base_spec
from sim.control import Robot, topdown_R
from sim.pick_place import HOME
m = base_spec().compile(); d = mujoco.MjData(m)
rb = Robot(m, d)
for gap in (0.0, 0.013, 0.03, 0.05):
    q = HOME.copy(); q[:5] = [0, 0.0, 0.5, 1.0, 0]; q[5] = rb.q_for_gap(gap)
    d.qpos[:6] = q; mujoco.mj_forward(m, d)
    g = m.body('gripper').id
    Rg = d.xmat[g].reshape(3, 3); pg = d.xpos[g]
    site = d.site_xpos[m.site('tcp').id]
    print('gap', gap)
    for name in ('pad_fixed', 'pad_moving', 'palm'):
        gid = m.geom(name).id
        Rl = Rg.T @ d.geom_xmat[gid].reshape(3, 3)
        pl = Rg.T @ (d.geom_xpos[gid] - pg)
        half = m.geom_size[gid]
        ext = np.abs(Rl) @ half          # half extents along gripper axes
        print(f'  {name}: centre(gripper frame)={np.round(pl*1000,1)} mm, half extents along gripper x,y,z={np.round(ext*1000,1)} mm')
    print('  tcp (gripper frame)', np.round(Rg.T @ (site - pg) * 1000, 1))
