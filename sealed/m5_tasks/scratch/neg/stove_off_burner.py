import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('stove')
def run(r, sk, truth=None, scene=None):     # the pot 22 mm off the burner (on the stove top, away from the knob)
    s = scene
    side = 1.0 if s.burner_xy[1] > 0 else -1.0
    xy = s.to_world((s.burner_xy[0], s.burner_xy[1] + side * 0.022))
    return O.place_pot(r, truth, s, target_xy=xy) or O.turn_knob(r, truth, s)
