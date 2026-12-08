"""Step 1 of the tracking / physics ideas (owner go-ahead 2026-12-04 ~21:55 UTC): an object-centric PRESSURE MAP from the
fitted hand, and the HAND-GAP detector of wrong object tracks. CPU only. Pre-registration: ../step1_prereg.md.

Owner's aim: "know where to put pressure on the object ... with or without lock or with any embodiment ... so that I can
replicate the movement as close as possible".

INFERENCE SIDE (no ground truth; our own mesh, our own track, our own reference):
- Hand match and placement B exactly as score_fit.py (WiLoR hand, stereo wrist offset, else WiLoR's monocular placement).
- OUR surface = our library_v2 mesh (the tracking template), in our object frame. (The frozen fit of fit_prereg.md used
  the public scan there instead; --scan_fit reruns that variant for comparison.)
- T = B plus the translation fit (HACO mask, <= 30 mm) onto OUR surface; A = hand_fit.fit_hold from T with the frozen
  setting {"w2d": 4, "tcap_mm": 30}, object terms on OUR surface.
- F0 = hand_fit.fit_hold from B with the frozen setting plus wcon = wpen = wtemp = 0: a hand fitted to the image, our
  stereo joints and the prior only (no object term).
- Contacts: A's vertices within 10 mm of OUR surface, labelled by hand side and part (thumb, index, middle, ring, pinky:
  MANO dominant joints of that finger; palm: the wrist joint), merged per 1 cm within each label. Normal: our mesh's
  inward normal at the nearest surface sample. All holds covering the frame on that object contribute.
- Required wrench per unit mass from OUR reference trajectory (object_body_position / wxyz of the reference parquet,
  z-up table world; Savitzky-Golay window 9, order 2, 20.25 fps; g = -9.81 z). Torque about the centre of mass is 0
  (inertial torque neglected, as score_c2_lp.py). Centre of mass = area-weighted centroid of our mesh.
- Lifted (ours) = reference height >= median of its first 10 frames + 2 cm.
- Per lifted frame:
    feasible      at mu = 1 (8-edge inscribed pyramid, score_c2_lp.edges);
    mu_min        smallest mu in [0.05, 4] at which the frame is feasible (bisection, 12 steps; 0.05 = "any");
    Fmin_mu1      minimum total normal force per unit mass at mu = 1 (N/kg) = grip force needed per kg of object;
    Fmin_mu05     the same at mu = 0.5;
    share[label]  that minimum's split over (hand, part) labels;
    essential     labels whose removal makes the frame infeasible at mu = 1 (frame feasible with all contacts).
- GC2 (2026-12-07, stepGC2_prereg.md): --pull_region {all, none, tips, obman} limits fit A's contact pull to those MANO
  vertices (default all = the frozen fit); --pull_by_hold JSON sets it per hold; --fit_report adds fit_quality_A per
  hold (2-D px and 3-D mm joint error, depth inside OUR surface). Default runs are unchanged.
- Per hold: hand_gap_mm = median over matched frames of the smallest |signed distance| of F0's 778 vertices to OUR
  surface (object frame).

DIAGNOSTIC SIDE [D] (ground truth, read after inference, for checking only):
- Per object, alignment W (mocap world <- our world) and body offset X by alternating Kabsch over all frames
  (traj_decomp.py). Path error = ADD-S after W and X (median over frames). An object counts as TRACKED if its path error
  is <= 20 mm.
- The same contacts carried into the true object's frame at each frame (GT_k^-1 W PW_k), normals of the public scan at
  the nearest sample, wrench from mocap (as score_c2_lp.py), scan centroid: feasible_D, Fmin_mu1_D, share_D.
- Contacts within 10 mm of the true (mocap-posed scan) surface.

--anchor (N3, stepN3_prereg.md, 2026-12-05; DEFAULT ON since the owner's 13:11 UTC go-ahead after the N3 result,
results/anchor-20261205/; runs before that commit used it off, so reproduce them with --no-anchor): a matched hold frame placed monocularly (no MediaPipe hand
with stereo depth) slides along its camera ray: depth o_z' = 0.15 ... 1.20 m in 2 mm steps (o' = o * o_z'/o_z); the
first depth from the camera where the smallest signed distance of the 778 vertices to OUR surface (held object's frame)
is within [-5, +2] mm replaces WiLoR's monocular depth; none -> unchanged. Inference only. Per-frame rows record
'mono' (any contributing hand placed monocularly) and holds record the anchored frames.

Usage: python pressure_map.py --box WILOR_HACO_DIR --split SPLIT.json --gt T3_PUBLIC --scans SCAN_ROOT
       --lib MESH_LIBRARY_DIR --out OUT.json [--dump DIR] [--scan_fit] [--anchor] [--eps 18,39]
--dump writes per-frame contact points (MANO-derived: never to git or chat) as npz files.
--type_prior JSON (GC8, 2026-12-08, stepGC8_prereg.md): per hold, a grasp-type finger prior (bend-angle mean and
spread of the hold's image-type cell, from HOGraspNet hands) added to fit A (hand_fit cfg 'tprior').
--start_dump DIR (GC7, 2026-12-08): as --hand_dump, but the hand fit A starts from (T: placement B + translation fit),
before the articulated fit. GC10 adds per frame the HACO mask ('haco'), the placement vertices ('placed'), B's signed
distances ('sdB') and the translation ('delta').
--place_mask {haco, tips} (GC10, 2026-12-08, stepGC10_prereg.md): the translation fit T moves the HACO mask (default,
frozen) or only its distal-segment vertices onto OUR surface; a frame with no such vertex keeps placement B.
--hand_dump DIR (GC, grasp classification, 2026-12-07): per hold, the fitted hand A of every matched frame (778 vertices and 21 joints in OUR
object frame, and each vertex's signed distance to OUR surface) as hand_ep{ep}_{object}_{side}_{start}.npz, for the
grasp-type classifier (scripts/gc_classify.py). MANO-derived: scratch only. Changes no other output.
--gt none (F6c, 2026-12-06): eval episodes; the diagnostic side is skipped and no parquet's object poses are read."""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.optimize import linprog
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hand_fit import ScanN, fit_hold, undistort  # noqa: E402
from score_c1_mano import T_of, apply, kabsch  # noqa: E402
from score_c2_lp import FPS, edges, voxel_merge  # noqa: E402
from score_c2_lp import G as GRAV  # noqa: E402

