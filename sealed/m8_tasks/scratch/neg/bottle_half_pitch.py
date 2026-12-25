import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('bottle')
def run(r, sk, truth=None, scene=None):     # the bottle let go over the coaster pitched by 45 deg only
    s = scene
    fail = O.clear_cube(r, truth, s) or O.stand_bottle(r, truth, s, theta1=np.radians(45))
    r.home()
    return fail
