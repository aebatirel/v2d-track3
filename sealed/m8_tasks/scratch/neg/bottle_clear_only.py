import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('bottle')
def run(r, sk, truth=None, scene=None):     # the cube cleared, the bottle left lying
    s = scene
    fail = O.clear_cube(r, truth, s)
    r.home()
    return fail
