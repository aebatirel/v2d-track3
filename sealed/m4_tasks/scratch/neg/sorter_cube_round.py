import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
import numpy as np
from _load import oracle
O = oracle('sorter')
def run(r, sk, truth=None, scene=None):     # only the cube, into the round hole, turned 45 deg (diagonal across)
    return O.insert(r, truth, scene, 'cube', hole='cyl', extra_turn=np.pi / 4)
