"""Points of the robot the camera sees with an empty table, by home position of the flange."""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot('ur5e')
import numpy as np, mujoco
from embodiments import ur5e as U
from sim.scene import add_cameras
from sim.pick_place import CAM_NOMINAL
from sim.perception import Camera
from sim.tasks_common import look
sp = U.base_spec(); add_cameras(sp, tuple(CAM_NOMINAL['pos']), tuple(CAM_NOMINAL['target']), 55.0)
m = sp.compile(); d = mujoco.MjData(m); cam = Camera(m, 'cam')
for hx, hy, hz in itertools.product((-0.25, -0.19, -0.1), (-0.3, -0.24, 0.18, 0.24, 0.32), (0.42, 0.55)):
    U.HOME_FLANGE = (hx, hy, hz)
    try: U._configure()
    except AssertionError: print((hx, hy, hz), 'not reachable'); continue
    d.qpos[:6] = U.A_HOME; mujoco.mj_forward(m, d)
    P = look(cam, d, np.random.default_rng(0), (-0.10, 0.40, -0.30, 0.30))[1]
    print((hx, hy, hz), 'points', len(P), 'above 1 cm', int((P[:, 2] > 0.01).sum()), 'pan %.2f' % U.A_HOME[0],
          'wrist1', d.body('wrist_1_link').xpos.round(2), 'elbow', d.body('forearm_link').xpos.round(2))
