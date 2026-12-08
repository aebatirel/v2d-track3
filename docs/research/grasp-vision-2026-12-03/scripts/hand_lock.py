"""Step 4 (tracking-physics-ideas.md D, H-lock; pre-registration step4_prereg.md): while an object is held, does fusing
our object track with our hand track lower the object's path error?

INFERENCE SIDE (no ground truth):
- Holds: our reference's hold phases of >= 15 frames (pipeline/hold_phases.py), as pressure_map.py.
- Object pose O_k = world_T_cam_k @ cam_T_obj_k (perc2 poses.npz).
- Hand frame H_k from our MediaPipe stereo joints (hands.npz, same world), frames where the hand is measured and has
  depth only: origin = wrist (joint 0); x = towards the middle-finger MCP (9); z = normal of (wrist, index MCP 5,
  pinky MCP 17); y = z x x.
- Grip G_k = H_k^-1 O_k. Robust grip G: translation = per-axis median; rotation = Rotation.mean of the frames whose
  grip translation is within 3 MAD (per-axis median absolute deviation, floor 1 mm) of the median, in all axes.
- Locked pose L_k = H_k G (frames with a hand frame).
- Noise of each source in the hold: residual of the object-centroid path from a Savitzky-Golay fit (window 9, order 2);
  var = median of squared residual norms. Weight of the hand w = var_O / (var_O + var_L).
- FUSE (primary): centroid (1 - w) O + w L, rotation slerp(R_O, R_L, w), per frame with a hand frame; O elsewhere.
- Descriptive arms: LOCK (L_k replaces O_k), SMOOTH (O's centroid path and rotations Savitzky-Golay-smoothed, the same
  window; the control for "it is only smoothing"), FUSE+SMOOTH.

DIAGNOSTIC SIDE [D] (mocap, after inference):
- Per object, one alignment W and body offset X from the UNFUSED track over all frames (traj_decomp.py / pressure_map
  align_WX), then held for every arm, so no arm gains from re-alignment.
- Frame error = ADD-S of 300 public-scan points, after W and X. Evaluated frames: held frames of holds whose object is
  tracked (own-name path error <= 20 mm).

Usage: python hand_lock.py --split SPLIT.json --gt T3_PUBLIC --scans SCAN_ROOT --lib LIBRARY_V2 --out OUT.json [--eps 18,39]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot
from scipy.spatial.transform import Slerp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pressure_map import align_WX  # noqa: E402
from score_c1_mano import T_of, apply  # noqa: E402

REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / 'docs' / 'research' / 'approaches-2026-10-25' / 'approach3-scripts'))
from common import hold_list, load_ref  # noqa: E402

WIN, ORD = 9, 2


def hand_frame(J):
    o = J[0]
    x = J[9] - o
    z = np.cross(J[5] - o, J[17] - o)
    if np.linalg.norm(x) < 1e-4 or np.linalg.norm(z) < 1e-8:
        return None
    x /= np.linalg.norm(x)
    z -= x * (z @ x)
    z /= np.linalg.norm(z)
    T = np.eye(4)
    T[:3, :3] = np.stack([x, np.cross(z, x), z], 1)
    T[:3, 3] = o
    return T


def noise(Pc):
    if len(Pc) < WIN + 2:
        return None
    r = Pc - savgol_filter(Pc, WIN, ORD, axis=0)
    return float(np.median((r ** 2).sum(1)))


def smooth_poses(T):
    if len(T) < WIN + 2:
        return T.copy()
    S = T.copy()
    S[:, :3, 3] = savgol_filter(T[:, :3, 3], WIN, ORD, axis=0)
    q = Rot.from_matrix(T[:, :3, :3]).as_quat()
    q *= np.sign((q * q[:1]).sum(1, keepdims=True))         # one hemisphere
    q = savgol_filter(q, WIN, ORD, axis=0)
    S[:, :3, :3] = Rot.from_quat(q / np.linalg.norm(q, axis=1, keepdims=True)).as_matrix()
    return S


def blend(A, B, w):
    T = A.copy()
    T[:3, 3] = (1 - w) * A[:3, 3] + w * B[:3, 3]
    T[:3, :3] = Slerp([0, 1], Rot.from_matrix(np.stack([A[:3, :3], B[:3, :3]])))([w]).as_matrix()[0]
    return T


def episode(ep, spec, gt_root, scan_root, lib):
    d = load_ref(spec['ref'])
    names = d['names']
    H = np.load(spec['hands'])
    P = np.load(spec['poses'])
    W_C = P['world_T_cam'].astype(float)
    Tn = min(len(W_C), int(H['T']), d['T'])
    O = {n: np.stack([W_C[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}
    com = {}
    for n in names:
        m = trimesh.load(Path(lib) / f'{n}.glb', force='mesh')
        com[n] = (m.triangles_center * m.area_faces[:, None]).sum(0) / m.area
    arms = {a: {n: O[n].copy() for n in names} for a in ('fuse', 'lock', 'smooth', 'fuse_smooth')}
    holds = []
    for ph in hold_list(spec['ref']):
        if ph['end'] - ph['start'] < 15:
            continue
        side, obj = ph['hand'][0], ph['object']
        s = 'right' if side == 'r' else 'left'
        ks = np.arange(ph['start'], min(ph['end'], Tn))
        h = {'episode': ep, 'hand': side, 'object': obj, 'start': int(ks[0]), 'frames': len(ks)}
        Hk = {}
        for k in ks:
            if H[f'measured_{s}'][k] and H[f'depth_ok_{s}'][k]:
                F = hand_frame(H[f'joints_{s}'][k].astype(float))
                if F is not None:
                    Hk[int(k)] = F
        h['hand_frames'] = len(Hk)
        Ok = O[obj][ks]
        arms['smooth'][obj][ks] = smooth_poses(Ok)
        if len(Hk) < WIN + 2:
            h['skipped'] = 'too few hand frames'
            holds.append(h)
            arms['fuse_smooth'][obj][ks] = smooth_poses(Ok)
            continue
        kk = sorted(Hk)
        G = np.stack([np.linalg.inv(Hk[k]) @ O[obj][k] for k in kk])
        t = G[:, :3, 3]
        med = np.median(t, 0)
        mad = np.maximum(np.median(np.abs(t - med), 0), 1e-3)
        inl = (np.abs(t - med) <= 3 * mad).all(1)
        Gm = np.eye(4)
        Gm[:3, 3] = med
        Gm[:3, :3] = Rot.from_matrix(G[inl, :3, :3]).mean().as_matrix()
        L = {k: Hk[k] @ Gm for k in kk}
        cO = np.stack([apply(O[obj][k], com[obj][None])[0] for k in kk])
        cL = np.stack([apply(L[k], com[obj][None])[0] for k in kk])
        vO, vL = noise(cO), noise(cL)
        w = vO / (vO + vL) if vO is not None and vL is not None and vO + vL > 0 else 0.0
        h.update({'grip_inliers': int(inl.sum()), 'grip_spread_mm': round(1000 * float(np.median(np.linalg.norm(t - med, axis=1))), 1),
                  'noise_obj_mm': round(1000 * np.sqrt(vO), 2), 'noise_hand_mm': round(1000 * np.sqrt(vL), 2),
                  'w_hand': round(float(w), 3)})
        for k in kk:
            arms['fuse'][obj][k] = blend(O[obj][k], L[k], w)
            arms['lock'][obj][k] = L[k]
        arms['fuse_smooth'][obj][ks] = smooth_poses(arms['fuse'][obj][ks])
        holds.append(h)

    # ---------------- [D] mocap, after inference ----------------
    rows = pq.read_table(Path(gt_root) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    Tg = min(Tn, len(rows))
    per = []
    for o in sorted({h['object'] for h in holds}):
        GT = np.stack([T_of(np.array([x for x in r if x['name'] == o][0]['pose'], float)) for r in rows[:Tg]])
        sp = Path(scan_root) / o / f'{o}.glb'
        sp = sp if sp.exists() else Path(scan_root) / o / f'{o}_visual.glb'
        ms = trimesh.load(sp, force='mesh')
        pts = np.asarray(trimesh.sample.sample_surface(ms, 300, seed=0)[0])
        W, X, e = align_WX(O[o][:Tg], GT, pts)
        tracked = 1000 * e <= 20
        for h in holds:
            if h['object'] == o:
                h['path_error_mm'] = round(1000 * e, 1)
                h['tracked'] = bool(tracked)
        for h in holds:
            if h['object'] != o or 'skipped' in h:
                continue
            for k in range(h['start'], min(h['start'] + h['frames'], Tg)):
                kd = cKDTree(apply(GT[k], pts))
                r = {'ep': ep, 'object': o, 'hand': h['hand'], 'k': k, 'tracked': bool(tracked)}
                for a, T in [('orig', O[o])] + [(a, arms[a][o]) for a in arms]:
                    r[a] = round(1000 * float(kd.query(apply(W @ T[k] @ X, pts))[0].mean()), 2)
                per.append(r)
    return holds, per


def summarise(holds, per):
    R = [r for r in per if r['tracked']]
    s = {'holds': len(holds), 'holds_used': sum(1 for h in holds if 'skipped' not in h and h.get('tracked')),
         'frames': len(R)}
    if R:
        for a in ('orig', 'fuse', 'lock', 'smooth', 'fuse_smooth'):
            v = np.array([r[a] for r in R])
            s[a] = {'median_mm': round(float(np.median(v)), 2), 'p90_mm': round(float(np.percentile(v, 90)), 2)}
        for a in ('fuse', 'lock', 'smooth', 'fuse_smooth'):
            s[a]['p90_change'] = round(s[a]['p90_mm'] / s['orig']['p90_mm'] - 1, 3)
            s[a]['median_change_mm'] = round(s[a]['median_mm'] - s['orig']['median_mm'], 2)
        U = [h for h in holds if 'w_hand' in h and h.get('tracked')]
        s['w_hand_median'] = float(np.median([h['w_hand'] for h in U])) if U else None
        s['noise_obj_mm_median'] = float(np.median([h['noise_obj_mm'] for h in U])) if U else None
        s['noise_hand_mm_median'] = float(np.median([h['noise_hand_mm'] for h in U])) if U else None
        s['grip_spread_mm_median'] = float(np.median([h['grip_spread_mm'] for h in U])) if U else None
    return s


def verdict(s):
    if s.get('frames', 0) < 200:
        return {'H-lock': 'INVALID: fewer than 200 held frames on tracked objects'}
    f = s['fuse']
    v = {'H-lock': 'not falsified' if f['p90_change'] <= -0.20 and f['median_change_mm'] <= 0.2 else
         'falsified: ' + '; '.join(x for x, c in (('p90 not down by 20 %', f['p90_change'] > -0.20),
                                                  ('median up by more than 0.2 mm', f['median_change_mm'] > 0.2)) if c)}
    fs, sm = s['fuse_smooth'], s['smooth']
    v['H-lock-b'] = ('not falsified' if fs['p90_mm'] <= sm['p90_mm'] - 0.5 else
                     'falsified: fuse+smooth p90 not 0.5 mm below smooth-only')
    return v


def main():
    ap = argparse.ArgumentParser()
    for k in ('split', 'gt', 'scans', 'lib', 'out'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--eps', default='')
    a = ap.parse_args()
    spec = json.load(open(a.split))
    if a.eps:
        spec = {k: v for k, v in spec.items() if k in a.eps.split(',')}
    Hs, Rs = [], []
    for ep, sp in sorted(spec.items(), key=lambda x: int(x[0])):
        h, r = episode(int(ep), sp, a.gt, a.scans, a.lib)
        Hs += h
        Rs += r
        print(ep, 'holds', len(h), 'frames', len(r), flush=True)
    s = summarise(Hs, Rs)
    out = {'definitions': __doc__.split('Usage:')[0], 'summary': s, 'verdict': verdict(s), 'holds': Hs, 'per_frame': Rs}
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps({'summary': s, 'verdict': out['verdict']}, indent=1))


if __name__ == '__main__':
    main()
