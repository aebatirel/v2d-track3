import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('jar')
def run(r, sk, truth=None, scene=None):     # the lid onto the empty jar, the beads left in the cup
    s = scene
    fail = O.cover(r, truth, s)
    r.home()
    return fail
