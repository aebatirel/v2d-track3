"""Verdicts of stepN1f_prereg.md (REC_CONTINUE, REC_BACK, FP_SEED in perc2). Written 2026-12-05 ~17:44 UTC before any
N1f output existed; tested on a stand-in built from the N1e outputs. DIAGNOSTIC SIDE: reads mocap and the public scans
after inference (H-cont*, H-seed3, descriptive); H-seed1/H-seed2 are GT-free (poses and logs only).
- H-cont1: physical board 2 of ep 23 (identity-fixed poses.npz) tracked by path_metrics (alignment over all frames):
  ADD-S median <= 20 mm and centroid > 20 mm in <= 10 % of frames.
- H-cont2: board 2's ADD-S median over the frames after the event's last accepted frame, to the end, <= 20 mm (same
  alignment). H-cont3: the same over frames 145-148.
- H-cont4: physical board 1's ADD-S median within 2 mm of the N1 off arm's.
- H-seed1: the repeat runs (rep/ep13, rep/ep21) equal the first runs within 0.01 mm for every object.
- H-seed2: in every stream-B episode, each object is equal within 0.01 mm to its predicted twin: step 3 for meshes
  below 10,000 vertices; for white_pot / water_pitcher / plastic_dish_rack, step 3 if step 3's logged diameter equals
  this run's, else N1e if N1e's does, else no prediction. The logged diameters must also equal the seed-0 values in
  DIAM_TABLE (pred_seed0).
- H-seed3: no separation in the 16 episodes with hands; no big-mesh object tracked by step 3 untracked here.
Usage: python score_n1f.py N1F_RUN_DIR N1_RUN_DIR N1E_TREE STEP3_TREE GT_ROOT SCAN_ROOT DIAM_TABLE OUT.json
  N1F_RUN_DIR/results/n1f/{ep<N>,rep/ep<N>}/; N1E_TREE = .../results/handrecover; STEP3_TREE = .../results/meshtrack/v2."""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n1e_posthoc_diam import diameters  # noqa: E402
from path_metrics import path_errors  # noqa: E402
from pressure_map import align_WX, apply  # noqa: E402
from score_c1_mano import T_of  # noqa: E402
from score_handguard import scan_pts, score  # noqa: E402

B1, B2 = 'wooden_piece_1', 'wooden_piece_2'
BIG = ('white_pot', 'water_pitcher', 'plastic_dish_rack')
HANDS = [0, 2, 11, 13, 21, 22, 24, 26, 31, 39, 40, 41, 42, 43, 44, 45]
NOHANDS = [12, 27]
TOL = 0.01


def maxdiff(a, b):
    """Per object: max translation difference in mm over the common frames (None if b lacks the object)."""
    A, B = np.load(a), np.load(b); n = min(len(A['world_T_cam']), len(B['world_T_cam']))
    return {o[6:]: (float(1000 * np.linalg.norm(A[o][:n, :3, 3] - B[o][:n, :3, 3], axis=1).max()) if o in B.files else None)
            for o in A.files if o.startswith('cam_T_')}


