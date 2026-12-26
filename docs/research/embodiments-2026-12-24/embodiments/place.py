"""Where to stand an arm and which posture to use, from kinematics and the camera alone (no task, no result):
    python3 place.py <robot module> search <part> <parts> <out.json>    one share of the grid
    python3 place.py <robot module> pick <in.json>...                    choose, find a home, write <robot>_place.json
Score of a candidate, over the work area the library uses (x 0-0.32, y +-0.24 m, z 3 and 15 cm):
  miss  poses out of reach: `up` hand down at 8 azimuths; `side` (counts 4) hand on its side pointing outwards at 9 places with
        finger A at each of 4 sides (`lost`), both straight from upright and turned there in small steps
        (version 1, place1.py, took either way round as reached: the library cares which finger is where; rack 0/10)
  low   any link of the arm (not the hand) under 2 cm
  cam   poses with the arm within 13 cm (axis) of the camera: it would hit it
  sing  5th percentile of the smallest singular value (metres, 5 cm per rad)
  edge  5th percentile of the distance to the nearest joint limit (rad)
  see   share of points 4 cm beside the pads that the camera sees past the arm"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
name = sys.argv[1]
run.use_robot(name)
import importlib
import mujoco
import numpy as np
from embodiments import twofinger as T
from lib5 import _tilt_R as tilt_R
from sim.control import topdown_R
mod = importlib.import_module('embodiments.' + name)
C = T.C
from sim.pick_place import CAM_NOMINAL
CAM = np.asarray(CAM_NOMINAL['pos'], float)


def robot():
    m = mod.base_spec().compile(); d = mujoco.MjData(m); d.qpos[:C.N] = C.A_HOME; mujoco.mj_forward(m, d)
    return T.ROBOT(T.Arm(m, d), None, d, np.random.default_rng(0))


def set_seed(base, swivel, flip):
    """Seed: hand down 0.5 m ahead of the base, the spare joint at `swivel`, the hand turned by `flip` half turns."""
    C.BASE_XY, C.BASE_Z, C.ROLL0 = tuple(base[:2]), base[2], 0.0
    C.A_SEED = np.array([0, -0.3, swivel, -2.2, 0, 1.9, 0.785 + (0 if not flip else -np.pi)])
    r = robot()
    R = topdown_R(0.0)
    for _ in range(6):
        a, ep, er = r._ik(np.array([base[0] + 0.5, base[1], 0.10]), R, C.A_SEED, (0.0, C.TABLE[0, 2]), 300)
        C.A_SEED = np.r_[0.0, a[1], swivel, a[3:]]
    C.A_SEED, C.ROLL0 = a, float(a[C.API[4]])
    return r, ep < 1e-3 and er < 0.01


def measure(r, quick=False):
    up = low = cam = n = 0; sing, edge, see = [], [], []
    tool, arm = (0.0, C.TABLE[0, 2]), r._arm
    links = [b for b in range(arm.mk.nbody) if arm.mk.body(b).name.startswith('link') and arm.mk.body(b).name not in ('link0', 'link7')]
    chain = [b for b in range(1, arm.mk.nbody) if arm.mk.body(b).name.startswith('link') or arm.mk.body(b).name == 'hand']
    jp, jr = np.zeros((3, arm.mk.nv)), np.zeros((3, arm.mk.nv))

    def look(a, p, R):
        nonlocal low, cam
        arm.flange(a); mujoco.mj_comPos(arm.mk, arm.dk); mujoco.mj_jacSite(arm.mk, arm.dk, jp, jr, arm.sid)
        sing.append(np.linalg.svd(np.r_[jp, 0.05 * jr][:, :C.N], compute_uv=False)[-1])
        edge.append(np.minimum(a - arm.lo, arm.hi - a).min())
        low += min(arm.dk.xpos[b][2] for b in links) < 0.08               # link centres; a link's radius is about 6 cm
        X = np.array([arm.dk.xpos[b] for b in chain]); D = np.diff(X, axis=0)
        t = np.clip(((CAM - X[:-1]) * D).sum(1) / np.maximum((D ** 2).sum(1), 1e-9), 0, 1)
        cam += np.linalg.norm(X[:-1] + t[:, None] * D - CAM, axis=1).min() < 0.13      # link radius 7 cm, camera 3 cm, room 3 cm
        if len(sing) % 5 == 0:
            q = r._pack(a, r.jaw(0.03)); Y = R[:, 1]
            see.append(r.camera_sees(q, [p + 0.04 * Y, p - 0.04 * Y, p - 0.03 * R[:, 2]]))
    for x in np.arange(0.0, 0.33, 0.16 if quick else 0.08):
        for y in np.arange(-0.24, 0.25, 0.12 if quick else 0.08):
            for z in (0.03, 0.15):
                for az in np.radians(range(0, 360, 45)):
                    p, R = np.array([x, y, z]), topdown_R(az); n += 1
                    a0 = C.A_SEED.copy(); a0[0] += np.arctan2(y - C.BASE_XY[1], x - C.BASE_XY[0])
                    a, ep, er = r._ik(p, R, a0, tool)
                    if ep < 0.003 and er < 0.05: look(a, p, R)
                    else: up += 1
    lost = [0, 0, 0, 0]
    for x, y in ((0.12, -0.12), (0.15, 0.0), (0.12, 0.12), (0.2, -0.15), (0.22, 0.0), (0.2, 0.15), (0.28, -0.12), (0.29, 0.0), (0.28, 0.12)):
        psi = np.arctan2(y, x)
        for k, a_rel in enumerate((0.0, np.pi / 2, np.pi, -np.pi / 2)):
            a = C.A_SEED.copy(); a[0] += np.arctan2(y - C.BASE_XY[1], x - C.BASE_XY[0]); n += 1
            up0, ep, er = r._ik(np.array([x, y, 0.1]), tilt_R(psi, 0, a_rel), a, tool)
            bad, seen, a = ep > 0.003 or er > 0.05, [], up0
            for z in (0.2, 0.15, 0.08):                                # as the library plans: straight to the pose on its side
                if bad: break
                p, R = np.array([x, y, z]), tilt_R(psi, np.pi / 2, a_rel)
                a, ep, er = r._ik(p, R, a, tool); bad |= ep > 0.003 or er > 0.05; seen.append((a, p, R))
            a = up0
            for th in np.linspace(0, np.pi / 2, 16 if quick else 31):  # as the arm drives: turned there in small steps
                if bad: break
                a, ep, er = r._ik(np.array([x, y, 0.1 + 0.1 * np.sin(th)]), tilt_R(psi, th, a_rel), a, tool, drift=0.015)
                bad |= ep > 0.004 or er > 0.06
            lost[k] += bad
            if not bad:
                for q in seen: look(*q)
    return dict(miss=int(up + 4 * sum(lost)), up=int(up), side=int(sum(lost)), lost=[int(v) for v in lost], n=n, low=int(low), cam=int(cam), sing=float(np.percentile(sing, 5)), edge=float(np.percentile(edge, 5)), see=float(np.mean(see)))


if sys.argv[2] == 'search':
    part, parts, out = int(sys.argv[3]), int(sys.argv[4]), []
    grid = [((bx, by, 0.0), s, 0) for bx in (-0.5, -0.35, -0.2, -0.05, 0.12) for by in (-0.5, -0.35, 0.0, 0.35, 0.5) for s in (-0.8, 0.0, 0.8) if not (by < 0 and bx > -0.1)]   # not where the camera stands
    if len(sys.argv) > 6:                                       # refine: around the given candidates
        grid = [((round(c['base'][0] + dx, 3), round(c['base'][1] + dy, 3), c['base'][2]), round(c['swivel'] + ds, 2), c['flip'])
                for c in json.load(open(sys.argv[6])) for dx in (-0.06, 0, 0.06) for dy in (-0.07, 0, 0.07) for ds in (-0.4, 0, 0.4)]
    for base, s, f in grid[part::parts]:
        r, ok = set_seed(base, s, f)
        if ok:
            out.append(dict(base=base, swivel=s, flip=f, **measure(r, quick=True), seed=C.A_SEED.tolist(), roll0=C.ROLL0))
    json.dump(out, open(sys.argv[5], 'w'))

if sys.argv[2] == 'home':                                       # home for a chosen candidate: python3 place.py panda home cand.json out.json
    c = json.load(open(sys.argv[3]))
    C.BASE_XY, C.BASE_Z, C.ROLL0, C.A_SEED = tuple(c['base'][:2]), c['base'][2], c['roll0'], np.array(c['seed'])
    r = robot(); best = []
    area = [np.array([x, y, z]) for x in np.arange(-0.08, 0.40, 0.08) for y in np.arange(-0.28, 0.29, 0.08) for z in (0.0, 0.1, 0.2)]
    for x in np.arange(-0.3, 0.31, 0.1):
        for y in np.arange(-0.5, 0.51, 0.1):
            for z in (0.35, 0.45):                               # above anything on the table
                p = np.array([x, y, z]); a0 = C.A_SEED.copy(); a0[0] += np.arctan2(y - C.BASE_XY[1], x - C.BASE_XY[0])
                # hand down, the way round that needs no turn of the wrist
                R = T._rotvec(np.array([0, 0, a0[0]])) @ topdown_R(0.0)
                a, ep, er = r._ik(p, R, a0, (0.0, C.TABLE[0, 2]), 200)
                if ep > 0.003 or er > 0.05: continue
                sees = r.camera_sees(r._pack(a, r.jaw(0.05)), area)
                far = max(np.abs(a - (C.A_SEED + np.r_[np.arctan2(q[1] - C.BASE_XY[1], q[0] - C.BASE_XY[0]), np.zeros(C.N - 1)])).max()
                          for q in ((0.05, -0.2), (0.05, 0.2), (0.3, 0.0)))
                best.append((sees, -far, p.tolist(), a.tolist(), float(np.minimum(a - r._arm.lo, r._arm.hi - a).min())))
    best.sort(key=lambda b: (-round(b[0], 2), -b[1]))
    for b in best[:6]: print('sees %.3f, farthest joint move %.2f rad, tcp %s, limit %.2f' % (b[0], -b[1], np.round(b[2], 2), b[4]))
    json.dump(dict(base=c['base'], roll0=c['roll0'], seed=c['seed'], home=best[0][3]), open(sys.argv[4], 'w'), indent=1)

if sys.argv[2] == 'one':                                        # python3 place.py panda one x y z swivel out.json
    b = [float(v) for v in sys.argv[3:6]]; r, ok = set_seed(b, float(sys.argv[6]), 0)
    c = dict(base=b, swivel=float(sys.argv[6]), flip=0, **measure(r), seed=C.A_SEED.tolist(), roll0=C.ROLL0)
    print({k: v for k, v in c.items() if k != 'seed'}, 'seed', np.round(c['seed'], 2)); json.dump(c, open(sys.argv[7], 'w'))
