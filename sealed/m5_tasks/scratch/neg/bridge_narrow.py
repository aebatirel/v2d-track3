import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m5_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('bridge')
def run(r, sk, truth=None, scene=None):     # the pillars only 3 cm apart (clear gap), then the plank
    s = scene
    lay = O.choose_layout(r, truth, s, gap=0.030)
    if lay is None:
        return 'unreachable'
    i, target, u = lay
    return O.move_pillar(r, truth, s, i, target, u) or O.place_plank(r, truth, s)
