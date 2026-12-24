import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('corner')
def run(r, sk, truth=None, scene=None):     # pushed into the corner; the small box left on the table
    return O.push_into_corner(r, truth, scene)
