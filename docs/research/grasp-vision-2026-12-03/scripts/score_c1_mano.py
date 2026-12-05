"""Score C1 and C3 (README §6) from the box output of wilor_haco_t3.py. CPU only.

Definitions fixed on 2026-12-04, before any WiLoR / HACO output existed (work log, same day):
- Holds: hold_phases on our own references (perceived objects + MediaPipe hands) of public episodes 18, 24, 39; holds
  of >= 15 frames on the thin objects (mini_dust_pan, mini_sweeper, wooden_piece_1/2). 8 holds; the README's "14"
  also counted 6 holds of eval episodes 19 and 25, which P1 does not process (public scope; part (ii) needs mocap).
- Baseline: MediaPipe proximity thumb share per hold = approach-3 digit_shares.py (thumb tip / DP / MCP slots), 0.03-0.63.
- Frames: reference / stereo frame k <-> colour frame j = k + 1 (hands.npz a_offset).
- Hand match per frame: if our hand (the hold's side) is measured at k, the detection whose box holds the most of our
  21 MediaPipe image landmarks (>= 11); else the most confident detection with WiLoR's side = the hold's side; else
  none (no prediction: counts as no contact; the match rate is reported).
- Thumb region: MANO vertices whose dominant skinning joint is Thumb_2 or Thumb_3 (as T1: no metacarpal);
  "thumb+" adds Thumb_1 (secondary).
- C1(i) primary thumb share per hold: share of hold frames whose matched hand has >= 1 HACO contact vertex (demo mask:
  probability > 0.52, components < 20 vertices removed) in the thumb region. Falsified if median(HACO) - median(MP)
  over the 8 holds < 0.20. The median paired difference is reported too.
- Placement in cam_a:
  A (monocular): WiLoR vertices + t_A, t_A = (tx + x_n tz, ty + y_n tz, tz), tz = 2 f / (b s) with the real focal
    f = (fx + fy) / 2 of cam_a, (s, tx, ty) = pred_cam, b = crop size, (x_n, y_n) = the crop centre undistorted with
    K_a / D_a (WiLoR's cam_crop_to_full with the real camera).
  B (stereo wrist fix): t_B = per-axis median over the 21 joints of (our stereo-fitted joint - WiLoR joint), our
    joints moved world -> cam_a with world_T_cam[k] and T_rect_a; only where our hand is measured with depth at k,
    else t_A (the fallback share is reported).
- Fit to our tracked object ("ContactOpt-lite", README §4.1 step 3, translation only): our perceived object pose
  (world_T_cam[k] @ cam_T_obj[k], poses.npz) with the public scan as its mesh (2 mm samples); 10 iterations of
  delta += mean(nearest surface point - (v + delta)) over the HACO contact vertices, |delta| clipped to 30 mm; whole
  hand moved by delta. No penetration term (the scans are not watertight: T1).
- Mocap placement (scoring only): G = mocap world <- our world, a rigid fit (Kabsch, 300 scan samples per object) of
  our perceived object poses to mocap over the first 10 frames in which every object rests (mocap speed < 1 cm/s),
  else frame 0. Then cam_a -> mocap = G @ world_T_cam[k] @ T_rect_a. Registration residual of a hold = median over
  its frames of the mean sample distance between G-mapped perceived and mocap poses of the held object.
- C1(ii): share of HACO contact vertices (matched hands, hold frames, pooled) within 10 mm of the mocap-posed scan
  surface, primary = placement B + fit; holds with a registration residual > 20 mm are excluded and listed.
  Falsified if < 0.50. Reported for A / B, with and without the fit.
- C3 (A vs B, both with the fit): falsified if both the C1(ii) share and the geometry-confirmed thumb share change by
  < 0.05. Geometry-confirmed thumb share: as the primary share, but the frame counts only if >= 1 HACO thumb contact
  vertex lies within 10 mm of our perceived object surface after the fit.
- Diagnostic (no verdict): HACO contact rate on hands that our perception puts > 10 cm from every perceived object
  (all frames of the three episodes; a false-contact proxy).
Usage: python score_c1_mano.py --box DIR --inputs IN.json --gt T3_PUBLIC_ROOT --meshes MESH_ROOT --out OUT.json
  IN.json: {"18": {"ref": parquet, "hands": hands.npz, "poses": poses.npz}, ...}"""
