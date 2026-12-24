"""Kinematics only: the rack task's hand path (grasp, stand the plate up, swing, lower) on sampled scenes, for a base
position (env UR_BASE). Smallest |sin(wrist 2)| (0 = singular), wrist 1 and 2 above the hand?, largest joint step, misses; and top-down
reach over the work area."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot('ur5e')
import numpy as np, mujoco, importlib
from embodiments import ur5e as U
from lib5 import _tilt_R, topdown_R
t = importlib.import_module('sim.rack')
m = U.base_spec().compile(); d = mujoco.MjData(m); d.qpos[:6] = U.A_HOME; mujoco.mj_forward(m, d)
arm = U.Arm(m, d); r = U.UR5eRobot(arm, None, d, np.random.default_rng(0)); T0 = (0.0, 0.152)
sing, below, step, miss, n = [], 0, [], 0, 0
for seed in range(74000, 74020):
    s = t.sample_scene(np.random.default_rng(seed)); p = np.array(s.plate_xy); az = np.arctan2(p[1], p[0]); R_ = s.plate.R
    a = U.A_SEED.copy(); a[0] += np.arctan2(p[1] - U.BASE_XY[1], p[0] - U.BASE_XY[0])
    g = np.r_[p + R_ * np.array([np.cos(az), np.sin(az)]), 0.03]
    path = [(np.r_[g[:2], 0.03 + 0.2 * u], _tilt_R(az, u * np.pi / 2, 0.0)) for u in np.linspace(0, 1, 60)]
    k = 0 if s.n_slots - s.n_pre < 1 else s.n_slots - s.n_pre - 1
    c = s.slot_centres()[k]; e = np.r_[c, 0.23]
    for u in np.linspace(0, 1, 60)[1:]:
        ra, rb = np.hypot(*g[:2]), np.hypot(*e[:2]); ps = az + u * (np.arctan2(e[1], e[0]) - az); rr = ra + u * (rb - ra)
        path.append((np.array([rr * np.cos(ps), rr * np.sin(ps), 0.23]), _tilt_R(ps, np.pi / 2, 0.0)))
    path += [(np.r_[c, z], _tilt_R(ps, np.pi / 2, 0.0)) for z in np.linspace(0.23, 0.12, 40)]
    a, _, _ = r._ik(*path[0], a, T0, 200); prev = a
    for i, (x, R) in enumerate(path):
        a, ep, er = r._ik(x, R, prev, T0); miss += ep > .003 or er > .05
        if i: step.append(np.abs(a - prev).max())
        prev = a; sing.append(abs(np.sin(a[4])))
        pf = arm.flange(a)[0]
        if i > 59: below += arm.dk.body('wrist_1_link').xpos[2] < pf[2]; n += 1
td = 0
for x in np.arange(0.0, 0.33, 0.08):
    for y in np.arange(-0.24, 0.25, 0.08):
        for z in (0.03, 0.15):
            for q in range(0, 360, 60): td += not r.reach(np.array([x, y, z]), topdown_R(np.radians(q)), r.seed([x, y, z]))[0]
print('base', U.BASE_XY, 'min |sin w2| %.2f, 5th pct %.2f; wrist below the hand %d/%d; largest step %.2f rad; path misses %d; top-down misses %d/420' % (min(sing), np.percentile(sing, 5), below, n, max(step), miss, td))
