import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
import numpy as np
from _load import oracle
O = oracle('tower')
def run(r, sk, truth=None, scene=None):     # the middle block 13 mm off the widest one's centre
    idx = {b.rank: i for i, b in enumerate(scene.blocks)}
    return O.stack_on(r, truth, scene, idx[1], idx[0], offset=(0.013, 0.0)) or O.stack_on(r, truth, scene, idx[2], idx[1])
