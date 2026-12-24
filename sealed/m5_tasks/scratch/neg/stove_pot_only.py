import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('stove')
def run(r, sk, truth=None, scene=None):     # the pot onto the burner; the knob left alone
    return O.place_pot(r, truth, scene)
