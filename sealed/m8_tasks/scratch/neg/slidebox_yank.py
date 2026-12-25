import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('slidebox')
def run(r, sk, truth=None, scene=None):     # the lid pulled 3.5 cm past its end stop
    s = scene
    fail = O.slide_lid(r, truth, s, s.travel + 0.035, 'open')
    r.home()
    return fail
