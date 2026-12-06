"""Hand-consistency checks for object tracks (stepHC_prereg.md, 2026-12-05). INFERENCE SIDE ONLY.

Inputs: our track (perc2 poses.npz: world_T_cam, cam_T_<object>), our MediaPipe hands in the same world (hands.npz:
joints_<side>, measured_<side>), our library meshes, and our reference's table plane (table_frame.npz: plane_n,
plane_d; plane_n points toward the camera, so n.x + d is the height above the table). Nothing here reads mocap or the
episode parquet.

Rules (thresholds frozen in the pre-registration):
- R-sep, a held object leaves its hand (tracking loss). Hand h holds o at measured frame g if d(g) <= 3 cm and at least
  4 of the measured frames in [g-6, g] have d <= 3 cm. Loss at the next measured frame k (k - g <= 5) if d(k) >= 8 cm
  and the object's centroid moved >= 5 cm between g and k.
- Carry prior: grip G = robust mean of H_j^-1 O_j over the measured held frames j in [g-9, g] (translation median,
  rotation mean; H = hand_lock.hand_frame). P_k = H_k G for k > g, with H interpolated over unmeasured frames, until
  the hand is unmeasured for > 30 frames or the episode ends (trailing gaps <= 30 hold the last hand frame).
- R-rise, a lift the holding hand does not make (false lift). h(k) = centroid height above the table; lifted(k) =
  h(k) >= median(h[0:10]) + 2 cm; onset k0 = first frame of each run of >= 3 lifted frames. Owner hands: measured on
  >= 3 frames of [k0-8, k0] with d <= 3 cm on >= 3 of them. Rises from the hand's measured frame nearest k0-6 to the one
  nearest k0+4 (palm = mean of joints 0, 5, 9, 13, 17; the object rise over the same two frames). Unsupported if there
  is an owner hand and none rises by >= 0.5 x the object's rise; no owner hand -> abstain. Every frame of an
  unsupported run is flagged.
d = distance from the 21 joints of a measured hand to 600 surface samples of our mesh at the tracked pose (min).

Usage: python hand_check.py POSES.npz HANDS.npz LIB_DIR OUT.json [--table table_frame.npz] [--prior OUT_prior.npz]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot
from scipy.spatial.transform import Slerp

HOLD_CM, HOLD_WIN, HOLD_MIN, SEP_CM, MOVE_CM, GAP = 3.0, 6, 4, 8.0, 5.0, 5
GRIP_WIN, CARRY_GAP = 9, 30
LIFT_CM, LIFT_RUN, OWN_WIN, OWN_MIN, RISE_FRAC = 2.0, 3, 8, 3, 0.5
SIDES = ('left', 'right')
PALM = [0, 5, 9, 13, 17]


def hand_frame(J):  # as hand_lock.hand_frame (step 4)
    o = J[0]
    x = J[9] - o
    z = np.cross(J[5] - o, J[17] - o)
    if np.linalg.norm(x) < 1e-4 or np.linalg.norm(z) < 1e-8:
        return None
    x = x / np.linalg.norm(x)
    z = z - x * (z @ x)
    z = z / np.linalg.norm(z)
    T = np.eye(4)
    T[:3, :3] = np.stack([x, np.cross(z, x), z], 1)
    T[:3, 3] = o
    return T


def load(poses, hands, lib):
    P = np.load(poses)
    H = np.load(hands)
    names = [k[6:] for k in P.files if k.startswith('cam_T_')]
    T = min(len(P['world_T_cam']), len(H['joints_left']))
    O = {n: np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)])
         for n in names}
    S = {n: np.asarray(trimesh.sample.sample_surface(trimesh.load(Path(lib) / f'{n}.glb', force='mesh'), 600,
                                                      seed=0)[0]) for n in names}
    J = {s: H[f'joints_{s}'][:T].astype(float) for s in SIDES}
    M = {s: H[f'measured_{s}'][:T].astype(bool) for s in SIDES}
    return names, T, O, S, J, M


def apply(T, X):
    return X @ T[:3, :3].T + T[:3, 3]


def distances(O, S, J, M, T):
    """d[side] (T,) in cm, NaN where the hand is not measured."""
    d = {}
    for s in SIDES:
        d[s] = np.full(T, np.nan)
        for k in np.flatnonzero(M[s]):
            d[s][k] = cKDTree(apply(O[k], S)).query(J[s][k])[0].min() * 100
    return d


def r_sep(d, m, c):
    ev = []
    mk = np.flatnonzero(m)
    for i, g in enumerate(mk[:-1]):
        if not d[g] <= HOLD_CM:
            continue
        win = mk[(mk >= g - HOLD_WIN) & (mk <= g)]
        if np.sum(d[win] <= HOLD_CM) < HOLD_MIN:
            continue
        k = mk[i + 1]
        mv = float(np.linalg.norm(c[k] - c[g]) * 100)
        if k - g <= GAP and d[k] >= SEP_CM and mv >= MOVE_CM:
            ev.append({'g': int(g), 'k': int(k), 'd_g_cm': round(float(d[g]), 2), 'd_k_cm': round(float(d[k]), 2),
                       'move_cm': round(mv, 1)})
    return ev


def hand_frames(J, m, T):
    """Hand frame per frame: measured frames as measured, gaps interpolated (linear + slerp), trailing gaps held
    for <= CARRY_GAP frames. Returns (T,4,4) with NaN where undefined, and the last frame covered."""
    Hf = np.full((T, 4, 4), np.nan)
    ok = [k for k in np.flatnonzero(m) if hand_frame(J[k]) is not None]
    for k in ok:
        Hf[k] = hand_frame(J[k])
    for a, b in zip(ok[:-1], ok[1:]):
        if b - a > 1 and b - a - 1 <= CARRY_GAP:
            sl = Slerp([a, b], Rot.from_matrix([Hf[a][:3, :3], Hf[b][:3, :3]]))
            for k in range(a + 1, b):
                Hf[k] = np.eye(4)
                Hf[k][:3, :3] = sl([k]).as_matrix()[0]
                Hf[k][:3, 3] = Hf[a][:3, 3] + (k - a) / (b - a) * (Hf[b][:3, 3] - Hf[a][:3, 3])
    if ok:
        for k in range(ok[-1] + 1, min(T, ok[-1] + 1 + CARRY_GAP)):
            Hf[k] = Hf[ok[-1]]
    return Hf


def carry(O, J, m, d, g, T):
    Hf = hand_frames(J, m, T)
    js = [j for j in range(max(0, g - GRIP_WIN), g + 1) if m[j] and d[j] <= HOLD_CM and not np.isnan(Hf[j]).any()]
    if not js:
        return None, None
    Gs = [np.linalg.inv(Hf[j]) @ O[j] for j in js]
    G = np.eye(4)
    G[:3, 3] = np.median([x[:3, 3] for x in Gs], 0)
    G[:3, :3] = Rot.from_matrix([x[:3, :3] for x in Gs]).mean().as_matrix()
    prior, end = {}, g
    for k in range(g + 1, T):
        if np.isnan(Hf[k]).any():
            break
        prior[k] = Hf[k] @ G
        end = k
    return prior, {'g': int(g), 'grip_frames': len(js), 'first': int(g + 1), 'last': int(end)}


def r_rise(h, d, m, J, plane):
    n, dd = plane
    base = float(np.median(h[:10]))
    lifted = h >= base + LIFT_CM
    out, k = [], 0
    T = len(h)
    while k < T:
        if not lifted[k]:
            k += 1
            continue
        e = k
        while e + 1 < T and lifted[e + 1]:
            e += 1
        if e - k + 1 >= LIFT_RUN:
            k0 = k
            owners, rises = [], {}
            for s in SIDES:
                fr = [j for j in range(max(0, k0 - OWN_WIN), k0 + 1) if m[s][j]]
                if len(fr) >= OWN_MIN and np.sum(d[s][fr] <= HOLD_CM) >= OWN_MIN:
                    owners.append(s)
                    mk = np.flatnonzero(m[s])
                    b = int(mk[np.argmin(np.abs(mk - (k0 - 6)))])
                    a = int(mk[np.argmin(np.abs(mk - min(T - 1, k0 + 4)))])
                    palm = lambda j: float(J[s][j][PALM].mean(0) @ n + dd) * 100  # noqa: E731
                    rises[s] = {'b': b, 'a': a, 'hand_rise_cm': round(palm(a) - palm(b), 2),
                                'obj_rise_cm': round(float(h[a] - h[b]), 2)}
            if not owners:
                verdict = 'abstain'
            elif any(r['obj_rise_cm'] <= 0 or r['hand_rise_cm'] >= RISE_FRAC * r['obj_rise_cm'] for r in rises.values()):
                verdict = 'supported'
            else:
                verdict = 'unsupported'
            out.append({'k0': int(k0), 'end': int(e), 'owners': owners, 'rises': rises, 'verdict': verdict})
        k = e + 1
    return out, base


def run(poses, hands, lib, table=None):
    names, T, O, S, J, M = load(poses, hands, lib)
    plane = None
    if table:
        t = np.load(table)
        plane = (t['plane_n'].astype(float), float(t['plane_d']))
    res, priors = {'frames': T, 'objects': {}}, {}
    for n in names:
        c = np.stack([apply(O[n][k], S[n].mean(0, keepdims=True))[0] for k in range(T)])
        d = distances(O[n], S[n], J, M, T)
        r = {'sep': [], 'carry': [], 'rise': [], 'flag_sep': [], 'flag_rise': []}
        busy_until = -1
        for s in SIDES:
            for ev in r_sep(d[s], M[s], c):
                ev['hand'] = s
                r['sep'].append(ev)
        for ev in sorted(r['sep'], key=lambda e: e['g']):
            if ev['g'] <= busy_until:
                ev['during_carry'] = True
                continue
            pr, info = carry(O[n], J[ev['hand']], M[ev['hand']], d[ev['hand']], ev['g'], T)
            if pr:
                info['hand'] = ev['hand']
                r['carry'].append(info)
                busy_until = info['last']
                for k, X in pr.items():
                    priors.setdefault(n, {})[k] = X
                r['flag_sep'] += list(range(info['first'], info['last'] + 1))
        if plane is not None:
            h = (c @ plane[0] + plane[1]) * 100
            r['rise'], r['h_base_cm'] = r_rise(h, d, M, J, plane)
            for ev in r['rise']:
                if ev['verdict'] == 'unsupported':
                    r['flag_rise'] += list(range(ev['k0'], ev['end'] + 1))
        r['flag_sep'] = sorted(set(r['flag_sep']))
        res['objects'][n] = r
    return res, priors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('poses')
    ap.add_argument('hands')
    ap.add_argument('lib')
    ap.add_argument('out')
    ap.add_argument('--table')
    ap.add_argument('--prior')
    a = ap.parse_args()
    res, priors = run(a.poses, a.hands, a.lib, a.table)
    json.dump(res, open(a.out, 'w'), indent=1)
    if a.prior and priors:
        z = {}
        for n, pr in priors.items():
            ks = sorted(pr)
            z[f'frames_{n}'] = np.array(ks)
            z[f'world_T_{n}'] = np.stack([pr[k] for k in ks]).astype(np.float32)
        np.savez(a.prior, **z)
    for n, r in res['objects'].items():
        print(n, 'sep', [(e['hand'][0], e['g'], e['k']) for e in r['sep']], 'carry', r['carry'],
              'rise', [(e['k0'], e['end'], e['verdict']) for e in r['rise']])


if __name__ == '__main__':
    sys.exit(main())
