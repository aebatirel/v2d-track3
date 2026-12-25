"""WITHDRAWN RESULT: h_need comes out 2-4 mm too low (found when the first simulated trial put the finger on top of the plate); see
results/README.md, milestone 7. Kept as run.
Milestone 7, plate held under the rim: does a finger fit under the brim, and does the 5-joint arm get there?
Model only (the arm's own meshes, no simulation of contact). For a near-side rim point at distance r from the base axis and a hand
pitched beta below level, jaws closing in the vertical plane, one finger E under the brim: put the hand as low as the table allows
(lowest point CLEAR above it) and read the height the brim's underside must have for that finger to pass (h_need).
Then compare with the plates of 100 sampled rack scenes, where they lie and after dragging them outwards.
Usage: python3 probes/m7_under_rim.py [out.json]"""
import json
import os
import sys
import numpy as np
import mujoco
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import harness4  # noqa: F401
from actions import Robot
from actions.robot import HOME, TCP_LOCAL
from sim.scene import base_spec
from sim.rack import T_PLATE, sample_scene
from sim.tasks_common import start_sim
from smooth6 import ArmSkin

E, CLEAR = 0.008, 0.001
spec = base_spec()
spec.worldbody.add_camera(name='cam', pos=[0.2, -0.3, 0.5])
m = spec.compile()
d, rb, cam = start_sim(m, None)
r = Robot(rb, cam, d, np.random.default_rng(0))
skin = ArmSkin(m, spacing=0.003)
names = {g: mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, int(m.geom_bodyid[g])) for g, _ in skin.geoms}
HAND = [k for k, (g, _) in enumerate(skin.geoms) if names[g] in ('gripper', 'moving_jaw_so101_v1', 'wrist')]


def hand(q):
    skin.d.qpos[:6] = q
    mujoco.mj_kinematics(m, skin.d)
    out = []
    for k in HAND:
        g, X = skin.geoms[k]
        out.append((names[g], skin.d.geom_xpos[g] + X @ skin.d.geom_xmat[g].reshape(3, 3).T))
    return out


def pose(rim, beta, below, gap):
    """TCP pose with the finger `below` ('fixed' or 'moving') E inside the rim at x = rim, inner face at the TCP height."""
    a = np.array([np.cos(beta), 0, -np.sin(beta)])                 # approach, towards the fingertips
    up = np.array([np.sin(beta), 0, np.cos(beta)])                 # square to it, in the vertical plane
    x = up if below == 'fixed' else -up                            # closing axis: fixed jaw -> moving jaw
    z = -a
    return np.c_[x, np.cross(z, x), z], a, up


rows = []
for below in ('fixed', 'moving'):
    for rim in np.arange(0.09, 0.341, 0.01):
        best = None
        for beta in np.radians(np.arange(0, 61, 2.5)):
            gap = 0.016
            R, a, up = pose(rim, beta, below, gap)
            h, q = 0.012, None
            for _ in range(4):
                # pad centre is 16.5 mm behind the tip: the tip goes E inside the rim
                tcp = np.array([rim + E, 0, h]) - a * 0.0165 + (0 if below == 'fixed' else 1) * up * gap
                q0 = r.seed(tcp)
                q0[3] = np.clip(1.2 - (np.pi / 2 - beta), -1.6, 1.6)
                q0[4] = 0.0 if below == 'moving' else np.pi
                cand = []
                for roll in (0.0, np.pi / 2, -np.pi / 2, 2.7, -2.7):
                    q0[4] = roll
                    for w in (0.25, 0.08):
                        qq, ep, er = r.ik(tcp, R, q0, iters=200, w_rot=w)
                        cand.append((ep + 0.05 * er, ep, er, qq))
                _, ep, er, q = min(cand, key=lambda c: c[0])
                if ep > 0.003 or er > 0.05:
                    q = None
                    break
                q = np.r_[q[:5], r.jaw(gap)]
                H = hand(q)
                low = min(P[:, 2].min() for _, P in H)
                if abs(low - CLEAR) < 2e-4:
                    break
                h += CLEAR - low
            if q is None:
                continue
            fin = dict(fixed='gripper', moving='moving_jaw_so101_v1')[below]
            P = np.vstack([P for n, P in H if n == fin])
            in_ = P[(P[:, 0] > rim) & (P[:, 0] < rim + E + 0.02)]
            # points of the lower finger: under its inner face (the upper finger belongs to the other body)
            need = float(in_[:, 2].max()) if len(in_) else np.nan
            if best is None or need < best[0]:
                best = (need, float(np.degrees(beta)))
        rows.append(dict(below=below, rim=round(float(rim), 3), h_need_mm=None if best is None else round(best[0] * 1000, 1),
                         beta_deg=None if best is None else best[1]))
        print(rows[-1], flush=True)
T = {b: ([x['rim'] for x in rows if x['below'] == b and x['h_need_mm']], [x['h_need_mm'] for x in rows if x['below'] == b and x['h_need_mm']]) for b in ('fixed', 'moving')}
res = []
for seed in range(94500, 94600):
    s = sample_scene(np.random.default_rng(seed))
    c, under = float(np.hypot(*s.plate_xy)), (s.plate.h - T_PLATE) * 1000
    need = lambda rim: min(np.interp(rim, *T[b], left=np.inf, right=np.inf) if T[b][0] else np.inf for b in T)
    res.append(dict(seed=seed, rim=round(c - s.plate.R, 3), under_mm=round(under, 1), spare_mm=float(under - need(c - s.plate.R)),
                    spare_dragged_mm=float(max(under - need(x) for x in np.arange(c - s.plate.R, 0.34 - 0.0, 0.01)))))
out = dict(table=rows, scenes=res, share_direct=float(np.mean([x['spare_mm'] >= 1 for x in res])), share_dragged=float(np.mean([x['spare_dragged_mm'] >= 1 for x in res])))
for x in res:
    for k in ('spare_mm', 'spare_dragged_mm'):
        x[k] = None if not np.isfinite(x[k]) else round(x[k], 1)
print('share of 100 scenes with >= 1 mm to spare: where it lies', out['share_direct'], ', after dragging', out['share_dragged'])
print('rim distance', np.percentile([x['rim'] for x in res], [0, 50, 100]), 'underside mm', np.percentile([x['under_mm'] for x in res], [0, 50, 100]))
if len(sys.argv) > 1:
    json.dump(out, open(sys.argv[1], 'w'), indent=1)
