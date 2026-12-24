"""Scratch: corner oracle with the big box's state logged after every push (development only)."""
import sys
sys.path.insert(0, '/home/user/v2d-track3/sealed/m5_tasks')
import numpy as np
import importlib.util
import os
spec = importlib.util.spec_from_file_location('oc', '/home/user/v2d-track3/sealed/m5_tasks/oracle_corner.py')
O = importlib.util.module_from_spec(spec); spec.loader.exec_module(O)
_push = O.push
def push(r, P, d, dist, z_safe, tag):
    ok = _push(r, P, d, dist, z_safe, tag)
    pb, Rb, C, e1, e2, back, side = O.corner_state(TR[0], SC[0])
    turn = np.degrees(np.arctan2(Rb[1, 0], Rb[0, 0]) - np.arctan2(e1[1], e1[0]))
    r.log('after_push', tag=tag, back_mm=round(back*1000,1), side_mm=round(side*1000,1), turn=round((turn+45)%90-45,1),
          a1=np.round((pb[:2]-C)@e1*1000,1), a2=np.round((pb[:2]-C)@e2*1000,1))
    return ok
O.push = push
O.ORDER = os.environ.get('ORDER', 'back_first')
TR, SC = [None], [None]
def run(r, sk, truth=None, scene=None):
    TR[0], SC[0] = truth, scene
    pb, Rb, C, e1, e2, back, side = O.corner_state(truth, scene)
    r.log('start', back_mm=round(back*1000,1), side_mm=round(side*1000,1), e1xe2=float(e1[0]*e2[1]-e1[1]*e2[0]))
    return O.run(r, sk, truth=truth, scene=scene)
