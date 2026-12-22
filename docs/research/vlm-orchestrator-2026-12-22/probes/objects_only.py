import numpy as np
from lib3 import *


def run(r, sk):
    rgb, P = r.look(VIEW)
    P = P[P[:, 2] < Z_CUT]
    r.log('objs', o=[dict(c=np.round(o['center'], 3), top=round(o['top'], 3), zlow=round(float(np.percentile(o['P'][:, 2], 2)), 3),
                          n=o['n']) for o in objects(P)])
    return 'probe'
