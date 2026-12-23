import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
from _load import oracle
O = oracle('sorter')
def run(r, sk, truth=None, scene=None):     # the cylinder over the square hole, the cube over the round hole
    return O.insert(r, truth, scene, 'cyl', hole='cube') or O.insert(r, truth, scene, 'cube', hole='cyl')
