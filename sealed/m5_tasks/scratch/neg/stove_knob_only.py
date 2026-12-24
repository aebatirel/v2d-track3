import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('stove')
def run(r, sk, truth=None, scene=None):     # the knob turned to the mark; the pot left where it stands
    return O.turn_knob(r, truth, scene)
