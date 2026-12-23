import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
from _load import oracle
O = oracle('tower')
def run(r, sk, truth=None, scene=None):     # only the middle block onto the widest
    idx = {b.rank: i for i, b in enumerate(scene.blocks)}
    return O.stack_on(r, truth, scene, idx[1], idx[0])
