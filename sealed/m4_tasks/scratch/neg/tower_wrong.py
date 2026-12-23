import sys; sys.path.insert(0, '/home/user/v2d-track3/sealed/m4_tasks/scratch/neg')
from _load import oracle
O = oracle('tower')
def run(r, sk, truth=None, scene=None):     # narrowest onto the widest, then the middle onto the narrowest
    idx = {b.rank: i for i, b in enumerate(scene.blocks)}
    return O.stack_on(r, truth, scene, idx[2], idx[0]) or O.stack_on(r, truth, scene, idx[1], idx[2])
