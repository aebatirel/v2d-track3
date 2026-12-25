import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('slidebox')
def run(r, sk, truth=None, scene=None):     # the block put 13 mm off the pedestal's centre
    s = scene
    fail = (O.slide_lid(r, truth, s, s.travel - O.STOP_SHORT, 'open') or O.move_block(r, truth, s, offset=0.013 * O.tangent(s.ped_xy))
            or O.slide_lid(r, truth, s, O.CLOSE_TO, 'close'))
    r.home()
    return fail
