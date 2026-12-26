"""The UR5e + 2F-85 as data for twofinger.py (values from ur5e.py and ur5e_smooth.py, unchanged)."""
from types import SimpleNamespace

import numpy as np

from . import twofinger as T
from . import ur5e as U
from . import ur5e_smooth as S
from .twofinger import ROBOT, home_vector, profile, start_sim  # noqa: F401
from .ur5e import base_spec  # noqa: F401

NQ = 7
T.use(SimpleNamespace(
    N=6, API=U.API, REST=[4], ROLL0=U.ROLL0, A_SEED=U.A_SEED, A_HOME=U.A_HOME, BASE_XY=U.BASE_XY, arm_spec=U._arm_spec, ROOT='base',
    HAND_ROOT='wrist_2_link', HAND_VERTS=60, F2C=U.F2C, KD_KP=U.KD_KP, JAW_ACT='g_fingers_actuator',
    JAW_JOINTS=['g_right_driver_joint', 'g_left_driver_joint'],
    JAW_POSE=[(f'g_{s}_{j}_joint', k) for s in ('right', 'left') for j, k in (('driver', 1), ('spring_link', 1), ('follower', -1))],
    CTRL_PER_JAW=U.CTRL_PER_RAD, TABLE=U.gripper_table(), PAD_HALF_H=U.PAD_HALF_H, PAD_HALF_W=U.PAD_HALF_W, GAP_MAX=U.GAP_MAX,
    GAP_MIN=U.GAP_MIN, SQUEEZE=U.SQUEEZE, RISE_Z=U.RISE_Z, DQ_MAX=np.full(6, S.DQ_MAX), DQ_PATH=np.full(6, S.DQ_PATH),
    DQ_SUM=np.full(6, S.DQ_SUM), DQ_FREE=np.full(7, S.DQ_FREE), STILL=S.STILL, POSTURE=0.0, DDQ_MAX=None))
