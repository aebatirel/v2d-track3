import sys
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np, mujoco
import harness4
from sim.tasks_common import start_sim
mod = harness4.task_module('/home/user/v2d-track3/sealed/m4_tasks/drawer.py')
seed = int(sys.argv[1])
s = mod.sample_scene(np.random.default_rng(seed))
print('yaw deg', np.degrees(s.yaw), 'front', s.front_xy, 'q0', s.q0, 'H', s.height)
m = mod.build(s)
d, rb, cam = start_sim(m)
for n in ('panel', 'knob', 'cab_top', 'tray_floor'):
    g = m.geom(n).id
    print(n, np.round(d.geom_xpos[g], 4), 'size', np.round(m.geom_size[g], 4))
print('drawer body', d.xpos[m.body('drawer').id], d.xmat[m.body('drawer').id].reshape(3,3).round(3))
print('cab body', d.xpos[m.body('cabinet').id])
print('qpos drawer', d.qpos[m.jnt_qposadr[m.joint('drawer').id]])