FROZEN = {'w2d': 4.0, 'tcap_mm': 30}
FREE = {**FROZEN, 'wcon': 0.0, 'wpen': 0.0, 'wtemp': 0.0}
PARTS = ['palm', 'thumb', 'index', 'middle', 'ring', 'pinky']


def pull_mask(aux, region):
    """GC2 (stepGC2_prereg.md): MANO vertices the fit's contact pull may act on. all -> None (every vertex, the frozen
    fit); none -> no vertex; tips -> the distal segments of the thumb and fingers (dominant joint *_3); obman -> tips plus
    the palm (dominant joint wrist or thumb_1), after ObMan's fingertip + palm attraction regions."""
    if region == 'all':
        return None
    names = [str(x).lower() for x in aux['joint_names']]
    dj = [names[j] for j in aux['dominant_joint']]
    tips = np.array([n.endswith('_3') for n in dj]); palm = np.array([n in ('wrist', 'thumb_1') for n in dj])
    return {'none': np.zeros(len(dj), bool), 'tips': tips, 'obman': tips | palm}[region]


def fit_quality(V, J, kw, S):
    """GC2: per hold, how well fit A matches its inputs: 2-D joint error (px, frames with MediaPipe), 3-D joint error vs
    our stereo joints (mm, frames with depth), and depth inside OUR surface (5th percentile of vertex signed distance,
    mm, median over frames; share of vertices deeper than 2 mm)."""
    R, t = kw['to_cam'][:, :3, :3], kw['to_cam'][:, :3, 3]
    Jc = np.einsum('fij,fkj->fki', R, J) + t[:, None]
    pr = Jc[..., :2] / np.clip(Jc[..., 2:], 1e-3, None)
    e2 = kw['f_px'] * np.linalg.norm(pr - kw['uvn'], axis=-1)[kw['m2d']]
    e3 = 1000 * np.linalg.norm(J - kw['J3d'], axis=-1)[kw['m3d']]
    sd = np.stack([S.signed(v)[0] for v in V])
    return dict(px_med=round(float(np.median(e2)), 2) if e2.size else None,
                px_p90=round(float(np.percentile(e2, 90)), 2) if e2.size else None,
                j3d_mm_med=round(float(np.median(e3)), 1) if e3.size else None,
                sd_p5_mm=round(1000 * float(np.median(np.percentile(sd, 5, axis=1))), 2),
                deep2mm_share=round(float((sd < -0.002).mean()), 4))


def part_of(aux):
    names = [str(x) for x in aux['joint_names']]
    lab = np.empty(len(aux['dominant_joint']), dtype=object)
    for v, j in enumerate(aux['dominant_joint']):
        n = names[j].lower()
        lab[v] = 'palm' if n == 'wrist' else n.split('_')[0]
    return lab


def lp(P, N, F, c, mu):
    """min sum of normal forces s.t. sum f_i = F, sum (p_i - c) x f_i = 0, f_i in the mu-pyramid.
    Returns (feasible, total normal force or nan, per-contact normal force or None)."""
    if not len(P):
        return False, float('nan'), None
    cols = []
    for p, n in zip(P, N):
        for e in edges(n, mu=mu):
            cols.append(np.r_[e, np.cross(p - c, e)])
    A = np.array(cols).T
    r = linprog(np.ones(A.shape[1]), A_eq=A, b_eq=np.r_[F, 0, 0, 0], bounds=[(0, None)] * A.shape[1], method='highs')
    if r.status != 0:
        return False, float('nan'), None
    return True, float(r.fun), r.x.reshape(len(P), -1).sum(1)


