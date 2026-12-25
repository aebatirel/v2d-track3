import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('jar')
def run(r, sk, truth=None, scene=None):     # the full cup picked up and still held in the air at the end
    s = scene
    held, why = O.pick(r, lambda k: O.plan_grasp(r, truth('cup')[0][:2], 2 * s.cup_r, s.cup_h), retries=1, tag='cup')
    if held is None:
        return why
    O.move_object(r, held, np.r_[held.where(r)[:2], 0.03], T=0.8)
    return None
