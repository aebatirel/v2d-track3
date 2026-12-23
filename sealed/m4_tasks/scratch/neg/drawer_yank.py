import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
from _load import oracle
O = oracle('drawer')
def run(r, sk, truth=None, scene=None):     # pull 3 cm past the end stop, then do the rest properly
    s = scene
    f = O.move_drawer(r, truth, s, s.travel + 0.03, 'open')
    if f:
        return f
    f = O.place_marker(r, truth, s, O.drawer_q(truth, s))
    return f or O.move_drawer(r, truth, s, O.CLOSE_TO, 'close')
