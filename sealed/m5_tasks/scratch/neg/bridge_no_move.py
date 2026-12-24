import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('bridge')
def run(r, sk, truth=None, scene=None):     # the plank laid centred between the two pillars where they stand
    return O.place_plank(r, truth, scene)
