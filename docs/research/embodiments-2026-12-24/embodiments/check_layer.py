"""Checks of the UR5e layer without a task: kinematics, tracking, the empty look, force sign, jaw."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot('ur5e')
import numpy as np, mujoco
from embodiments import ur5e as U
from sim.scene import add_cameras
from sim.pick_place import CAM_NOMINAL
from sim.control import topdown_R
sp = U.base_spec()
add_cameras(sp, tuple(CAM_NOMINAL['pos']), tuple(CAM_NOMINAL['target']), 55.0)
m = sp.compile()
d, arm, cam = U.start_sim(m)
r = U.UR5eRobot(arm, cam, d, np.random.default_rng(0))
r.home(0.5)
print('home', np.round(U.A_HOME, 2), 'seed', np.round(U.A_SEED, 2), 'tcp', r.tcp().round(3))
print('points seen with an empty table:', len(r.look((-0.10, 0.40, -0.30, 0.30))[1]))
bad = 0
for x in np.arange(0.0, 0.33, 0.04):
    for y in np.arange(-0.28, 0.29, 0.07):
        for az in np.radians([0, 60, 120, 180, 240, 300]):
            for z in (0.03, 0.15):
                p = np.array([x, y, z]); bad += not r.reach(p, topdown_R(az), r.seed(p))[0]
print('unreachable top-down poses:', bad, 'of', 9 * 9 * 12)
p = np.array([0.2, -0.05, 0.08]); q = r.reach(p, topdown_R(0.5), r.seed(p))[1]
r.move_joints(q, 1.5); e = []
arm.hooks.append(lambda a: e.append(r.tracking_error()))
r.move_line(r.tcp() + [0, 0.15, 0.0], topdown_R(0.5), 1.5)
print('tracking on a 10 cm/s line: worst %.2f mm' % (1000 * max(e)))
i = m.geom('g_left_pad1').id, m.geom('g_right_pad1').id
for g in (0.08, 0.05, 0.02):
    r.open(g, 0.5); r.hold(0.5)
    P = [(d.geom(f'g_{s}_pad1').xpos + d.geom(f'g_{s}_pad2').xpos) / 2 for s in ('left', 'right')]
    x = topdown_R(0.5)[:, 0]
    faces = sorted(float(v @ x) for v in P)
    print('gap asked %.0f read %.1f mm; finger A face - tcp %.2f mm along x, pad height - tcp %.2f mm' %
          (g * 1000, r.gap() * 1000, 1000 * (faces[0] + 0.004 - r.tcp() @ x), 1000 * (P[0][2] - r.tcp()[2])))
F0 = arm.force()
r.move_line(np.r_[r.tcp()[:2], U.PAD_HALF_H - 0.003], topdown_R(0.5), 1.0)
print('force pressing 3 mm into the table:', (arm.force() - F0).round(1), 'track mm', round(1000 * r.tracking_error(), 2))
r.home(1.5)
P = r.look((-0.10, 0.40, -0.30, 0.30))[1]
print('empty look', len(P), P.min(0).round(3) if len(P) else '', P.max(0).round(3) if len(P) else '')
