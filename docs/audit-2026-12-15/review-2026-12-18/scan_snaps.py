"""Count snaps (a joint's speed changing by more than 15 deg/s between two 10 ms samples) in the kit's plans:
pick-and-place seeds 1-12 (test_in_sim) and the brim-grasp plate seeds 23000-23005 (plate_sim)."""
import sys, numpy as np
sys.path.insert(0, sys.argv[1])
from home import planner, test_in_sim, plate as plate_prog, plate_sim
from home.rig import N_ARM
def snaps(segs):
    out = []
    t = 0.0
    for name, Q in segs:
        Q = np.degrees(np.asarray(Q)[:, :N_ARM])
        v = np.diff(Q, axis=0) / 0.01
        dv = np.abs(np.diff(v, axis=0))
        for i in np.flatnonzero(dv.max(1) > 15):
            out.append((name, round(t + (i + 1) * 0.01, 2), round(float(dv[i].max()), 1), round(float(np.abs(Q[i + 2] - Q[i + 1]).max()), 2)))
        t += len(Q) * 0.01
    return out
cap = {}
p0 = planner.plan_pick_place
def w1(*a, **k):
    o = p0(*a, **k); cap['o'] = o; return o
test_in_sim.plan_pick_place = w1
for s in range(1, 13):
    cap.clear(); r = test_in_sim.trial(s)
    if 'o' in cap and cap['o'].get('segments'):
        sn = snaps(cap['o']['segments'])
        print('pick-place seed', s, 'ok' if r.get('success') else r.get('result'), 'snaps', len(sn), sn[:4])
q0 = plate_prog.plan_plate
def w2(*a, **k):
    o = q0(*a, **k); cap['p'] = o; return o
plate_prog.plan_plate = w2
for s in range(23000, 23006):
    cap.clear(); r = plate_sim.trial(s)
    if 'p' in cap and cap['p'].get('segments'):
        sn = snaps(cap['p']['segments'])
        print('plate seed', s, 'ok' if r.get('success') else r.get('failure'), 'snaps', len(sn), sn[:4])
