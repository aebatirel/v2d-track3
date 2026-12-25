import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('slidebox')
def run(r, sk, truth=None, scene=None):     # the block fetched and stacked, the lid left open
    s = scene
    fail = O.slide_lid(r, truth, s, s.travel - O.STOP_SHORT, 'open') or O.move_block(r, truth, s)
    r.home()
    return fail
