import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('bottle')
def run(r, sk, truth=None, scene=None):     # the bottle put down on the coaster with the cube still on it
    s = scene
    fail = O.stand_bottle(r, truth, s)
    r.home()
    return fail
