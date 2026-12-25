import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('jar')
def run(r, sk, truth=None, scene=None):     # the closed fingertips pushed 5 cm into the jar's side
    s = scene
    pj, _ = truth('jar')
    u, R = O.radial(pj), r.fk(r.q)[1]
    a = pj[:2] - u * (s.jar_r + 0.03)
    R = O.tilt_R(np.arctan2(u[1], u[0]), 0.0, 1)
    ok, q = r.reach(np.r_[a, 0.075], R, r.q, loose=True)
    r.move_joints(q, 1.5, jaw=r.jaw(0.0))
    r.move_line(np.r_[a, 0.025], R, 1.0, w_rot=0.08)
    r.move_line(np.r_[a + 0.08 * u, 0.025], R, 2.0, w_rot=0.08)
    r.hold(0.3)
    return None
