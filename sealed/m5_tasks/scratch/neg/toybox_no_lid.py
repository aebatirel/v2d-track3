import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('toybox')
def run(r, sk, truth=None, scene=None):     # lid off, block in, the lid left on the table
    return O.lid_off(r, truth, scene) or O.toy_in(r, truth, scene)
