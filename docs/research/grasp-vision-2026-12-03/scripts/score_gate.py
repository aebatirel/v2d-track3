"""Step 1 of the redesign (owner go-ahead 2026-12-04): test H-gate. CPU only, no rental.

PRE-REGISTERED: written and committed on 2026-12-04 before this script ran on any episode. Nothing below may change
after the first run without a dated note in docs/work-log.md and in the results README.

H-gate (results/p1mano-20261204-gcpP1mano2-717e879/README.md): keeping only the HACO contact vertices that lie within
d mm of OUR tracked object surface after the fit puts the contacts on the true surface and makes the physics consistent
more often than the MediaPipe proximity contacts. Primary d = 10 mm ("gate10").

Split.
- TEST (verdict): public episodes 2, 12, 21, 27, 31. These are the public episodes, other than 18 / 24 / 39, that have
  our perceived references (MediaPipe stereo hands, our object poses, the reference parquet) in the HF store:
  2 (20261024-e3, perc2mck), 21 and 31 (20261024-e2, perc2mck), 12 and 27 (20261024-w2, perc2mc).
  The other 12 public episodes have no references, so the "other 17 episodes" named in the hypothesis are not
  available without new perception runs.
- DEV (reported, no verdict): episodes 18, 24, 39. H-gate was conceived after seeing them.
Holds: hold_list on our references, >= 15 frames, ANY object (C1 / C2 used thin objects only; the test split has few).

Per hold frame (inference side, no ground truth):
- hand match, placement B (stereo wrist fix, else A) and the translation fit to our tracked object are exactly as in
  score_c1_mano.py (the fit is driven by HACO's mask: probability > 0.52, small components removed). Frames whose
  HACO mask is empty keep placement B without a fit (C1 skipped them; here PROX still uses them).
- d_our(v): distance of each of the 778 fitted MANO vertices to our perceived scan surface (2 mm samples), in our
  object frame.
- Contact sets (MANO vertex masks):
    haco      HACO mask (as C1 / C2);
    gate10    haco AND d_our <= 10 mm          <- PRIMARY;
    prox10    d_our <= 10 mm, all 778 vertices: a control with no HACO labels (same fitted hand);
    MP        the reference's MediaPipe contact slots (as C2; thumb slots as C1).
  Exploratory (no verdict, reported as such): gate5 / gate15 / gate20, prox5 / prox15 / prox20;
    p03gate10, p07gate10 (HACO probability > 0.3 / > 0.7 instead of the mask, AND d_our <= 10 mm);
    rigid_gate10: after the translation fit, up to 10 rigid ICP steps (Kabsch of the HACO-mask vertices onto their
    nearest scan points); stop before the total rotation exceeds 20 degrees or the HACO centroid moves > 30 mm;
    then the HACO mask AND d_our <= 10 mm on that placement.

Metrics (ground truth read only here, after inference):
- (a) PHYSICS: LP feasibility on lifted frames, exactly score_c2_lp.py (object lifted >= 2 cm above its rest height in
  mocap; wrench from mocap motion; mu 1.0, 8-edge inscribed pyramid; contacts of every hand whose hold covers the
  frame, merged per 1 cm; force along the inward normal of the nearest scan sample; no contact -> infeasible).
  Pooled over the test split's lifted frames.
- (b) PLACEMENT: share of the set's vertices within 10 mm of the mocap-posed scan (registration G as C1), pooled over
  holds with a registration residual <= 20 mm. For gate10 this is partly true by construction (its vertices are
  within 10 mm of OUR surface), so (b) mostly measures our object tracking; it can still fail.
- (c) THUMB: per hold, the share of hold frames with >= 1 vertex of the set in the thumb region (as C1: Thumb_2 /
  Thumb_3 dominant skinning); MediaPipe: the C1 baseline (thumb slots on the held object). Median over test holds.
Verdict (test split, gate10): H-gate is NOT FALSIFIED only if all three hold:
  (a) feasibility(gate10) > feasibility(MP);
  (b) placement share(gate10) >= 0.50;
  (c) median thumb share(gate10) - median thumb share(MP) >= 0.20 (C1 (i)'s margin).
  Otherwise falsified, naming the failed parts. (b) with no registered hold: INVALID.
Reading rule for the control, fixed now: if prox10 is at least as good as gate10 on both (a) and (c), HACO's labels add
nothing measurable over the placed hand's geometry here.
Also reported: per hold, per object, contacts per frame (after merging), feasibility without holds whose registration
residual is > 20 mm, and every exploratory variant.
Usage: python score_gate.py --box WILOR_HACO_DIR --test TEST.json --dev DEV.json --gt T3_PUBLIC --meshes MESH_ROOT
       --out OUT.json
  TEST.json / DEV.json: {"2": {"ref": parquet, "hands": hands.npz, "poses": poses.npz}, ...}"""
