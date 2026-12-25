import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('chest')
def run(r, sk, truth=None, scene=None):     # the cube put in, the lid pushed to 25 deg only
    s = scene
    fail = O.swing(r, truth, s, O.OPEN_TO, 'open') or O.block_in(r, truth, s) or O.push_shut(r, truth, s, phi1=np.radians(25))
    r.home()
    return fail