def gt_rows(gt_root, ep):
    return pq.read_table(gt_root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()


def ep23(d23, off, n1e23, gt_root, scan_root):
    strip = lambda p: {k: v for k, v in p.items() if k != '_centre'}  # noqa: E731
    p_new, p_off = score(d23 / 'poses.npz', 23, gt_root, scan_root), score(off / 'poses.npz', 23, gt_root, scan_root)
    r = {'path_new': {n: strip(p) for n, p in p_new.items()}, 'path_off': {n: strip(p) for n, p in p_off.items()}}
    g = json.load(open(d23 / 'track_guard.json'))
    rec = g.get('hand_recover') or []
    r['recover'] = rec; r['separations'] = [e for e in g.get('hand_guard', []) if e['event'] == 'separated']
    for f in ('identity_fix.json', 'video_fit.json'):
        r[f[:-5]] = json.load(open(d23 / f)) if (d23 / f).exists() else None
    ev = next((e for e in rec if e.get('last') is not None), None)
    # forward accepted frames against N1e's
    if (d23 / 'recover_log.json').exists():
        C = json.load(open(d23 / 'recover_log.json'))['candidates']
        acc = sorted({c['frame'] for c in C if c['accepted']})
        r['recover_candidates'] = {'registered': len(C), 'accepted_frames': len(acc), 'first': acc[0] if acc else None, 'last': acc[-1] if acc else None}
        if ev is not None and (n1e23 / 'recover_log.json').exists():
            C0 = json.load(open(n1e23 / 'recover_log.json'))['candidates']
            a0 = sorted({c['frame'] for c in C0 if c['accepted']})
            fwd = [f for f in acc if f > ev['held_at']]
            r['forward_vs_n1e'] = {'equal_frames': fwd == a0, 'n1f_forward': [fwd[0], fwd[-1], len(fwd)] if fwd else None,
                                   'n1e': [a0[0], a0[-1], len(a0)] if a0 else None,
                                   'back_accepted': [f for f in acc if f <= ev['held_at']]}
    # segment table of physical board 2 under the pre-registered alignment
    rows = gt_rows(gt_root, 23); pts = scan_pts(scan_root, B2)
    seg = {}
    for arm, p in (('new', d23 / 'poses.npz'), ('off', off / 'poses.npz'), ('n1e', n1e23 / 'poses.npz')):
        if not p.exists():
            continue
        P = np.load(p); T = min(len(P['world_T_cam']), len(rows))
        PW = np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{B2}'][k].astype(float) for k in range(T)])
        GT = np.stack([T_of(np.array([x for x in rw if x['name'] == B2][0]['pose'], float)) for rw in rows[:T]])
        _, _, a, e = path_errors(PW, GT, pts)
        last = ev['last'] if ev is not None else 242
        cuts = sorted({0, 145, 149, last + 1, T})
        seg[arm] = {f'{lo}-{hi - 1}': {'adds_median_mm': round(float(np.median(a[lo:hi])), 1), 'centre_median_mm': round(float(np.median(e[lo:hi])), 1),
                                       'centre_over_20mm': int((e[lo:hi] > 20).sum()), 'frames': hi - lo} for lo, hi in zip(cuts[:-1], cuts[1:]) if hi > lo}
        if arm == 'new':
            r['h_cont2_adds_median_mm'] = round(float(np.median(a[last + 1:T])), 2) if last + 1 < T else None
            r['h_cont2_frames'] = [last + 1, T - 1]
            r['h_cont3_adds_median_mm'] = round(float(np.median(a[145:149])), 2)
    r['segments_board2'] = seg
    # common alignment (descriptive, as score_n1b.py / score_n1e.py)
    sc = {n: scan_pts(scan_root, n) for n in (B1, B2)}
    Po, Pn = np.load(off / 'poses.npz'), np.load(d23 / 'poses.npz')
    T = min(len(Po['world_T_cam']), len(Pn['world_T_cam']), len(rows))
    GT = {n: np.stack([T_of(np.array([x for x in rw if x['name'] == n][0]['pose'], float)) for rw in rows[:T]]) for n in (B1, B2)}
    PWf = lambda P, n: np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)])  # noqa: E731
    W = align_WX(PWf(Po, B1), GT[B1], sc[B1])[0]; Wi = np.linalg.inv(W)
    o2 = PWf(Po, B2); Xs = [np.linalg.inv(o2[k]) @ Wi @ GT[B2][k] for k in range(100)]
    X2 = np.eye(4); X2[:3, :3] = Rot.from_matrix(np.stack([x[:3, :3] for x in Xs])).mean().as_matrix(); X2[:3, 3] = np.median([x[:3, 3] for x in Xs], 0)
    c2 = sc[B2].mean(0, keepdims=True); r['common_alignment'] = {}
    for arm, P in (('new', Pn), ('off', Po)):
        M = PWf(P, B2); E = np.array([np.linalg.norm(apply(W @ M[k] @ X2, c2) - apply(GT[B2][k], c2)) * 1000 for k in range(T)])
        r['common_alignment'][arm] = {'near_share_146_244': round(float(np.mean(E[146:245] <= 20)), 3), 'near_share_245_end': round(float(np.mean(E[245:] <= 20)), 3),
                                      'near_share_all': round(float(np.mean(E <= 20)), 3), 'median_all_mm': round(float(np.median(E)), 1),
                                      'frames_over_20mm': [int(k) for k in np.flatnonzero(E > 20)]}
    return r, p_new, p_off


