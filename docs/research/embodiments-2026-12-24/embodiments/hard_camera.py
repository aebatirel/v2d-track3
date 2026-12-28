"""Seeds of a kit task whose camera calibration error on the table is large (a stress test's scenes, chosen by the drawn camera alone): python3 hard_camera.py <task> <seed0> <n> <mm>"""
import importlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run, numpy as np
from sim.pick_place import CAM_NOMINAL, cam_R
from sim.tasks_common import RCAL
task, s0, n, mm = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
mod = importlib.import_module('sim.' + task); X = np.array([[x, y, 0.03] for x in (0.1, 0.17, 0.24) for y in (-0.15, 0, 0.13)])
for s in range(s0, s0 + n):
    c = mod.sample_scene(np.random.default_rng(s), None)
    seen = (X - np.asarray(c.cam_pos)) @ cam_R(np.asarray(c.cam_pos), np.asarray(c.cam_target)) @ RCAL.T + CAM_NOMINAL['pos']
    e = 1000 * np.linalg.norm((seen - X)[:, :2], axis=1).mean()
    if e >= mm: print(s, round(e, 1))