import argparse
import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / 'docs' / 'research' / 'approaches-2026-10-25' / 'approach3-scripts'))
THIN = {'mini_dust_pan', 'mini_sweeper', 'wooden_piece_1', 'wooden_piece_2'}
MP_THUMB_SLOTS = [0, 5, 10]


def T_of(pose):  # x y z qw qx qy qz -> 4x4
    from scipy.spatial.transform import Rotation as Rot
    T = np.eye(4)
    T[:3, :3] = Rot.from_quat([pose[4], pose[5], pose[6], pose[3]]).as_matrix()
    T[:3, 3] = pose[:3]
    return T


def apply(T, X):
    return X @ T[:3, :3].T + T[:3, 3]


def kabsch(P, Q):  # rigid T with T P ~ Q
    mp, mq = P.mean(0), Q.mean(0)
    U, _, Vt = np.linalg.svd((P - mp).T @ (Q - mq))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, mq - R @ mp
    return T


class Scan:
    def __init__(self, path, spacing=0.002, nmax=1_000_000):
        m = trimesh.load(path, force='mesh')
        n = int(np.clip(m.area / spacing ** 2, 50_000, nmax))
        self.P = np.asarray(trimesh.sample.sample_surface(m, n, seed=0)[0])
        self.kd = cKDTree(self.P)
        self.few = self.P[np.random.default_rng(0).choice(len(self.P), 300, replace=False)]

    def dist(self, X):
        d, i = self.kd.query(X, workers=-1)
        return d, self.P[i]


def mano_regions(aux):
    names = [str(x) for x in aux['joint_names']]
    dj = aux['dominant_joint']
    thumb = np.isin(dj, [names.index('Thumb_2'), names.index('Thumb_3')])
    thumb_plus = thumb | (dj == names.index('Thumb_1'))
    return thumb, thumb_plus