import argparse
import json
import sys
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
from score_c1_mano import MP_THUMB_SLOTS, REPO, Scan, T_of, apply, kabsch, mano_regions  # noqa: E402
from score_c2_lp import FPS, feasible, voxel_merge  # noqa: E402
from score_c2_lp import G as GRAV  # noqa: E402

PRIMARY = 'gate10'
VARIANTS = ['haco', 'gate5', 'gate10', 'gate15', 'gate20', 'prox5', 'prox10', 'prox15', 'prox20', 'p03gate10',
            'p07gate10', 'rigid_gate10']


def rigid_fit(X, sel, scan, iters=10, max_rad=np.deg2rad(20), max_t=0.03):
    """Rigid T (object frame) moving X so that X[sel] approaches the scan; limits as in the docstring."""
    T = np.eye(4)
    c0 = X[sel].mean(0)
    for _ in range(iters):
        Y = apply(T, X[sel])
        _, q = scan.dist(Y)
        Tn = kabsch(Y, q) @ T
        if Rot.from_matrix(Tn[:3, :3]).magnitude() > max_rad or np.linalg.norm(apply(Tn, c0[None])[0] - c0) > max_t:
            break
        T = Tn
    return T


def episode(ep, spec, box, aux, gt_root, mesh_root, scans, lp_scans):
    from common import hold_list, load_ref  # approach-3 loaders (our references only)
    thumb, _ = mano_regions(aux)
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
            scans[n] = Scan(p)
            m = trimesh.load(p, force='mesh')
            S, fi = trimesh.sample.sample_surface(m, 200_000, seed=0)
            lp_scans[n] = (cKDTree(np.asarray(S)), -np.asarray(m.face_normals[fi]), np.asarray(m.centroid),
                           np.asarray(trimesh.load(REPO / 'meshes' / 'library_v3' / f'{n}.glb', force='mesh').centroid))
    # ground truth (scoring only, after inference)
    rows = pq.read_table(Path(gt_root) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    GT = {n: np.stack([T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows]) for n in names}
    Tn = min(len(W_C), len(rows), int(H['T']))
    PW = {n: np.stack([W_C[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}
    sp = np.stack([np.r_[np.inf, np.linalg.norm(np.diff(GT[n][:Tn, :3, 3], axis=0), axis=1) * 20.25] for n in names], 1)
    rest = [k for k in range(1, Tn) if (sp[k] < 0.01).all()][:10] or [0]
    G = kabsch(np.concatenate([apply(PW[n][k], scans[n].few) for k in rest for n in names]),
               np.concatenate([apply(GT[n][k], scans[n].few) for k in rest for n in names]))
    reg = {n: np.array([np.linalg.norm(apply(G @ PW[n][k], scans[n].few) - apply(GT[n][k], scans[n].few), axis=1).mean()
                        for k in range(Tn)]) for n in names}
    by_frame = {}
    for i, j in enumerate(Z['frame']):
        by_frame.setdefault(int(j), []).append(i)
    mask = Z['haco_mask'].astype(bool)
    prob = Z['haco_prob'].astype(np.float32)

    def match(k, side):   # as score_c1_mano.py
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

    def place_B(i, k, side):   # as score_c1_mano.py place(..., 'B')
        s, tx, ty = (float(x) for x in Z['pred_cam'][i])
        tz = 2 * f / (float(Z['crop_size'][i]) * s + 1e-9)
        xn, yn = cv2.undistortPoints(Z['crop_center'][i].reshape(1, 1, 2).astype(np.float64), Ka, Da).reshape(2)
        V, J = Z['verts'][i].astype(float), Z['joints'][i].astype(float)
        sn = 'right' if side == 'r' else 'left'
        if H[f'measured_{sn}'][k] and H[f'depth_ok_{sn}'][k]:
            Ja = apply(np.linalg.inv(W_C[k] @ T_ra), H[f'joints_{sn}'][k].astype(float))
            return V + np.median(Ja - J, axis=0), True
        return V + np.array([tx + xn * tz, ty + yn * tz, tz]), False

    holds, recs = [], []   # recs: per matched hold frame {hold, k, object, pts: {variant: (n,3) object frame}}
    for ph in hold_list(spec['ref']):
        if ph['end'] - ph['start'] < 15:
            continue
        side, obj, a0, a1 = ph['hand'][0], ph['object'], ph['start'], ph['end']
        on = d[f'pid_{ph["hand"]}'][a0:a1] == names.index(obj) + 1
        h = {'episode': ep, 'hand': side, 'object': obj, 'frames': [int(a0), int(a1)], 'hold_frames': int(a1 - a0),
             'registration_residual_mm': round(float(1000 * np.median(reg[obj][a0:min(a1, Tn)])), 1),
             'mp_thumb_share': round(float(on[:, MP_THUMB_SLOTS].any(1).mean()), 3),
             'matched': 0, 'B_fallback': 0, 'thumb': {v: 0 for v in VARIANTS}, 'within': {v: [0, 0] for v in VARIANTS},
             'n_vertices': {v: 0 for v in VARIANTS}}
        hid = len(holds)
        for k in range(a0, min(a1, Tn)):
            i = match(k, side)
            if i is None:
                continue
            h['matched'] += 1
            Va, usedB = place_B(i, k, side)
            h['B_fallback'] += int(not usedB)
            to_obj = np.linalg.inv(PW[obj][k]) @ W_C[k] @ T_ra          # cam_a -> our perceived object frame
            to_gt = np.linalg.inv(GT[obj][k]) @ G @ W_C[k] @ T_ra        # cam_a -> mocap object frame (scoring)
            Vo = apply(to_obj, Va)
            m = mask[i]
            delta = np.zeros(3)
            if m.any():
                for _ in range(10):
                    _, q = scans[obj].dist(Vo[m] + delta)
                    delta += (q - (Vo[m] + delta)).mean(0)
                    nd = np.linalg.norm(delta)
                    if nd > 0.03:
                        delta *= 0.03 / nd
            X = Vo + delta
            dour = scans[obj].dist(X)[0]
            sets = {'haco': (m, X)}
            for dd in (5, 10, 15, 20):
                sets[f'gate{dd}'] = (m & (dour <= dd / 1000), X)
                sets[f'prox{dd}'] = (dour <= dd / 1000, X)
            sets['p03gate10'] = ((prob[i] > 0.3) & (dour <= 0.010), X)
            sets['p07gate10'] = ((prob[i] > 0.7) & (dour <= 0.010), X)
            if m.sum() >= 3:
                XR = apply(rigid_fit(X, m, scans[obj]), X)
                sets['rigid_gate10'] = (m & (scans[obj].dist(XR)[0] <= 0.010), XR)
            else:
                sets['rigid_gate10'] = (m & (dour <= 0.010), X)
            to_gt_obj = to_gt @ np.linalg.inv(to_obj)                     # our object frame -> mocap object frame
            pts = {}
            for v, (sel, Y) in sets.items():
                h['thumb'][v] += int((sel & thumb).any())
                h['n_vertices'][v] += int(sel.sum())
                if sel.any():
                    w = scans[obj].dist(apply(to_gt_obj, Y[sel]))[0] <= 0.010
                    h['within'][v][0] += int(w.sum())
                    h['within'][v][1] += int(w.size)
                pts[v] = Y[sel]
            recs.append({'hold': hid, 'k': k, 'object': obj, 'pts': pts})
        holds.append(h)
    # (a) LP on lifted frames (score_c2_lp.py definitions)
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
            F = R[k].inv().apply(acc[k] - GRAV)
            rr = [r for r in recs if r['k'] == k and r['object'] == o]
            row = {'ep': ep, 'object': o, 'k': int(k), 'holds': covers[k],
                   'max_registration_mm': max(holds[hi]['registration_residual_mm'] for hi in covers[k])}
            for v in VARIANTS:
                Pv = [r['pts'][v] for r in rr if len(r['pts'][v])]
                Pm = voxel_merge(np.concatenate(Pv)) if Pv else np.zeros((0, 3))
                Nv = inward[kd.query(Pm)[1]] if len(Pm) else np.zeros((0, 3))
                row[v] = bool(feasible(Pm, Nv, F, com)[0])
                row[f'n_{v}'] = int(len(Pm))
            Pm_, Nm_ = [], []
            Tw = d['OR'][jr][k]
            for hi in covers[k]:
                hand = hand_of[holds[hi]['hand']]
                pid = d[f'pid_{hand}'][k]
                for s in np.nonzero(pid == jr + 1)[0]:
                    Pm_.append(Tw.inv().apply(mpc[hand][0][k][s] - d['OP'][k, jr]))
                    Nm_.append(Tw.inv().apply(mpc[hand][1][k][s]))
            row['mp'] = bool(feasible(np.array(Pm_), np.array(Nm_), F, lib_com)[0])
            row['n_mp'] = len(Pm_)
            lp.append(row)
    return holds, lp


def summarise(holds, lp):
    ok = [h for h in holds if h['registration_residual_mm'] <= 20]
    s = {'holds': len(holds), 'holds_registered': len(ok), 'lifted_frames': len(lp),
         'lifted_frames_registered': sum(r['max_registration_mm'] <= 20 for r in lp),
         'mp': {'feasibility': round(float(np.mean([r['mp'] for r in lp])), 3) if lp else None,
                'feasibility_registered': (round(float(np.mean([r['mp'] for r in lp if r['max_registration_mm'] <= 20])), 3)
                                           if any(r['max_registration_mm'] <= 20 for r in lp) else None),
                'median_thumb_share': round(float(np.median([h['mp_thumb_share'] for h in holds])), 3) if holds else None,
                'contacts_per_frame_p50': float(np.median([r['n_mp'] for r in lp])) if lp else None}}
    for v in VARIANTS:
        wn = sum(h['within'][v][0] for h in ok)
        wd = sum(h['within'][v][1] for h in ok)
        lr = [r for r in lp if r['max_registration_mm'] <= 20]
        s[v] = {'feasibility': round(float(np.mean([r[v] for r in lp])), 3) if lp else None,
                'feasibility_registered': round(float(np.mean([r[v] for r in lr])), 3) if lr else None,
                'within10_registered': round(wn / wd, 3) if wd else None,
                'median_thumb_share': (round(float(np.median([h['thumb'][v] / h['hold_frames'] for h in holds])), 3)
                                       if holds else None),
                'contacts_per_frame_p50': float(np.median([r[f'n_{v}'] for r in lp])) if lp else None}
    return s


def verdict(s):
    g, mp = s[PRIMARY], s['mp']
    if g['feasibility'] is None:
        return 'INVALID: no lifted frames'
    if g['within10_registered'] is None:
        return 'INVALID (b): no registered hold'
    fails = []
    if not g['feasibility'] > mp['feasibility']:
        fails.append('(a) physics: feasibility not above MediaPipe')
    if not g['within10_registered'] >= 0.50:
        fails.append('(b) placement < 0.50')
    if not g['median_thumb_share'] - mp['median_thumb_share'] >= 0.20:
        fails.append('(c) thumb margin < 0.20')
    return 'falsified: ' + '; '.join(fails) if fails else 'not falsified'


def main():
    ap = argparse.ArgumentParser()
    for k in ('box', 'test', 'dev', 'gt', 'meshes', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
    box = Path(a.box)
    aux = np.load(box / 'mano_aux.npz')
    scans, lp_scans, out = {}, {}, {'definitions': __doc__.split('Usage:')[0]}
    for split in ('test', 'dev'):
        spec = json.load(open(getattr(a, split)))
        H, L = [], []
        for ep, sp in sorted(spec.items(), key=lambda x: int(x[0])):
            h, lp = episode(int(ep), sp, box, aux, a.gt, a.meshes, scans, lp_scans)
            H += h
            L += lp
            print(split, ep, 'holds', len(h), 'lifted frames', len(lp), flush=True)
        s = summarise(H, L)
        control = (s['prox10']['feasibility'] >= s[PRIMARY]['feasibility'] and
                   s['prox10']['median_thumb_share'] >= s[PRIMARY]['median_thumb_share']) if L and H else None
        out[split] = {'summary': s, 'verdict_gate10' if split == 'test' else 'dev_reading_gate10': verdict(s),
                      'control_prox10_at_least_as_good': control,
                      'holds': [{**h, 'thumb_share': {v: round(h['thumb'][v] / h['hold_frames'], 3) for v in VARIANTS},
                                 'within10': {v: (round(h['within'][v][0] / h['within'][v][1], 3) if h['within'][v][1]
                                                  else None) for v in VARIANTS}} for h in H],
                      'per_frame': L}
        print(split, json.dumps({k: v for k, v in out[split].items() if k not in ('holds', 'per_frame')}, indent=1),
              flush=True)
    json.dump(out, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
