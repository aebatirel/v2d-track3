import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('toybox')
def run(r, sk, truth=None, scene=None):     # lid off, block in, the lid put back turned 20 deg from lined up
    s = scene
    return O.lid_off(r, truth, s) or O.toy_in(r, truth, s) or O.lid_on(r, truth, s, extra_turn=np.radians(20))