def mu_min(P, N, F, c, lo=0.05, hi=4.0, steps=12):
    if not lp(P, N, F, c, hi)[0]:
        return float('nan')
    if lp(P, N, F, c, lo)[0]:
        return lo
    for _ in range(steps):
        m = 0.5 * (lo + hi)
        lo, hi = (lo, m) if lp(P, N, F, c, m)[0] else (m, hi)
    return hi


def frame_physics(C, F, c):
    """C: list of (label, points (n,3), inward normals (n,3)) merged per label. Inference or [D] side alike."""
    P = np.concatenate([x[1] for x in C]) if C else np.zeros((0, 3))
    N = np.concatenate([x[2] for x in C]) if C else np.zeros((0, 3))
    lab = sum([[x[0]] * len(x[1]) for x in C], [])
    ok, fmin, fn = lp(P, N, F, c, 1.0)
    out = {'n': int(len(P)), 'feasible': bool(ok), 'Fmin_mu1': fmin, 'Fmin_mu05': lp(P, N, F, c, 0.5)[1],
           'mu_min': mu_min(P, N, F, c), 'share': {}, 'essential': []}
    if ok and fmin > 0:
        for L in sorted(set(lab)):
            s = np.array([x == L for x in lab])
            out['share'][L] = round(float(fn[s].sum() / fmin), 4)
            if not lp(P[~s], N[~s], F, c, 1.0)[0]:
                out['essential'].append(L)
    return out


def merge(points_by_label, surf):
    C = []
    for L, X in sorted(points_by_label.items()):
        X = np.concatenate(X)
        if not len(X):
            continue
        Pm = voxel_merge(X)
        C.append((L, Pm, -surf.signed(Pm)[2]))
    return C


def align_WX(PW, GT, pts, iters=30):
    Tn = len(PW)
    X = np.eye(4)
    for _ in range(iters):
        W = kabsch(np.concatenate([apply(PW[k] @ X, pts) for k in range(Tn)]), np.concatenate([apply(GT[k], pts) for k in range(Tn)]))
        X = kabsch(np.concatenate([pts] * Tn), np.concatenate([apply(np.linalg.inv(W @ PW[k]) @ GT[k], pts) for k in range(Tn)]))
    e = np.array([cKDTree(apply(GT[k], pts)).query(apply(W @ PW[k] @ X, pts))[0].mean() for k in range(Tn)])
    return W, X, float(np.median(e))


