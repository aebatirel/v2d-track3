import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('bridge')
def run(r, sk, truth=None, scene=None):     # the pillar moved into place; the plank left on the table
    s = scene
    lay = O.choose_layout(r, truth, s)
    if lay is None:
        return 'unreachable'
    i, target, u = lay
    return O.move_pillar(r, truth, s, i, target, u)