def episode(ep, spec, box, aux, gt_root, mesh_root, scans, dump=None):
    from common import load_ref, hold_list  # approach-3 loaders (our references only)
    thumb, thumb_plus = mano_regions(aux)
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
            sp_ = Path(mesh_root) / n / f'{n}.glb'   # as pipeline/perc2.py scan_path: else the _visual scan
            scans[n] = Scan(sp_ if sp_.exists() else Path(mesh_root) / n / f'{n}_visual.glb')
    # ground truth (scoring only, after inference)
    t = pq.read_table(Path(gt_root) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet', columns=['observation.objects'])
    rows = t.column('observation.objects').to_pylist()
    GT = {n: np.stack([T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows]) for n in names}
    Tn = min(len(W_C), len(rows), int(H['T']))
    PW = {n: np.stack([W_C[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}
    # G: rest frames (mocap speed < 1 cm/s for every object) among the first frames
    sp = np.stack([np.r_[np.inf, np.linalg.norm(np.diff(GT[n][:Tn, :3, 3], axis=0), axis=1) * 20.25] for n in names], 1)
    rest = [k for k in range(1, Tn) if (sp[k] < 0.01).all()][:10] or [0]
    src = np.concatenate([apply(PW[n][k], scans[n].few) for k in rest for n in names])
    dst = np.concatenate([apply(GT[n][k], scans[n].few) for k in rest for n in names])
    G = kabsch(src, dst)
    reg = {n: np.array([np.linalg.norm(apply(G @ PW[n][k], scans[n].few) - apply(GT[n][k], scans[n].few), axis=1).mean()
                        for k in range(Tn)]) for n in names}
    fr = Z['frame']
    by_frame = {}
    for i, j in enumerate(fr):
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

    def place(i, k, side, variant):
        """WiLoR vertices of detection i in cam_a; variant 'A' or 'B'. Returns (V (778,3), used_B)."""
        s, tx, ty = (float(x) for x in Z['pred_cam'][i])
        b = float(Z['crop_size'][i])
        tz = 2 * f / (b * s + 1e-9)
        xn, yn = cv2.undistortPoints(Z['crop_center'][i].reshape(1, 1, 2).astype(np.float64), Ka, Da).reshape(2)
        tA = np.array([tx + xn * tz, ty + yn * tz, tz])
        V, J = Z['verts'][i].astype(float), Z['joints'][i].astype(float)
        sn = 'right' if side == 'r' else 'left'
        if variant == 'B' and H[f'measured_{sn}'][k] and H[f'depth_ok_{sn}'][k]:
            Ja = apply(np.linalg.inv(W_C[k] @ T_ra), H[f'joints_{sn}'][k].astype(float))
            return V + np.median(Ja - J, axis=0), True
        return V + tA, False

    out = {'episode': ep, 'G_rest_frames': rest, 'holds': []}
    D = {'hold': [], 'k': [], 'side': [], 'object': [], 'n': [], 'pts': []}   # fitted B contacts, for C2
    for ph in hold_list(spec['ref']):
        if ph['end'] - ph['start'] < 15 or ph['object'] not in THIN:
            continue
        side, obj, a0, a1 = ph['hand'][0], ph['object'], ph['start'], ph['end']
        on = d[f'pid_{ph["hand"]}'][a0:a1] == names.index(obj) + 1
        rec = {'hand': side, 'object': obj, 'frames': [int(a0), int(a1)],
               'mp_thumb_share': round(float(on[:, MP_THUMB_SLOTS].any(1).mean()), 3),
               'registration_residual_mm': round(float(1000 * np.median(reg[obj][a0:min(a1, Tn)])), 1)}
        n_f = a1 - a0
        cnt = {'matched': 0, 'thumb': 0, 'thumb_plus': 0, 'any_contact': 0, 'B_fallback': 0}
        geo_thumb = {'A': 0, 'B': 0}
        within = {(v, fit): [] for v in 'AB' for fit in (False, True)}
        for k in range(a0, min(a1, Tn)):
            i = match(k, side)
            if i is None:
                continue
            cnt['matched'] += 1
            m = mask[i]
            cnt['thumb'] += int((m & thumb).any())
            cnt['thumb_plus'] += int((m & thumb_plus).any())
            cnt['any_contact'] += int(m.any())
            if not m.any():
                continue
            to_obj = np.linalg.inv(PW[obj][k]) @ W_C[k] @ T_ra           # cam_a -> our perceived object frame
            to_gt = np.linalg.inv(GT[obj][k]) @ G @ W_C[k] @ T_ra         # cam_a -> mocap object frame (scoring)
            for v in 'AB':
                Va, usedB = place(i, k, side, v)
                if v == 'B' and not usedB:
                    cnt['B_fallback'] += 1
                Vo = apply(to_obj, Va)
                delta = np.zeros(3)
                for _ in range(10):
                    _, q = scans[obj].dist(Vo[m] + delta)
                    delta += (q - (Vo[m] + delta)).mean(0)
                    nd = np.linalg.norm(delta)
                    if nd > 0.03:
                        delta *= 0.03 / nd
                dfit, _ = scans[obj].dist(Vo[m & thumb] + delta) if (m & thumb).any() else (np.array([np.inf]), None)
                geo_thumb[v] += int((dfit <= 0.010).any())
                if v == 'B':
                    D['hold'].append(len(out['holds'])); D['k'].append(k); D['side'].append(side)
                    D['object'].append(obj); D['n'].append(int(m.sum())); D['pts'].append(Vo[m] + delta)
                Vg = apply(to_gt, Va)
                Vg_fit = apply(to_gt @ np.linalg.inv(to_obj), Vo + delta)   # fitted hand, back through cam_a
                within[v, False].append(scans[obj].dist(Vg[m])[0] <= 0.010)
                within[v, True].append(scans[obj].dist(Vg_fit[m])[0] <= 0.010)
        rec.update({'hold_frames': int(n_f), 'match_rate': round(cnt['matched'] / n_f, 3),
                    'haco_thumb_share': round(cnt['thumb'] / n_f, 3),
                    'haco_thumb_plus_share': round(cnt['thumb_plus'] / n_f, 3),
                    'haco_any_contact_share': round(cnt['any_contact'] / n_f, 3),
                    'geo_thumb_share': {v: round(geo_thumb[v] / n_f, 3) for v in 'AB'},
                    'B_fallback_frames': cnt['B_fallback'],
                    'within10': {f'{v}{"_fit" if fit else ""}': (round(float(np.concatenate(x).mean()), 3) if x else None)
                                 for (v, fit), x in within.items()}})
        rec['_within_raw'] = {f'{v}{"_fit" if fit else ""}': [int(np.concatenate(x).sum()) if x else 0,
                                                              int(np.concatenate(x).size) if x else 0]
                              for (v, fit), x in within.items()}
        out['holds'].append(rec)
    # diagnostic: HACO contact on hands our perception puts > 10 cm from every perceived object
    far = {'hands': 0, 'any': 0, 'thumb': 0}
    for k in range(Tn):
        for side in 'lr':
            sn = 'right' if side == 'r' else 'left'
            if not H[f'measured_{sn}'][k]:
                continue
            J = H[f'joints_{sn}'][k].astype(float)
            dmin = min(scans[n].dist(apply(np.linalg.inv(PW[n][k]), J))[0].min() for n in names)
            if dmin <= 0.10:
                continue
            i = match(k, side)
            if i is None:
                continue
            far['hands'] += 1
            far['any'] += int(mask[i].any())
            far['thumb'] += int((mask[i] & thumb).any())
    out['far_hands'] = far
    if dump is not None and D['n']:
        np.savez_compressed(Path(dump) / f'c1_contacts_ep{ep}.npz', hold=np.array(D['hold']), k=np.array(D['k']),
                            side=np.array(D['side']), object=np.array(D['object']), n=np.array(D['n']),
                            pts=np.concatenate(D['pts']).astype(np.float32))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--box', required=True)
    ap.add_argument('--inputs', required=True)
    ap.add_argument('--gt', required=True)
    ap.add_argument('--meshes', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--dump', help='directory for the fitted placement-B contacts in our object frame (C2 input)')
    a = ap.parse_args()
    box = Path(a.box)
    if a.dump:
        Path(a.dump).mkdir(parents=True, exist_ok=True)
    aux = np.load(box / 'mano_aux.npz')
    spec = json.load(open(a.inputs))
    scans, eps = {}, []
    for ep, sp in sorted(spec.items(), key=lambda x: int(x[0])):
        eps.append(episode(int(ep), sp, box, aux, a.gt, a.meshes, scans, a.dump))
        print(json.dumps({k: v for k, v in eps[-1].items() if k != 'holds'}), flush=True)
        for h in eps[-1]['holds']:
            print(' ', {k: v for k, v in h.items() if not k.startswith('_')}, flush=True)
    holds = [h for e in eps for h in e['holds']]
    mp = np.array([h['mp_thumb_share'] for h in holds])
    hc = np.array([h['haco_thumb_share'] for h in holds])
    ok = [h for h in holds if h['registration_residual_mm'] <= 20]

    def pooled(key, hs):
        s = sum(h['_within_raw'][key][0] for h in hs)
        n = sum(h['_within_raw'][key][1] for h in hs)
        return round(s / n, 3) if n else None
    w = {key: pooled(key, ok) for key in ('A', 'A_fit', 'B', 'B_fit')}
    gA = np.median([h['geo_thumb_share']['A'] for h in holds])
    gB = np.median([h['geo_thumb_share']['B'] for h in holds])
    c1i = float(np.median(hc) - np.median(mp))
    c1 = ('falsified (i): thumb share' if c1i < 0.20 else
          'INVALID (ii): no hold registered' if w['B_fit'] is None else
          'falsified (ii): contacts not on the surface' if w['B_fit'] < 0.50 else 'not falsified')
    c3 = ('falsified' if (w['A_fit'] is None or w['B_fit'] is None or abs(w['B_fit'] - w['A_fit']) < 0.05)
          and abs(gB - gA) < 0.05 else 'not falsified')
    far = {k: sum(e['far_hands'][k] for e in eps) for k in ('hands', 'any', 'thumb')}
    out = {'definitions': __doc__.split('Usage:')[0], 'episodes': eps,
           'summary': {'holds': len(holds), 'median_mp_thumb': round(float(np.median(mp)), 3),
                       'median_haco_thumb': round(float(np.median(hc)), 3), 'C1_i_median_difference': round(c1i, 3),
                       'C1_i_median_paired_difference': round(float(np.median(hc - mp)), 3),
                       'holds_registered': len(ok), 'holds_excluded_registration': [
                           f"ep{e['episode']} {h['hand']} {h['object']} {h['frames']} {h['registration_residual_mm']} mm"
                           for e in eps for h in e['holds'] if h['registration_residual_mm'] > 20],
                       'within10_pooled': w, 'median_geo_thumb_share': {'A': round(float(gA), 3), 'B': round(float(gB), 3)},
                       'far_hands_contact_rate': round(far['any'] / far['hands'], 3) if far['hands'] else None,
                       'far_hands_thumb_rate': round(far['thumb'] / far['hands'], 3) if far['hands'] else None,
                       'far_hands': far['hands'], 'C1': c1, 'C3': c3}}
    for e in out['episodes']:
        for h in e['holds']:
            h.pop('_within_raw', None)
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(out['summary'], indent=1))


if __name__ == '__main__':
    main()
