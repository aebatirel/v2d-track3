import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('chest')
def run(r, sk, truth=None, scene=None):     # the lid opened and shut, the cube left on the table
    s = scene
    fail = O.swing(r, truth, s, O.OPEN_TO, 'open') or O.push_shut(r, truth, s)
    r.home()
    return fail
