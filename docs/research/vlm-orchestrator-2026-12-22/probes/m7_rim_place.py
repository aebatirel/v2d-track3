"""Milestone 7, plate held under the rim, part 2: can the arm lower a plate held at its near/top rim into a free slot? The jaws close along the
plate's normal, so the hand points down along the plate, leaning `lean` from upright (its bottom further out). Model only, 100 sampled scenes.
For every free slot and height on the way down: the least lean the arm needs and the most lean the slot has room for. Usage: python3 probes/m7_rim_place.py <seed0> <n> <out.json>"""
import json
import os
import sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import harness4  # noqa: F401
from actions import Robot
from sim.rack import END_MARGIN, FIN_T, FLOOR_Z, sample_scene
from sim.scene import base_spec
from sim.tasks_common import start_sim

E = 0.012                          # pad centre this far inside the rim
spec = base_spec()
spec.worldbody.add_camera(name='cam', pos=[0.2, -0.3, 0.5])
m = spec.compile()
d, rb, cam = start_sim(m, None)
r = Robot(rb, cam, d, np.random.default_rng(0))


def reachable(rad, z, lean, q0):
    """TCP at (rad, 0, z); hand pointing down and outwards by lean from the vertical; closing axis in the vertical plane."""
    a = np.array([np.sin(lean), 0, -np.cos(lean)])
    x = np.array([np.cos(lean), 0, np.sin(lean)])
    best = None
    for s in (1, -1):
        R = np.c_[s * x, np.cross(-a, s * x), -a]
        for start in ([r.seed([rad, 0, z])] if q0 is None else [q0]):
            q, ep, er = r.ik(np.array([rad, 0, z]), R, start, iters=120)
            if best is None or ep + 0.05 * er < best[0]:
                best = (ep + 0.05 * er, ep < 0.003 and er < 0.05)
    return best[1]


out = []
for seed in range(int(sys.argv[1]), int(sys.argv[1]) + int(sys.argv[2])):
    s = sample_scene(np.random.default_rng(seed))
    D, h = s.plate.D, s.plate.h
    slots = []
    for i, c in enumerate(s.slot_centres()):
        if i >= s.n_slots - s.n_pre:                        # taken (the farthest ones are)
            continue
        rs = float(np.hypot(*c))
        room = s.pitch - FIN_T - h                          # beside the plate, over the fin height
        lean_max = float(np.degrees(np.arctan(room / s.fin_h)))
        # the lean may shrink on the way down: at every height of the plate's bottom, the least lean the arm needs
        # against the most lean the slot allows at that depth (2 mm of its room kept)
        need, allow = [], []
        for zb in np.linspace(s.wall_z + 0.008, FLOOR_Z + 0.002, 6):
            depth = FLOOR_Z + s.fin_h - zb
            allow.append(35.0 if depth <= 0 else min(35.0, float(np.degrees(np.arctan((room - 0.002) / depth)))))
            got = None
            for deg in range(0, 34, 3):
                t = np.radians(deg)
                if reachable(rs - (D - E) * np.sin(t), zb + (D - E) * np.cos(t), t, None):
                    got = deg
                    break
            need.append(got)
        ok = all(n is not None and n <= a for n, a in zip(need, allow))
        slots.append(dict(i=i, r=round(rs, 3), ok=ok, need=need, allow=[round(x, 1) for x in allow]))
    fits = [k['i'] for k in slots if k['ok']]
    out.append(dict(seed=seed, slots=slots, fits=fits))
print('scenes with a slot the arm can fill:', sum(bool(x['fits']) for x in out), '/', len(out))
S = [k for x in out for k in x['slots']]
for lo, hi in ((0.24, 0.26), (0.26, 0.28), (0.28, 0.30), (0.30, 0.36)):
    K = [k for k in S if lo <= k['r'] < hi]
    if K:
        print(lo, hi, 'slots', len(K), 'ok', sum(k['ok'] for k in K), 'need', K[0]['need'], 'allow', K[0]['allow'])
json.dump(out, open(sys.argv[3], 'w'))
