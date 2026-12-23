import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
import numpy as np
from _load import oracle
O = oracle('drawer')
def run(r, sk, truth=None, scene=None):     # the marker along the drawer (not turned across), then close
    s = scene
    f = O.move_drawer(r, truth, s, s.travel - O.PULL_SHORT, 'open')
    if f:
        return f
    q = O.drawer_q(truth, s)
    f = O.place_marker(r, truth, s, q, extra_turn=np.pi / 2, where=(-q / 2, 0.0, 0.002))
    return f or O.move_drawer(r, truth, s, O.CLOSE_TO, 'close')
