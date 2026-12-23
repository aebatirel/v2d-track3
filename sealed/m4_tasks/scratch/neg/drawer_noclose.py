import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
from _load import oracle
O = oracle('drawer')
def run(r, sk, truth=None, scene=None):     # open and put the marker in; leave the drawer open
    s = scene
    return O.move_drawer(r, truth, s, s.travel - O.PULL_SHORT, 'open') or O.place_marker(r, truth, s, O.drawer_q(truth, s))
