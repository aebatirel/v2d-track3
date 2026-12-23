import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
import numpy as np
from _load import oracle
O = oracle('sorter')
def run(r, sk, truth=None, scene=None):     # the cylinder properly; the cube 20 deg off the square hole
    return O.insert(r, truth, scene, 'cyl') or O.insert(r, truth, scene, 'cube', extra_turn=np.radians(20))