def episode(ep, spec, box, aux, gt_root, scan_root, lib, surf, scan_s, args, dump):
    from common import hold_list, load_ref
    part = part_of(aux)
    Wl = aux['lbs_weights'].astype(float)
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
        if n not in surf:
            surf[n] = ScanN(Path(lib) / f'{n}.glb')
            m = trimesh.load(Path(lib) / f'{n}.glb', force='mesh')
            surf[n].com = (m.triangles_center * m.area_faces[:, None]).sum(0) / m.area
            sp_ = Path(scan_root) / n / f'{n}.glb'
            sp_ = sp_ if sp_.exists() else Path(scan_root) / n / f'{n}_visual.glb'
            scan_s[n] = ScanN(sp_)
            ms = trimesh.load(sp_, force='mesh')
            scan_s[n].com = np.asarray(ms.centroid)
    Tn = min(len(W_C), int(H['T']), d['T'])
    PW = {n: np.stack([W_C[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}
    by_frame = {}
    for i, j in enumerate(Z['frame']):
        by_frame.setdefault(int(j), []).append(i)
    mask = Z['haco_mask'].astype(bool)
    place_v = pull_mask(aux, 'tips') if getattr(args, 'place_mask', 'haco') == 'tips' else None   # GC10 (stepGC10_prereg.md)

    def match(k, side):   # as score_fit.py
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

    def place_B(i, k, side):   # as score_fit.py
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
        if getattr(args, 'anchor', False):
            return V, J, o
        return V + o, J + o, False

    ZS = np.arange(0.15, 1.2001, 0.002)

    def anchor(V, J, o, to_obj, S):
        """N3: first contact depth along the camera ray (see the module docstring). Returns V', J', depth or None."""
        lam = ZS / o[2]
        X = (V[None] + lam[:, None, None] * o[None, None]).reshape(-1, 3)
        g = S.signed(apply(to_obj, X))[0].reshape(len(ZS), -1).min(1)
        ok = np.flatnonzero((g >= -0.005) & (g <= 0.002))
        if not len(ok):
            return V + o, J + o, None
        oo = lam[ok[0]] * o
        return V + oo, J + oo, float(ZS[ok[0]])

    def tfit(Vo, Jo, m, S):
        delta = np.zeros(3)
        if m.any():
            for _ in range(10):
                _, q, _ = S.signed(Vo[m] + delta)
                delta += (q - (Vo[m] + delta)).mean(0)
                nd = np.linalg.norm(delta)
                if nd > 0.03:
                    delta *= 0.03 / nd
        return Vo + delta, Jo + delta

    placements = ['A'] + (['A_scan'] if args.scan_fit else [])
    holds, contacts, monos = [], {}, {}   # contacts[(obj, k)][placement] -> {label: [points]}; monos: N3 flag
    for ph in hold_list(spec['ref']):
        if ph['end'] - ph['start'] < 15:
            continue
        side, obj, a0, a1 = ph['hand'][0], ph['object'], ph['start'], ph['end']
        sn = 'right' if side == 'r' else 'left'
        h = {'episode': ep, 'hand': side, 'object': obj, 'frames': [int(a0), int(a1)], 'hold_frames': int(a1 - a0)}
        Fr = []
        for k in range(a0, min(a1, Tn)):
            i = match(k, side)
            if i is None:
                continue
            Va, Ja, usedB = place_B(i, k, side)
            to_obj = np.linalg.inv(PW[obj][k]) @ W_C[k] @ T_ra
            mono = usedB is not True
            if mono and getattr(args, 'anchor', False):
                Va, Ja, z = anchor(Va, Ja, usedB, to_obj, surf[obj])
                h.setdefault('anchored', []).append([int(k), None if z is None else round(z, 3)])
            Vo, Jo = apply(to_obj, Va), apply(to_obj, Ja)
            meas = bool(H[f'measured_{sn}'][k])
            x = {'k': k, 'to_obj': to_obj, 'B': (Vo, Jo), 'meas': meas, 'mono': mono,
                 'uvn': undistort(H[f'uv_a_{sn}'][k], Ka, Da) if meas else np.zeros((21, 2)),
                 'J3': apply(to_obj @ np.linalg.inv(W_C[k] @ T_ra), H[f'joints_{sn}'][k].astype(float)),
                 'm3': meas and bool(H[f'depth_ok_{sn}'][k]), 'm': mask[i]}
            x['mp'] = mask[i] if place_v is None else mask[i] & place_v   # GC10: placement vertices (default = HACO mask)
            x['T'] = tfit(Vo, Jo, x['mp'], surf[obj])
            if args.scan_fit:
                x['T_scan'] = tfit(Vo, Jo, mask[i], scan_s[obj])
            Fr.append(x)
        h['matched'] = len(Fr)
        if Fr:
            ks = np.array([x['k'] for x in Fr])
            kw = dict(W=Wl, to_cam=np.stack([np.linalg.inv(x['to_obj']) for x in Fr]),
                          uvn=np.stack([x['uvn'] for x in Fr]), m2d=np.array([x['meas'] for x in Fr]), f_px=f,
                          J3d=np.stack([x['J3'] for x in Fr]), m3d=np.array([x['m3'] for x in Fr]),
                          consec=np.r_[False, np.diff(ks) == 1])
            if getattr(args, 'start_dump', ''):   # GC7 (stepGC7_prereg.md): the hand fit A starts from (T = B + translation)
                sdd = Path(args.start_dump); sdd.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(sdd / f'hand_ep{ep}_{obj}_{side}_{a0}.npz', k=ks, frames=np.array([a0, a1]),
                                    V=np.stack([x['T'][0] for x in Fr]).astype(np.float32),
                                    J=np.stack([x['T'][1] for x in Fr]).astype(np.float32),
                                    sd=np.stack([surf[obj].signed(x['T'][0])[0] for x in Fr]).astype(np.float32),
                                    mono=np.array([x['mono'] for x in Fr]),
                                    haco=np.stack([x['m'] for x in Fr]), placed=np.stack([x['mp'] for x in Fr]),   # GC10
                                    sdB=np.stack([surf[obj].signed(x['B'][0])[0] for x in Fr]).astype(np.float32),
                                    delta=np.stack([x['T'][0][0] - x['B'][0][0] for x in Fr]).astype(np.float32))
            t0 = time.time()
            region = getattr(args, 'pull_by', {}).get(f'{ep}:{side}:{obj}:{a0}', getattr(args, 'pull_region', 'all'))
            cfgA = FROZEN if region == 'all' else {**FROZEN, 'pull_verts': pull_mask(aux, region)}
            if region != 'all':
                h['pull_region'] = region
            tpc = getattr(args, 'tprior', {}).get('holds', {}).get(f'{ep}:{side}:{obj}:{a0}')
            if tpc is not None:   # GC8: grasp-type finger prior for fit A (cell from the image type)
                cc = args.tprior['cells'][str(tpc)]
                cfgA = {**cfgA, 'tprior': (cc['mu'], cc['sig'])}
                h['type_prior_cell'] = tpc
            fits = {'A': (np.stack([x['T'][0] for x in Fr]), np.stack([x['T'][1] for x in Fr]), surf[obj], cfgA),
                    'F0': (np.stack([x['B'][0] for x in Fr]), np.stack([x['B'][1] for x in Fr]), surf[obj], FREE)}
            if args.scan_fit:
                fits['A_scan'] = (np.stack([x['T_scan'][0] for x in Fr]), np.stack([x['T_scan'][1] for x in Fr]),
                                  scan_s[obj], FROZEN)
            for nm, (V0, J0, S, cfg) in fits.items():
                VA, JA, _ = fit_hold(V0, J0, kw['W'], S, kw['to_cam'], kw['uvn'], kw['m2d'], kw['f_px'], kw['J3d'],
                                     kw['m3d'], kw['consec'], cfg)
                for x, va, ja in zip(Fr, VA, JA):
                    x[nm] = va
                    x[nm + '_J'] = ja
            h['fit_seconds'] = round(time.time() - t0, 1)
            if getattr(args, 'fit_report', False):
                h['fit_quality_A'] = fit_quality(np.stack([x['A'] for x in Fr]), np.stack([x['A_J'] for x in Fr]), kw, surf[obj])
            if getattr(args, 'hand_dump', ''):
                hd = Path(args.hand_dump); hd.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(hd / f'hand_ep{ep}_{obj}_{side}_{a0}.npz', k=ks, frames=np.array([a0, a1]),
                                    V=np.stack([x['A'] for x in Fr]).astype(np.float32),
                                    J=np.stack([x['A_J'] for x in Fr]).astype(np.float32),
                                    sd=np.stack([surf[obj].signed(x['A'])[0] for x in Fr]).astype(np.float32),
                                    mono=np.array([x['mono'] for x in Fr]))
            gap = [float(np.abs(surf[obj].signed(x['F0'])[0]).min()) for x in Fr]
            h['hand_gap_mm'] = round(1000 * float(np.median(gap)), 1)
            # amendment 2026-12-04 ~22:20 (step1_prereg.md): penetration-aware gap = |smallest signed distance|
            # (outside gap if no vertex is inside, penetration depth otherwise), and a synthetic positive control:
            # the same with our object displaced by 20 / 50 mm along +-x, +-y, +-z (object frame).
            gp = lambda dlt: float(np.median([abs(float(surf[obj].signed(x['F0'] - dlt)[0].min())) for x in Fr]))
            h['hand_gap_pen_mm'] = round(1000 * gp(np.zeros(3)), 1)
            h['hand_gap_pen_displaced_mm'] = {str(m): [round(1000 * gp(m / 1000 * e), 1) for e in np.r_[np.eye(3), -np.eye(3)]]
                                              for m in (20, 50)}
            for x in Fr:
                monos[(obj, x['k'])] = monos.get((obj, x['k']), False) or x['mono']
                for p in placements:
                    S = surf[obj] if p == 'A' else scan_s[obj]
                    sel = np.abs(S.signed(x[p])[0]) <= 0.010
                    c = contacts.setdefault((obj, x['k']), {}).setdefault(p, {})
                    for L in PARTS:
                        s = sel & (part == L)
                        if s.any():
                            c.setdefault(f'{side}_{L}', []).append(x[p][s])
        holds.append(h)

    # ---------------- inference-side physics (our reference trajectory, our mesh) ----------------
    rows_out = []
    for o in sorted({h['object'] for h in holds}):
        jr = names.index(o)
        OP = d['OP'][:, jr]
        acc = savgol_filter(OP, 9, 2, deriv=2, axis=0) * FPS ** 2
        lifted = OP[:, 2] >= np.median(OP[:10, 2]) + 0.02
        for (oo, k), cp in sorted(contacts.items()):
            if oo != o or k >= len(OP):
                continue
            r = {'ep': ep, 'object': o, 'k': int(k), 'lifted': bool(lifted[k]), 'mono': bool(monos.get((o, k), False))}
            if not lifted[k]:
                rows_out.append(r)
                continue
            Fb = d['OR'][jr][k].inv().apply(acc[k] - GRAV)
            for p in placements:
                S = surf[o] if p == 'A' else scan_s[o]
                C = merge(cp.get(p, {}), S)
                r[p] = frame_physics(C, Fb, surf[o].com if p == 'A' else scan_s[o].com)
                if dump is not None and p == 'A':
                    np.savez_compressed(dump / f'ep{ep}_{o}_{k}.npz', **{L: Pm for L, Pm, _ in C},
                                        **{L + '_n': Nm for L, _, Nm in C})
            rows_out.append(r)

    if str(gt_root) == 'none':   # F6c (2026-12-06): eval episodes; no ground truth exists or is read, no diagnostic side
        for h in holds:
            h['path_error_mm'] = h['tracked'] = None
        return holds, rows_out
    # ---------------- diagnostic side [D]: ground truth, after inference ----------------
    rows = pq.read_table(Path(gt_root) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    Tg = min(Tn, len(rows))
    path, follow = {}, {}
    alias = getattr(args, 'alias', {})   # diagnostic only: our track named o is compared with the true object g
    for o in sorted({h['object'] for h in holds}):
        g = alias.get((ep, o), o)
        GT = np.stack([T_of(np.array([x for x in r if x['name'] == g][0]['pose'], float)) for r in rows[:Tg]])
        pts = scan_s[g].P[np.random.default_rng(0).choice(len(scan_s[g].P), 300, replace=False)]
        W, X, e = align_WX(PW[o][:Tg], GT, pts)
        path[o] = round(1000 * e, 1)
        # amendment (step1_prereg.md): does our track of o follow ANOTHER object of the episode (identity swap)?
        follow[o] = {}
        for b in sorted({x['name'] for x in rows[0]} - {g}):
            if b not in scan_s:
                continue
            GTb = np.stack([T_of(np.array([x for x in r if x['name'] == b][0]['pose'], float)) for r in rows[:Tg]])
            ptsb = scan_s[b].P[np.random.default_rng(0).choice(len(scan_s[b].P), 300, replace=False)]
            follow[o][b] = round(1000 * align_WX(PW[o][:Tg], GTb, ptsb)[2], 1)
        j = [x['name'] for x in rows[0]].index(g)
        Xo = np.array([r[j]['pose'][:3] for r in rows], float)
        R = Rot.from_quat(np.array([r[j]['pose'][3:7] for r in rows], float)[:, [1, 2, 3, 0]])
        acc = savgol_filter(Xo, 9, 2, deriv=2, axis=0) * FPS ** 2
        liftD = Xo[:, 2] >= np.median(Xo[:10, 2]) + 0.02
        for r in rows_out:
            if r['object'] != o or r['k'] >= Tg:
                continue
            k = r['k']
            r['lifted_D'] = bool(liftD[k])
            M = np.linalg.inv(GT[k]) @ W @ PW[o][k]       # our object frame -> true object frame
            cp = contacts[(o, k)].get('A', {})
            CD = []
            for L, Xs in sorted(cp.items()):
                Pm = apply(M, voxel_merge(np.concatenate(Xs)))
                CD.append((L, Pm, -scan_s[g].signed(Pm)[2]))
            allp = np.concatenate([x[1] for x in CD]) if CD else np.zeros((0, 3))
            r['within10_true'] = round(float((np.abs(scan_s[g].signed(allp)[0]) <= 0.010).mean()), 3) if len(allp) else None
            if liftD[k]:
                r['A_D'] = frame_physics(CD, R[k].inv().apply(acc[k] - GRAV), scan_s[g].com)
    for h in holds:
        if (ep, h['object']) in alias:
            h['gt_name'] = alias[(ep, h['object'])]
        h['path_error_mm'] = path.get(h['object'])
        h['tracked'] = h['path_error_mm'] is not None and h['path_error_mm'] <= 20
        fo = follow.get(h['object'], {})
        h['path_error_other_mm'] = fo
        h['swapped'] = (not h['tracked']) and any(v <= 20 for v in fo.values())
        h['misplaced'] = (not h['tracked']) and not h['swapped']
    return holds, rows_out


def summarise(holds, rows):
    tracked = {(h['episode'], h['object']) for h in holds if h['tracked']}
    s = {'holds': len(holds), 'holds_tracked': sum(h['tracked'] for h in holds)}
    # H-hd
    lab = [not h['tracked'] for h in holds if 'hand_gap_mm' in h]
    gap = [h['hand_gap_mm'] for h in holds if 'hand_gap_mm' in h]
    if 0 < sum(lab) < len(lab):
        pos = [g for g, y in zip(gap, lab) if y]
        neg = [g for g, y in zip(gap, lab) if not y]
        s['H-hd'] = {'auroc': round(float(np.mean([(p > n) + 0.5 * (p == n) for p in pos for n in neg])), 3),
                     'gap_failed_mm': sorted(pos), 'gap_tracked_mm_median': float(np.median(neg)),
                     'gap_tracked_mm_max': float(np.max(neg))}
    # amendment (step1_prereg.md): H-hd-b, swap-aware label (misplaced = follows no object of the episode within
    # 20 mm), penetration-aware gap; and the 2 x 2 cross of labels and gaps, descriptive
    def auroc(lab, sc):
        pos = [g for g, y in zip(sc, lab) if y]
        neg = [g for g, y in zip(sc, lab) if not y]
        return round(float(np.mean([(p > n) + 0.5 * (p == n) for p in pos for n in neg])), 3) if pos and neg else None
    Hh = [h for h in holds if 'hand_gap_pen_mm' in h and 'misplaced' in h]
    if Hh:
        lb = [h['misplaced'] for h in Hh]
        s['H-hd-b'] = {'misplaced_holds': int(sum(lb)), 'swapped_holds': int(sum(h['swapped'] for h in Hh)),
                       'tracked_holds': int(sum(h['tracked'] for h in Hh)),
                       'auroc': auroc([y for y, h in zip(lb, Hh) if not h['swapped']],
                                      [h['hand_gap_pen_mm'] for h in Hh if not h['swapped']]),
                       'gap_pen_misplaced_mm': sorted(h['hand_gap_pen_mm'] for h in Hh if h['misplaced']),
                       'gap_pen_swapped_mm': sorted(h['hand_gap_pen_mm'] for h in Hh if h['swapped']),
                       'gap_pen_tracked_mm': sorted(h['hand_gap_pen_mm'] for h in Hh if h['tracked']),
                       'cross_auroc': {'orig_gap_vs_misplaced': auroc([y for y, h in zip(lb, Hh) if not h['swapped']],
                                                                      [h['hand_gap_mm'] for h in Hh if not h['swapped']]),
                                       'pen_gap_vs_not_tracked': auroc([not h['tracked'] for h in Hh],
                                                                       [h['hand_gap_pen_mm'] for h in Hh])}}
        tr = [h for h in Hh if h['tracked']]
        if tr:   # synthetic positive control: displaced copies of tracked holds against the tracked holds themselves
            s['H-hd-b']['control_auroc'] = {m: auroc([True] * (6 * len(tr)) + [False] * len(tr),
                                                     [g for h in tr for g in h['hand_gap_pen_displaced_mm'][m]]
                                                     + [h['hand_gap_pen_mm'] for h in tr]) for m in ('20', '50')}
    R = [r for r in rows if r.get('lifted') and (r['ep'], r['object']) in tracked and 'A' in r]
    s['lifted_tracked_frames'] = len(R)
    if R:
        mu = np.array([r['A']['mu_min'] for r in R], float)
        s['H-mu'] = {'share_mu_min_le_1': round(float(np.mean(np.nan_to_num(mu, nan=np.inf) <= 1.0)), 3),
                     'mu_min_median': float(np.nanmedian(mu)) if np.isfinite(mu).any() else None,
                     'feasible_mu1': round(float(np.mean([r['A']['feasible'] for r in R])), 3)}
        both = [r for r in R if 'A_D' in r]
        if both:
            agree = np.mean([r['A']['feasible'] == r['A_D']['feasible'] for r in both])
            ff = [(r['A']['Fmin_mu1'], r['A_D']['Fmin_mu1']) for r in both if r['A']['feasible'] and r['A_D']['feasible']]
            rho = float(spearmanr(*zip(*ff))[0]) if len(ff) >= 10 else None
            tv = [0.5 * sum(abs(r['A']['share'].get(L, 0) - r['A_D']['share'].get(L, 0))
                            for L in set(r['A']['share']) | set(r['A_D']['share'])) for r in both
                  if r['A']['feasible'] and r['A_D']['feasible']]
            s['H-pm'] = {'frames': len(both), 'feasibility_agreement': round(float(agree), 3),
                         'feasible_D': round(float(np.mean([r['A_D']['feasible'] for r in both])), 3),
                         'spearman_Fmin_mu1': round(rho, 3) if rho is not None else None, 'pairs': len(ff),
                         'share_total_variation_median': round(float(np.median(tv)), 3) if tv else None}
        w = [r['within10_true'] for r in R if r.get('within10_true') is not None]
        s['contacts_within10_true_median'] = float(np.median(w)) if w else None
        F = [r['A']['Fmin_mu1'] for r in R if r['A']['feasible']]
        s['Fmin_mu1_N_per_kg'] = {'p10': float(np.percentile(F, 10)), 'median': float(np.median(F)),
                                  'p90': float(np.percentile(F, 90))} if F else None
        if any('A_scan' in r for r in R):
            s['A_scan_feasible_mu1'] = round(float(np.mean([r['A_scan']['feasible'] for r in R if 'A_scan' in r])), 3)
    return s


def verdict(s):
    v = {}
    v['H-hd'] = ('INVALID: needs failed and tracked holds' if 'H-hd' not in s else
                 'not falsified' if s['H-hd']['auroc'] >= 0.9 else 'falsified: AUROC < 0.9')
    hb = s.get('H-hd-b', {})
    v['H-hd-b'] = ('INVALID: needs >= 2 misplaced and >= 1 tracked hold'
                   if hb.get('misplaced_holds', 0) < 2 or not hb.get('tracked_holds') else
                   'not falsified' if hb['auroc'] >= 0.9 else 'falsified: AUROC < 0.9')
    if s.get('lifted_tracked_frames', 0) < 100:
        v['H-mu'] = v['H-pm'] = 'INVALID: fewer than 100 lifted frames on tracked objects'
        return v
    v['H-mu'] = 'not falsified' if s['H-mu']['share_mu_min_le_1'] >= 0.9 else 'falsified: share < 0.90'
    pm = s.get('H-pm', {})
    fails = []
    if not pm.get('feasibility_agreement', 0) >= 0.85:
        fails.append('feasibility agreement < 0.85')
    if pm.get('spearman_Fmin_mu1') is None or not pm['spearman_Fmin_mu1'] >= 0.5:
        fails.append('Spearman of Fmin < 0.5')
    v['H-pm'] = 'falsified: ' + '; '.join(fails) if fails else 'not falsified'
    return v


def main():
    ap = argparse.ArgumentParser()
    for k in ('box', 'split', 'gt', 'scans', 'lib', 'out'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--dump', default='')
    ap.add_argument('--hand_dump', default='')
    ap.add_argument('--pull_region', default='all', choices=('all', 'none', 'tips', 'obman'),
                    help='GC2: vertices the fit A contact pull may act on (default all = the frozen fit)')
    ap.add_argument('--pull_by_hold', default='', help='GC2: JSON {"ep:side:object:start": region} overriding --pull_region')
    ap.add_argument('--fit_report', action='store_true', help='GC2: add fit_quality_A per hold')
    ap.add_argument('--type_prior', default='', help='GC8: JSON {"cells": {cell: {"mu", "sig"}}, "holds": {"ep:side:object:start": cell}}')
    ap.add_argument('--start_dump', default='', help='GC7: dump the starting hand of fit A (T = B + translation fit) per hold')
    ap.add_argument('--place_mask', default='haco', choices=('haco', 'tips'),
                    help='GC10: vertices the translation fit T places on the surface: the HACO mask (default, frozen) or '
                         'its fingertip part only (distal segments, as pull_mask tips); no tip vertex -> no translation')
    ap.add_argument('--scan_fit', action='store_true')
    ap.add_argument('--anchor', action=argparse.BooleanOptionalAction, default=True,
                    help='N3 (stepN3_prereg.md): contact-anchored depth for monocular frames (default on; --no-anchor = earlier runs)')
    ap.add_argument('--eps', default='')
    ap.add_argument('--gt_alias', default='', help='diagnostic only, e.g. "23:wooden_piece_2=wooden_piece_1;23:wooden_piece_1='
                    'wooden_piece_2": compare our track of that name with that true object (an identity fix applied '
                    'to the name only; X absorbs any in-plane flip)')
    a = ap.parse_args()
    a.pull_by = json.load(open(a.pull_by_hold)) if a.pull_by_hold else {}
    a.tprior = json.load(open(a.type_prior)) if a.type_prior else {}
    a.alias = {}
    for it in filter(None, a.gt_alias.split(';')):
        e_, rest = it.split(':'); o_, g_ = rest.split('=')
        a.alias[(int(e_), o_)] = g_
    box = Path(a.box)
    aux = np.load(box / 'mano_aux.npz')
    spec = json.load(open(a.split))
    if a.eps:
        spec = {k: v for k, v in spec.items() if k in a.eps.split(',')}
    dump = Path(a.dump) if a.dump else None
    if dump:
        dump.mkdir(parents=True, exist_ok=True)
    surf, scan_s = {}, {}
    Hs, Rs = [], []
    for ep, sp in sorted(spec.items(), key=lambda x: int(x[0])):
        h, r = episode(int(ep), sp, box, aux, a.gt, a.scans, a.lib, surf, scan_s, a, dump)
        Hs += h
        Rs += r
        print(ep, 'holds', len(h), 'lifted', sum(x.get('lifted', False) for x in r),
              [x.get('fit_seconds') for x in h], flush=True)
    if a.gt == 'none':   # F6c: inference only (eval episodes)
        out = {'definitions': __doc__.split('Usage:')[0], 'summary': None, 'holds': Hs, 'per_frame': Rs, 'verdict': None}
        json.dump(out, open(a.out, 'w'), indent=1, default=float)
        print('GT-free run: holds', len(Hs), 'lifted frames', sum(x.get('lifted', False) for x in Rs))
        return
    out = {'definitions': __doc__.split('Usage:')[0], 'summary': summarise(Hs, Rs), 'holds': Hs, 'per_frame': Rs}
    out['verdict'] = verdict(out['summary'])
    json.dump(out, open(a.out, 'w'), indent=1, default=float)
    print(json.dumps(out['summary'], indent=1, default=float))
    print(json.dumps(out['verdict'], indent=1))


if __name__ == '__main__':
    main()
