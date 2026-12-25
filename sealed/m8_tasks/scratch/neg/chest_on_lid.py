import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('chest')
def run(r, sk, truth=None, scene=None):     # the cube put on the shut lid
    s = scene
    fail = O.block_in(r, truth, s, local=(0.6 * s.D, 0.0, s.H + O.LID_T + 0.001))
    r.home()
    return fail
