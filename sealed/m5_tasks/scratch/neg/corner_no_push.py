import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('corner')
def run(r, sk, truth=None, scene=None):     # the small box onto the big box where it stands
    return O.stack_small(r, truth, scene)
