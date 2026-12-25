import sys; sys.path.insert(0, "/home/user/v2d-track3/sealed/m8_tasks/scratch/neg")
import numpy as np
from _load import oracle
O = oracle('jar')
def run(r, sk, truth=None, scene=None):     # the beads poured behind the jar (the lip 2.2 jar radii beyond its centre), then the lid on
    s = scene
    fail = O.pour_beads(r, truth, s, lip_out=2.2) or O.cover(r, truth, s)
    r.home()
    return fail
