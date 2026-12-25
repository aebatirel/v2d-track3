import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('bottle')
def run(r, sk, truth=None, scene=None):     # the bottle stood 18 mm off the coaster's centre, away from the base
    s = scene
    fail = O.clear_cube(r, truth, s) or O.stand_bottle(r, truth, s, offset=0.018 * O.radial(s.coaster_xy))
    r.home()
    return fail
