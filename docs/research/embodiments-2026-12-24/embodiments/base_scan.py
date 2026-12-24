"""Reach by base distance and wrist branch: python3 base_scan.py <base_x> <0|1 wrist out>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot('ur5e')
import numpy as np
from embodiments import ur5e as U
from sim.control import topdown_R
from lib5 import _tilt_R
U.BASE_XY = (float(sys.argv[1]), 0.0); U.WRIST_OUT = bool(int(sys.argv[2])); U._configure()
import mujoco
m = U.base_spec().compile(); d = mujoco.MjData(m); d.qpos[:6] = U.A_HOME; mujoco.mj_forward(m, d)
r = U.UR5eRobot(U.Arm(m, d), None, d, np.random.default_rng(0))
G = {}
for x in np.arange(0.0, 0.33, 0.08):
    for y in np.arange(-0.24, 0.25, 0.08):
        b = 0
        for az in np.radians(range(0, 360, 45)):
            for z in (0.03, 0.15): b += not r.reach(np.array([x, y, z]), topdown_R(az), r.seed([x, y, z]))[0]
        G[round(x, 2), round(y, 2)] = b
print(sys.argv[1:], 'misses of 16, rows x = 0..0.32, columns y = -0.24..0.24')
for x in np.arange(0.0, 0.33, 0.08): print('  ', [G[round(x, 2), round(y, 2)] for y in np.arange(-0.24, 0.25, 0.08)])
n = 0                                                     # tool pitched 90 deg outwards (rack, pour)
for x in (0.12, 0.2, 0.28):
    for y in (-0.15, 0, 0.15):
        psi = np.arctan2(y, x); p = np.array([x, y, 0.12]); q = r.seed(p)
        for th in np.linspace(0, np.pi / 2, 10): ok, q = r.reach(p, _tilt_R(psi, th, 0.0), q)
        n += not ok
print('   pitched 90 deg: misses', n, 'of 9')
