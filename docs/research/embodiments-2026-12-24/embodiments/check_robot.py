"""Checks of a robot module without a task: kinematics, tracking, jaw, force sign, grip, the empty look. python3 check_robot.py panda"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
name = sys.argv[1]
run.use_robot(name)
import importlib
import mujoco, numpy as np
from embodiments import twofinger as T
from sim.scene import add_cameras
from sim.pick_place import CAM_NOMINAL
from sim.control import topdown_R
U, C = importlib.import_module('embodiments.' + name), T.C
sp = U.base_spec(); add_cameras(sp, tuple(CAM_NOMINAL['pos']), tuple(CAM_NOMINAL['target']), 55.0)
b = sp.worldbody.add_body(name='block', pos=[0.2, 0.0, 0.03]); b.add_freejoint()
b.add_geom(name='block', type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.02, 0.02, 0.03], mass=0.2, friction=[0.6, 0.005, 0.0001])
m = sp.compile(); d, arm, cam = U.start_sim(m)
dt = m.body('block').id; adr = m.jnt_qposadr[m.body_jntadr[dt]]
d.qpos[adr:adr + 3] = [2, 2, 0.03]
r = U.ROBOT(arm, cam, d, np.random.default_rng(0)); VIEW = (-0.10, 0.40, -0.30, 0.30)
r.home(0.5); r.hold(0.1); print('tcp at home', r.tcp().round(3), 'points seen, empty table:', len(r.look(VIEW)[1]))
bad = n = 0
for x in np.arange(0.0, 0.33, 0.04):
    for y in np.arange(-0.28, 0.29, 0.07):
        for az in np.radians([0, 45, 90, 135]):
            for z in (0.03, 0.15):
                p = np.array([x, y, z]); n += 1; bad += not any(r.reach(p, topdown_R(az + t), r.seed(p))[0] for t in (0, np.pi))
print('top-down poses out of reach:', bad, 'of', n)
p = np.array([0.2, -0.05, 0.08]); az = next(a for a in (0.5, 0.5 + np.pi) if r.reach(p, topdown_R(a), r.seed(p))[0]); R = topdown_R(az)
r.move_joints(r.reach(p, R, r.seed(p))[1], 1.5); r.hold(0.3); r.flush(); e, V = [], []
arm.hooks.append(lambda a: (e.append(np.linalg.norm(r._fk(a.a_des, (0, 0))[0] - r._fk(d.qpos[:C.N], (0, 0))[0])), V.append(d.qvel[:C.N].copy())))
r.move_line(r.tcp() + [0, 0.15, 0.0], R, 1.5); r.flush()
print('lag on a 10 cm/s line: worst %.2f mm; peak joint speed / limit %.2f' % (1000 * max(e), (np.abs(V).max(0) / C.DQ_MAX).max()))
for g in (0.08, 0.05, 0.02):
    r.open(g, 0.5); r.hold(0.8); r.flush(); print('gap asked %.0f, read %.1f mm' % (g * 1000, r.gap() * 1000))
F0 = arm.force(); r.move_line(np.r_[r.tcp()[:2], C.PAD_HALF_H - 0.003], R, 1.0); r.flush()
print('pressing 3 mm into the table:', (arm.force() - F0).round(1), 'N')
r.home(1.5); r.flush(); d.qpos[adr:adr + 7] = [0.2, 0, 0.03, np.cos(az / 2), 0, 0, np.sin(az / 2)]; mujoco.mj_forward(m, d)
c = np.array([0.2, 0, 0.03]); q = r.reach(c + [0, 0, 0.1], R, r.seed(c))[1]
r.move_joints(q, 1.5, jaw=r.jaw(0.06)); r.hold(0.3); r.flush()
off = r.tcp() - c; r.move_line(c - R[:, 0] * 0.03, R, 1.5); r.flush(); r.open(0.032, 0.6); r.hold(0.4); r.flush()
f = np.zeros(6); N = 0
for i in range(d.ncon):
    k = d.contact[i]; g = {m.geom_bodyid[k.geom1], m.geom_bodyid[k.geom2]}
    if dt in g and 0 not in g: mujoco.mj_contactForce(m, d, i, f); N += f[0]
r.move_line(r.tcp() + [0, 0, 0.1], R, 1.0); r.hold(0.3); r.flush()
print('200 g block, 40 mm: %.0f N per finger, read gap %.1f mm, height after a 10 cm lift %.3f m' % (N / 2, r.gap() * 1000, d.body('block').xpos[2]))
r.open(0.07, 0.5); r.hold(0.3); r.flush(); d.qpos[adr:adr + 3] = [2, 2, 0.03]; r.home(1.5)
P = r.look(VIEW)[1]; print('empty look afterwards', len(P))
