import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('stove')
def run(r, sk, truth=None, scene=None):     # the pot right; the knob turned 30 deg short of the mark
    s = scene
    return O.place_pot(r, truth, s) or O.turn_knob(r, truth, s, target=s.target - np.sign(s.target - s.knob0) * np.radians(30))
