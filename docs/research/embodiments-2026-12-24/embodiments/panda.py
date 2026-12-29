"""The Franka Emika Panda with its own hand, as data for twofinger.py. Model: MuJoCo Menagerie franka_emika_panda (Apache-2.0),
unmodified except: gravity compensation (Franka's controller does it), a wrist force signal (the arm estimates it from its
joint torque sensors), the pads' contact (below), and the gripper's stiffness. Menagerie's gripper is a weak spring (100 N/m: about 1 N per
finger on a 4 cm part); the real hand holds with up to 70 N. Here 10 kN/m, and the force is capped (GRIP_N).
Joint limits: libfranka 0.9.2, rate_limiting.h. Base, posture and home: panda_place.json, found by place.py without any task."""
import json
import os
from types import SimpleNamespace

import mujoco
import numpy as np

from . import twofinger as T
from .twofinger import ROBOT, home_vector, profile, start_sim  # noqa: F401

NQ = 8
HERE = os.path.dirname(os.path.abspath(__file__))
PLACE = os.path.join(HERE, 'panda_place.json')
V = np.array([2.175] * 4 + [2.61] * 3)                        # rad/s
DDQ = np.array([15, 7.5, 10, 12.5, 15, 20, 20.0])             # rad/s2
GRIP_N = float(os.environ.get('GRIP_N', 20))                  # N per finger, at most
YIELD_N = float(os.environ.get('YIELD_N', 15)) or None       # N: the arm gives way above this (0: never)
FINGER_V = 0.05                                               # m/s per finger
TIP = 0.0584 + 0.0530                                         # m: hand frame to the pads' lower end
PAD_HALF_H = 0.0085
PAD_DEPTH = TIP - PAD_HALF_H                                  # m: hand frame to the pads' middle


def _spec():
    from robot_descriptions import panda_mj_description as d
    spec = mujoco.MjSpec.from_file(d.MJCF_PATH)
    for x in list(spec.keys) + list(spec.lights):
        spec.delete(x)
    spec.body('link0').pos = [*T.C.BASE_XY, T.C.BASE_Z]
    spec.body('hand').add_site(name='attachment_site', pos=[0, 0, 0], size=[0.001] * 3)
    for f in ('left_finger', 'right_finger'):                  # the pads' rubber as the 2F-85's in Menagerie (default: soft, parts creep out),
        # and friction against twisting, as the kit gives its own pads (0.01 there): without it a held bottle swung round
        for g in spec.body(f).geoms:
            if g.type == mujoco.mjtGeom.mjGEOM_BOX:
                g.friction[:2], g.condim, g.priority, g.solref, g.solimp[:3] = [0.7, 0.005], 4, 1, [0.004, 1], [0.95, 0.99, 0.001]
    a = spec.actuator('actuator8')
    a.gainprm[0], a.biasprm[1], a.biasprm[2] = 10000 * 0.04 / 255, -10000, -200
    a.forcerange = [-2 * GRIP_N, 2 * GRIP_N]                   # the real hand is told a force; the tendon halves it per finger
    return spec


def base_spec(mjcf_path=None, center=(0.12, 0.05, 0.1)):
    spec = _spec()
    for b in spec.bodies[1:]:
        b.gravcomp = 1.0
    spec.add_sensor(name='wrist_force', type=mujoco.mjtSensor.mjSENS_FORCE, objtype=mujoco.mjtObj.mjOBJ_SITE,
                    objname='attachment_site')
    T.table_and_lights(spec, center)
    return spec


def configure(place):
    q = np.linspace(0, 0.04, 9)
    T.use(SimpleNamespace(
        N=7, API=[0, 1, 2, 3, 6], REST=[4, 5], ROLL0=place['roll0'], A_SEED=np.array(place['seed']), A_HOME=np.array(place['home']),
        BASE_XY=tuple(place['base'][:2]), BASE_Z=place['base'][2], arm_spec=_spec, ROOT='link0', HAND_ROOT='link6', HAND_VERTS=400, HAND_SPACING=0.008,
        F2C=np.array([[0, 1.0, 0], [1.0, 0, 0], [0, 0, -1.0]]).T,  # closing axis = the hand's y; its z points to the tips
        KD_KP=0.1, JAW_ACT='actuator8', JAW_JOINTS=['finger_joint1', 'finger_joint2'],
        JAW_POSE=[('finger_joint1', 1), ('finger_joint2', 1)], CTRL_PER_JAW=255 / 0.04,
        TABLE=np.c_[q, 2 * q, np.full(9, PAD_DEPTH)], PAD_HALF_H=PAD_HALF_H, PAD_HALF_W=0.0085, GAP_MAX=0.08, GAP_MIN=0.0,
        SQUEEZE=0.008, RISE_Z=0.26, DQ_MAX=V, DQ_PATH=0.89 * V, DQ_SUM=0.95 * V, DQ_FREE=np.r_[0.6 * V, FINGER_V], STILL=0.02,
        POSTURE=0.05, SELF_FREE=float(os.environ.get('SELF_FREE', 0.010)), DIP_LOW=float(os.environ.get('DIP_LOW', 0.10)) or None, OVER=float(os.environ.get('OVER', 0.020)) or None, SELF_OUT=True, SEARCH_2D=True, SINK=float(os.environ.get('SINK', 0.004)), SELF_CAL=os.environ.get('SELF_CAL', '1') != '0', GRIP_N=GRIP_N, YIELD_N=YIELD_N, FORCE_NOISE=float(os.environ.get('FORCE_NOISE', 0)), GRIP_RANGE=(3.0, 70.0), ACT_PER_N=2.0, DDQ_MAX=DDQ))


NEUTRAL = dict(base=[-0.3, 0.0, 0.0], roll0=0.0, seed=[0, -0.3, 0, -2.2, 0, 1.9, 0.785], home=[0, -0.3, 0, -2.2, 0, 1.9, 0.785])
configure(json.load(open(PLACE)) if os.path.exists(PLACE) else NEUTRAL)
