import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('corner')
def run(r, sk, truth=None, scene=None):     # pushed against the back wall only, then the small box on top
    return O.push_into_corner(r, truth, scene, walls=('back',)) or O.stack_small(r, truth, scene)
