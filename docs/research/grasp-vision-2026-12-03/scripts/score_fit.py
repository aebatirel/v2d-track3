"""Scorer for the articulated hand fit (hand_fit.py) against the translation-only placement of step 1. CPU only.

DEVELOPMENT VERSION (2026-12-04): used on dev episodes 18 / 24 / 39 to build and tune the fit. The pre-registered test
on the fresh split is fixed in a separate commit before it runs (see the results README and docs/work-log.md).

Per hold (>= 15 frames, any object; holds from our references) and matched hold frame, exactly as score_gate.py:
WiLoR hand match, placement B (stereo wrist offset, else WiLoR's monocular placement A), our perceived object frame,
the translation fit driven by HACO's mask (<= 30 mm). That hand is placement T ("translation-only").
Placement A ("articulated") = hand_fit.fit_hold started from T, over all matched frames of the hold together.
Contact sets on each placement P in {T, A}: prox10_P (every vertex within 10 mm of our surface), gate10_P (HACO mask and
within 10 mm); MP = our reference's MediaPipe contact slots.
Metrics (ground truth read only here, after inference; registration G and the 20 mm rule as score_gate.py):
  physics    LP feasibility on lifted frames, score_c2_lp.py definitions (as score_gate.py);
  placement  share of the set's vertices within 10 mm of the mocap-posed scan (registered holds);
  thumb      per hold, share of hold frames with a thumb-region vertex in the set; median over holds;
  grasp      per matched frame of a registered hold, against the mocap-posed scan: OPPOSITION = some thumb-region vertex
             and some vertex of the four fingers' distal segments within 10 mm of the true surface; PENETRATION = the
             deepest vertex inside the true surface (signed by the nearest sample's normal) is deeper than 10 mm.
             plausible = opposition and not penetration. Pooled share over frames.
  image      median pixel distance between the placement's 21 projected joints and MediaPipe's 2-D keypoints (frames
             where MediaPipe measured the hand); our 2-D evidence, so not independent of the fit.
Usage: python score_fit.py --box WILOR_HACO_DIR --split SPLIT.json --gt T3_PUBLIC --meshes MESH_ROOT --out OUT.json
       [--cfg '{"wcon": 2}'] [--eps 18,39]"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hand_fit import ScanN, fit_hold, undistort  # noqa: E402
from score_c1_mano import MP_THUMB_SLOTS, REPO, T_of, apply, kabsch, mano_regions  # noqa: E402
from score_c2_lp import FPS, feasible, voxel_merge  # noqa: E402
from score_c2_lp import G as GRAV  # noqa: E402

SETS = ['prox10_T', 'prox10_A', 'gate10_T', 'gate10_A']
PLACE = ['T', 'A']


def distal_fingers(aux):
    names = [str(x) for x in aux['joint_names']]
    dj = aux['dominant_joint']
    return np.isin(dj, [names.index(f'{f}_{s}') for f in ('Index', 'Middle', 'Ring', 'Pinky') for s in (2, 3)])


def episode(ep, spec, box, aux, gt_root, mesh_root, scans, lp_scans, cfg):
    from common import hold_list, load_ref
    thumb, _ = mano_regions(aux)
    fingers = distal_fingers(aux)
    W = aux['lbs_weights'].astype(float)
    Z = np.load(box / f'ep{ep}.npz')
    H = np.load(spec['hands'])
    P = np.load(spec['poses'])
    W_C = P['world_T_cam'].astype(float)
    T_ra = H['T_rect_a'].astype(float)
    Ka, Da = H['Ka'].astype(float), H['Da'].astype(float)
    f = 0.5 * (Ka[0, 0] + Ka[1, 1])
    off = int(H['a_offset'])
    d = load_ref(spec['ref'])
    names = d['names']
    for n in names:
        if n not in scans:
            sp_ = Path(mesh_root) / n / f'{n}.glb'
            p = sp_ if sp_.exists() else Path(mesh_root) / n / f'{n}_visual.glb'
            scans[n] = ScanN(p)
            m = trimesh.load(p, force='mesh')
            S, fi = trimesh.sample.sample_surface(m, 200_000, seed=0)
            lp_scans[n] = (cKDTree(np.asarray(S)), -np.asarray(m.face_normals[fi]), np.asarray(m.centroid),
                           np.asarray(trimesh.load(REPO / 'meshes' / 'library_v3' / f'{n}.glb', force='mesh').centroid))
    rows = pq.read_table(Path(gt_root) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    GT = {n: np.stack([T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows]) for n in names}
    Tn = min(len(W_C), len(rows), int(H['T']))
    PW = {n: np.stack([W_C[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}
    few = {n: scans[n].P[np.random.default_rng(0).choice(len(scans[n].P), 300, replace=False)] for n in names}
    sp = np.stack([np.r_[np.inf, np.linalg.norm(np.diff(GT[n][:Tn, :3, 3], axis=0), axis=1) * 20.25] for n in names], 1)
    rest = [k for k in range(1, Tn) if (sp[k] < 0.01).all()][:10] or [0]
    G = kabsch(np.concatenate([apply(PW[n][k], few[n]) for k in rest for n in names]),
               np.concatenate([apply(GT[n][k], few[n]) for k in rest for n in names]))
    reg = {n: np.array([np.linalg.norm(apply(G @ PW[n][k], few[n]) - apply(GT[n][k], few[n]), axis=1).mean()
                        for k in range(Tn)]) for n in names}
    by_frame = {}
    for i, j in enumerate(Z['frame']):
        by_frame.setdefault(int(j), []).append(i)
    mask = Z['haco_mask'].astype(bool)

    def match(k, side):
        cand = by_frame.get(k + off, [])
        if not cand:
            return None
        s = 'right' if side == 'r' else 'left'
        if H[f'measured_{s}'][k]:
            uv = H[f'uv_a_{s}'][k]
            best, bn = None, 10
            for i in cand:
                b = Z['box'][i]
                inside = int(((uv[:, 0] >= b[0]) & (uv[:, 0] <= b[2]) & (uv[:, 1] >= b[1]) & (uv[:, 1] <= b[3])).sum())
                if inside > bn or (inside == bn and best is not None and Z['conf'][i] > Z['conf'][best]):
                    best, bn = i, inside
            return best
        same = [i for i in cand if Z['side'][i] == (1 if side == 'r' else 0)]
        return max(same, key=lambda i: Z['conf'][i]) if same else None

    def place_B(i, k, side):
        s, tx, ty = (float(x) for x in Z['pred_cam'][i])
        tz = 2 * f / (float(Z['crop_size'][i]) * s + 1e-9)
        xn, yn = cv2.undistortPoints(Z['crop_center'][i].reshape(1, 1, 2).astype(np.float64), Ka, Da).reshape(2)
        V, J = Z['verts'][i].astype(float), Z['joints'][i].astype(float)
        sn = 'right' if side == 'r' else 'left'
        if H[f'measured_{sn}'][k] and H[f'depth_ok_{sn}'][k]:
            Ja = apply(np.linalg.inv(W_C[k] @ T_ra), H[f'joints_{sn}'][k].astype(float))
            o = np.median(Ja - J, axis=0)
            return V + o, J + o, True
        o = np.array([tx + xn * tz, ty + yn * tz, tz])
        return V + o, J + o, False

    holds, recs = [], []
    for ph in hold_list(spec['ref']):
        if ph['end'] - ph['start'] < 15:
            continue
        side, obj, a0, a1 = ph['hand'][0], ph['object'], ph['start'], ph['end']
        sn = 'right' if side == 'r' else 'left'
        on = d[f'pid_{ph["hand"]}'][a0:a1] == names.index(obj) + 1
        h = {'episode': ep, 'hand': side, 'object': obj, 'frames': [int(a0), int(a1)], 'hold_frames': int(a1 - a0),
             'registration_residual_mm': round(float(1000 * np.median(reg[obj][a0:min(a1, Tn)])), 1),
             'mp_thumb_share': round(float(on[:, MP_THUMB_SLOTS].any(1).mean()), 3), 'matched': 0, 'B_fallback': 0,
             'thumb': {v: 0 for v in SETS}, 'within': {v: [0, 0] for v in SETS}, 'n_vertices': {v: 0 for v in SETS},
             'grasp': {p: {'frames': 0, 'opposition': 0, 'penetration': 0, 'plausible': 0} for p in PLACE},
             'image_px': {p: [] for p in PLACE}}
        F = []   # matched frames: dict per frame
        for k in range(a0, min(a1, Tn)):
            i = match(k, side)
            if i is None:
                continue
            Va, Ja, usedB = place_B(i, k, side)
            to_obj = np.linalg.inv(PW[obj][k]) @ W_C[k] @ T_ra
            to_gt = np.linalg.inv(GT[obj][k]) @ G @ W_C[k] @ T_ra
            Vo, Jo = apply(to_obj, Va), apply(to_obj, Ja)
            m = mask[i]
            delta = np.zeros(3)
            if m.any():
                for _ in range(10):
                    _, q, _ = scans[obj].signed(Vo[m] + delta)
                    delta += (q - (Vo[m] + delta)).mean(0)
                    nd = np.linalg.norm(delta)
                    if nd > 0.03:
                        delta *= 0.03 / nd
            meas = bool(H[f'measured_{sn}'][k])
            F.append({'k': k, 'i': i, 'usedB': usedB, 'to_obj': to_obj, 'to_gt': to_gt, 'm': m,
                      'V': Vo + delta, 'J': Jo + delta, 'meas': meas,
                      'uvn': undistort(H[f'uv_a_{sn}'][k], Ka, Da) if meas else np.zeros((21, 2)),
                      'J3': apply(to_obj @ np.linalg.inv(W_C[k] @ T_ra), H[f'joints_{sn}'][k].astype(float)),
                      'm3': meas and bool(H[f'depth_ok_{sn}'][k])})
        h['matched'] = len(F)
        h['B_fallback'] = sum(not x['usedB'] for x in F)
        if F:
            t0 = time.time()
            ks = np.array([x['k'] for x in F])
            VA, JA, rep = fit_hold(np.stack([x['V'] for x in F]), np.stack([x['J'] for x in F]), W, scans[obj],
                                   np.stack([np.linalg.inv(x['to_obj']) for x in F]), np.stack([x['uvn'] for x in F]),
                                   np.array([x['meas'] for x in F]), f, np.stack([x['J3'] for x in F]),
                                   np.array([x['m3'] for x in F]), np.r_[False, np.diff(ks) == 1], cfg)
            h['fit'] = {**rep, 'seconds': round(time.time() - t0, 1)}
            for x, va, ja in zip(F, VA, JA):
                x['VA'], x['JA'] = va, ja
        registered = h['registration_residual_mm'] <= 20
        for x in F:
            to_gt_obj = x['to_gt'] @ np.linalg.inv(x['to_obj'])
            pts = {}
            for p in PLACE:
                X, Jx = (x['V'], x['J']) if p == 'T' else (x['VA'], x['JA'])
                dour = np.abs(scans[obj].signed(X)[0])
                sel = {f'prox10_{p}': dour <= 0.010, f'gate10_{p}': x['m'] & (dour <= 0.010)}
                sgt = scans[obj].signed(apply(to_gt_obj, X))[0]
                for v, s in sel.items():
                    h['thumb'][v] += int((s & thumb).any())
                    h['n_vertices'][v] += int(s.sum())
                    if s.any() and registered:
                        w = np.abs(sgt[s]) <= 0.010
                        h['within'][v][0] += int(w.sum())
                        h['within'][v][1] += int(w.size)
                    pts[v] = X[s]
                if registered:
                    g = h['grasp'][p]
                    opp = bool((np.abs(sgt[thumb]) <= 0.010).any() and (np.abs(sgt[fingers]) <= 0.010).any())
                    pen = bool(-sgt.min() > 0.010)
                    g['frames'] += 1
                    g['opposition'] += int(opp)
                    g['penetration'] += int(pen)
                    g['plausible'] += int(opp and not pen)
                if x['meas']:
                    Jc = apply(np.linalg.inv(x['to_obj']), Jx)
                    pr = Jc[:, :2] / Jc[:, 2:]
                    h['image_px'][p].append(float(np.median(f * np.linalg.norm(pr - x['uvn'], axis=1))))
            recs.append({'hold': len(holds), 'k': x['k'], 'object': obj, 'pts': pts})
        h['image_px'] = {p: round(float(np.median(v)), 2) if v else None for p, v in h['image_px'].items()}
        holds.append(h)
    lp = []
    for o in sorted({h['object'] for h in holds}):
        kd, inward, com, lib_com = lp_scans[o]
        j = [x['name'] for x in rows[0]].index(o)
        Xo = np.array([r[j]['pose'][:3] for r in rows], float)
        R = Rot.from_quat(np.array([r[j]['pose'][3:7] for r in rows], float)[:, [1, 2, 3, 0]])
        acc = savgol_filter(Xo, 9, 2, deriv=2, axis=0) * FPS ** 2
        lifted = Xo[:, 2] >= np.median(Xo[:10, 2]) + 0.02
        jr = names.index(o)
        mpc = {hand: (np.array(d['t'].column(f'mano_{hand}_object_contact_positions')[0].as_py(), float).reshape(d['T'], -1, 3),
                      np.array(d['t'].column(f'mano_{hand}_object_contact_normals')[0].as_py(), float).reshape(d['T'], -1, 3))
               for hand in ('left', 'right')}
        hand_of = {'l': 'left', 'r': 'right'}
        covers = {}
        for hi, h in enumerate(holds):
            if h['object'] == o:
                for k in range(*h['frames']):
                    covers.setdefault(k, []).append(hi)
        for k in sorted(covers):
            if k >= len(rows) or not lifted[k]:
                continue
            Fw = R[k].inv().apply(acc[k] - GRAV)
            rr = [r for r in recs if r['k'] == k and r['object'] == o]
            row = {'ep': ep, 'object': o, 'k': int(k), 'holds': covers[k],
                   'max_registration_mm': max(holds[hi]['registration_residual_mm'] for hi in covers[k])}
            for v in SETS:
                Pv = [r['pts'][v] for r in rr if len(r['pts'][v])]
                Pm = voxel_merge(np.concatenate(Pv)) if Pv else np.zeros((0, 3))
                Nv = inward[kd.query(Pm)[1]] if len(Pm) else np.zeros((0, 3))
                row[v] = bool(feasible(Pm, Nv, Fw, com)[0])
                row[f'n_{v}'] = int(len(Pm))
            Pm_, Nm_ = [], []
            Tw = d['OR'][jr][k]
            for hi in covers[k]:
                hand = hand_of[holds[hi]['hand']]
                pid = d[f'pid_{hand}'][k]
                for s in np.nonzero(pid == jr + 1)[0]:
                    Pm_.append(Tw.inv().apply(mpc[hand][0][k][s] - d['OP'][k, jr]))
                    Nm_.append(Tw.inv().apply(mpc[hand][1][k][s]))
            row['mp'] = bool(feasible(np.array(Pm_), np.array(Nm_), Fw, lib_com)[0])
            row['n_mp'] = len(Pm_)
            lp.append(row)
    return holds, lp


def summarise(holds, lp):
    ok = [h for h in holds if h['registration_residual_mm'] <= 20]
    r2 = lambda x: round(float(x), 3)  # noqa: E731
    s = {'holds': len(holds), 'holds_registered': len(ok), 'lifted_frames': len(lp),
         'mp': {'feasibility': r2(np.mean([r['mp'] for r in lp])) if lp else None,
                'median_thumb_share': r2(np.median([h['mp_thumb_share'] for h in holds])) if holds else None}}
    for v in SETS:
        wn, wd = sum(h['within'][v][0] for h in ok), sum(h['within'][v][1] for h in ok)
        s[v] = {'feasibility': r2(np.mean([r[v] for r in lp])) if lp else None,
                'within10_registered': r2(wn / wd) if wd else None,
                'median_thumb_share': r2(np.median([h['thumb'][v] / h['hold_frames'] for h in holds])) if holds else None,
                'contacts_per_frame_p50': float(np.median([r[f'n_{v}'] for r in lp])) if lp else None}
    for p in PLACE:
        fr = sum(h['grasp'][p]['frames'] for h in ok)
        s[f'grasp_{p}'] = {k: r2(sum(h['grasp'][p][k] for h in ok) / fr) if fr else None
                           for k in ('opposition', 'penetration', 'plausible')}
        s[f'grasp_{p}']['frames'] = fr
        s[f'image_px_{p}_median_over_holds'] = (r2(np.median([h['image_px'][p] for h in holds if h['image_px'][p] is not None]))
                                               if any(h['image_px'][p] is not None for h in holds) else None)
    return s


def verdict(s):
    """Pre-registered verdicts (fit_prereg.md). H-fit: the articulated fit beats translation-only; H-prox: proximity
    contacts on the fitted hand beat our MediaPipe contacts on the physics."""
    if s['lifted_frames'] < 100 or s['holds_registered'] < 3:
        return {'H-fit': 'INVALID: fewer than 100 lifted frames or 3 registered holds', 'H-prox': 'INVALID'}
    a, t, mp = s['prox10_A'], s['prox10_T'], s['mp']
    fails = []
    if not a['feasibility'] - t['feasibility'] >= 0.05:
        fails.append('(a) physics: feasibility gain < 0.05')
    if not s['grasp_A']['plausible'] - s['grasp_T']['plausible'] >= 0.10:
        fails.append('(b) grasp: plausible gain < 0.10')
    if not s['image_px_A_median_over_holds'] <= s['image_px_T_median_over_holds'] + 2.0:
        fails.append('(c) image: error rose by more than 2 px')
    return {'H-fit': 'falsified: ' + '; '.join(fails) if fails else 'not falsified',
            'H-prox': 'not falsified' if a['feasibility'] > mp['feasibility'] else
            'falsified: feasibility(prox10_A) not above MediaPipe'}


def main():
    ap = argparse.ArgumentParser()
    for k in ('box', 'split', 'gt', 'meshes', 'out'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--cfg', default='{}')
    ap.add_argument('--eps', default='')
    a = ap.parse_args()
    box = Path(a.box)
    aux = np.load(box / 'mano_aux.npz')
    cfg = json.loads(a.cfg)
    spec = json.load(open(a.split))
    if a.eps:
        spec = {k: v for k, v in spec.items() if k in a.eps.split(',')}
    scans, lp_scans = {}, {}
    Hs, Ls = [], []
    for ep, sp in sorted(spec.items(), key=lambda x: int(x[0])):
        h, lp = episode(int(ep), sp, box, aux, a.gt, a.meshes, scans, lp_scans, cfg)
        Hs += h
        Ls += lp
        print(ep, 'holds', len(h), 'lifted', len(lp), [x.get('fit', {}).get('seconds') for x in h], flush=True)
    out = {'definitions': __doc__.split('Usage:')[0], 'cfg': cfg, 'summary': summarise(Hs, Ls), 'holds': Hs, 'per_frame': Ls}
    out['verdict'] = verdict(out['summary'])
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(out['summary'], indent=1))
    print(json.dumps(out['verdict'], indent=1))


if __name__ == '__main__':
    main()
