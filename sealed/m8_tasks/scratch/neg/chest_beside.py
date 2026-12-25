import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('chest')
def run(r, sk, truth=None, scene=None):     # the cube put on the table beside the chest
    s = scene
    fail = O.block_in(r, truth, s, local=(0.02, (1 if s.block_xy[1] > s.front_xy[1] else -1) * (s.W / 2 + 0.03), 0.001))
    r.home()
    return fail