def main():
    run, n1, n1e, s3, gt_root, scan_root, dt = (Path(a) for a in sys.argv[1:8])
    out = sys.argv[8]
    O = run / 'results' / 'n1f'
    pred = json.load(open(dt))['pred_seed0']
    res = {'definitions': __doc__}
    strip = lambda p: {k: v for k, v in p.items() if k != '_centre'}  # noqa: E731
    d23 = O / 'ep23'
    if (d23 / 'poses.npz').exists():
        r23, p_new, p_off = ep23(d23, n1 / 'results' / 'handguard' / 'off' / 'ep23', n1e / 'ep23', gt_root, scan_root)
    else:
        r23, p_new, p_off = {'missing': True}, {}, {}
    res['ep23'] = r23
    # H-seed1
    rep = {}
    for ep in (13, 21):
        a, b = O / f'ep{ep}' / 'poses.npz', O / 'rep' / f'ep{ep}' / 'poses.npz'
        rep[ep] = maxdiff(a, b) if a.exists() and b.exists() else None
    # H-seed2 / H-seed3
    eps, diam_ok, twin_fail, fired, untracked = {}, [], [], [], []
    for ep in HANDS + NOHANDS:
        d = O / f'ep{ep}'
        if not (d / 'poses.npz').exists():
            eps[ep] = {'missing': True}; continue
        dn = diameters(d / 'log.txt'); ds = diameters(s3 / f'ep{ep}' / 'log.txt')
        de = diameters(n1e / f'ep{ep}' / 'log.txt') if (n1e / f'ep{ep}' / 'log.txt').exists() else {}
        m3 = maxdiff(d / 'poses.npz', s3 / f'ep{ep}' / 'poses.npz')
        me = maxdiff(d / 'poses.npz', n1e / f'ep{ep}' / 'poses.npz') if (n1e / f'ep{ep}' / 'poses.npz').exists() else {}
        e = {'objects': {}}
        for o in dn:
            big = o in BIG
            twin = ('step3' if not big or dn[o] == ds.get(o) else 'n1e' if de.get(o) is not None and dn[o] == de.get(o) else None)
            diff = m3.get(o) if twin == 'step3' else me.get(o) if twin == 'n1e' else None
            ok = None if twin is None else (diff is not None and diff <= TOL)
            dpred = (abs(dn[o] - pred[o]) < 1e-9) if big else None
            e['objects'][o] = {'big': big, 'diam': dn[o], 'diam_step3': ds.get(o), 'diam_n1e': de.get(o), 'diam_eq_pred': dpred,
                               'twin': twin, 'twin_max_mm': None if diff is None else round(diff, 4), 'twin_equal': ok,
                               'vs_step3_max_mm': None if m3.get(o) is None else round(m3[o], 4),
                               'vs_n1e_max_mm': None if me.get(o) is None else round(me[o], 4)}
            if big and not dpred:
                diam_ok.append(f'{ep}:{o}')
            if ok is False:
                twin_fail.append(f'{ep}:{o}')
        if (d / 'track_guard.json').exists():
            g = json.load(open(d / 'track_guard.json'))
            e['separations'] = [x for x in g.get('hand_guard', []) if x['event'] == 'separated']
            if ep in HANDS and e['separations']:
                fired.append(ep)
        if any(o in BIG for o in dn):
            pn, ps = score(d / 'poses.npz', ep, gt_root, scan_root), score(s3 / f'ep{ep}' / 'poses.npz', ep, gt_root, scan_root)
            e['path_new'] = {o: strip(p) for o, p in pn.items()}; e['path_step3'] = {o: strip(p) for o, p in ps.items()}
            untracked += [f'{ep}:{o}' for o in pn if o in BIG and ps.get(o, {}).get('tracked') and not pn[o]['tracked']]
        eps[ep] = e
    res['episodes'] = eps; res['repeats'] = rep
    b2, b1n, b1o = p_new.get(B2, {}), p_new.get(B1, {}), p_off.get(B1, {})
    d1 = b1n['adds_median_mm'] - b1o['adds_median_mm'] if b1n and b1o else None
    missing = [ep for ep, e in eps.items() if e.get('missing')]
    c2, c3 = r23.get('h_cont2_adds_median_mm'), r23.get('h_cont3_adds_median_mm')
    rep_ok = all(v is not None and all(x is not None and x <= TOL for x in v.values()) for v in rep.values())
    res['verdicts'] = {
        'H-cont1': {'board2': strip(b2) if b2 else None, 'verdict': 'MISSING' if not b2 else 'not falsified' if b2.get('tracked') else 'falsified'},
        'H-cont2': {'adds_median_mm': c2, 'frames': r23.get('h_cont2_frames'), 'verdict': 'MISSING' if c2 is None else 'not falsified' if c2 <= 20 else 'falsified'},
        'H-cont3': {'adds_median_mm': c3, 'verdict': 'MISSING' if c3 is None else 'not falsified' if c3 <= 20 else 'falsified'},
        'H-cont4': {'board1_adds_new': b1n.get('adds_median_mm'), 'board1_adds_off': b1o.get('adds_median_mm'), 'delta_mm': None if d1 is None else round(d1, 2),
                    'verdict': 'MISSING' if d1 is None else 'not falsified' if abs(d1) <= 2 else 'falsified'},
        'H-seed1': {'repeats': rep, 'verdict': 'not falsified' if rep_ok else 'MISSING' if any(v is None for v in rep.values()) else 'falsified'},
        'H-seed2': {'diameter_not_predicted': diam_ok, 'twin_not_equal': twin_fail, 'missing_episodes': missing,
                    'verdict': ('INCOMPLETE ' if missing else '') + ('not falsified' if not diam_ok and not twin_fail else 'falsified')},
        'H-seed3': {'fired': fired, 'tracked_to_untracked': untracked, 'missing_episodes': missing,
                    'verdict': ('INCOMPLETE ' if missing else '') + ('not falsified' if not fired and not untracked else 'falsified')}}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res['verdicts'], indent=1, default=float))
    if 'segments_board2' in r23:
        for arm, s in r23['segments_board2'].items():
            print(arm, s)
    print('recover', r23.get('recover'), r23.get('forward_vs_n1e'))


if __name__ == '__main__':
    main()
