import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('jar')
def run(r, sk, truth=None, scene=None):     # the lid put down 14 mm off the jar's middle
    s = scene
    fail = O.pour_beads(r, truth, s)
    pj, _ = truth('jar')
    u = O.radial(pj)
    fail = fail or O.cover(r, truth, s, target_xy=pj[:2] - 0.014 * u)
    r.home()
    return fail
