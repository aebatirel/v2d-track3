"""Verdicts of stepN1e_prereg.md (HAND_RECOVER in perc2). Written 2026-12-05 ~15:50 UTC while the run was starting (no
output seen). DIAGNOSTIC SIDE: reads mocap and the public scans after inference.
- H-rec1: physical board 2 of ep 23 (identity-fixed poses.npz) tracked by path_metrics (ADD-S median <= 20 mm and
  centroid > 20 mm in <= 10 % of frames).
- H-rec2: physical board 1's ADD-S median within 2 mm of the N1 off arm's.
- H-rec3: on the no-harm episodes, no separation event and every object's max translation difference from the stored
  step-3 track <= 1 mm (noharm.json, computed on the box). Episodes that fire are scored per object (path metric, new vs
  step 3) when STEP3_DIR holds ep<N>/poses.npz for them.
- Descriptive: common-alignment near share (<= 20 mm) of board 2 in frames 146-244 and overall (as score_n1b.py: W
  from board 1 of the N1 off arm, board 2's body offset from its frames 0-99), the recovery summary, video_fit.
Usage: python score_n1e.py N1E_RUN_DIR N1_RUN_DIR GT_ROOT SCAN_ROOT OUT.json [STEP3_DIR]
GT_ROOT: .../track_3/public (data/chunk-000/episode_*.parquet); SCAN_ROOT: .../track_3/public/mesh."""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pressure_map import align_WX, apply  # noqa: E402
from score_c1_mano import T_of  # noqa: E402
from score_handguard import scan_pts, score  # noqa: E402

B1, B2 = 'wooden_piece_1', 'wooden_piece_2'


def main():
    run, n1, gt_root, scan_root, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
    step3 = Path(sys.argv[6]) if len(sys.argv) > 6 else None
    O = run / 'results' / 'handrecover'
    d23, off = O / 'ep23', n1 / 'results' / 'handguard' / 'off' / 'ep23'
    res = {'definitions': __doc__}
    p_new, p_off = score(d23 / 'poses.npz', 23, gt_root, scan_root), score(off / 'poses.npz', 23, gt_root, scan_root)
    strip = lambda p: {k: v for k, v in p.items() if k != '_centre'}  # noqa: E731
    res['ep23'] = {'path_new': {n: strip(p) for n, p in p_new.items()}, 'path_off': {n: strip(p) for n, p in p_off.items()}}
    g = json.load(open(d23 / 'track_guard.json'))
    res['ep23']['recover'] = g.get('hand_recover')
    res['ep23']['separations'] = [e for e in g.get('hand_guard', []) if e['event'] == 'separated']
    for f in ('identity_fix.json', 'video_fit.json'):
        res['ep23'][f[:-5]] = json.load(open(d23 / f)) if (d23 / f).exists() else None
    if (d23 / 'recover_log.json').exists():
        R = json.load(open(d23 / 'recover_log.json'))['candidates']
        res['ep23']['recover_candidates'] = {'registered': len(R), 'accepted': sum(c['accepted'] for c in R),
                                             'frames_with_accept': len({c['frame'] for c in R if c['accepted']})}
    # common alignment (descriptive)
    rows = pq.read_table(gt_root / 'data' / 'chunk-000' / 'episode_000023.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
    sc = {n: scan_pts(scan_root, n) for n in (B1, B2)}
    Po, Pn = np.load(off / 'poses.npz'), np.load(d23 / 'poses.npz')
    T = min(len(Po['world_T_cam']), len(Pn['world_T_cam']), len(rows))
    GT = {n: np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]]) for n in (B1, B2)}
    PW = lambda P, n: np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)])  # noqa: E731
    W = align_WX(PW(Po, B1), GT[B1], sc[B1])[0]; Wi = np.linalg.inv(W)
    o2 = PW(Po, B2); Xs = [np.linalg.inv(o2[k]) @ Wi @ GT[B2][k] for k in range(100)]
    X2 = np.eye(4); X2[:3, :3] = Rot.from_matrix(np.stack([x[:3, :3] for x in Xs])).mean().as_matrix(); X2[:3, 3] = np.median([x[:3, 3] for x in Xs], 0)
    c2 = sc[B2].mean(0, keepdims=True)
    res['ep23']['common_alignment'] = {}
    for a, P in (('new', Pn), ('off', Po)):
        M = PW(P, B2); E = np.array([np.linalg.norm(apply(W @ M[k] @ X2, c2) - apply(GT[B2][k], c2)) * 1000 for k in range(T)])
        w = E[146:245]
        res['ep23']['common_alignment'][a] = {'near_share_146_244': round(float(np.mean(w <= 20)), 3), 'median_146_244_mm': round(float(np.median(w)), 1),
                                              'near_share_all': round(float(np.mean(E <= 20)), 3), 'median_all_mm': round(float(np.median(E)), 1),
                                              'frames_over_20mm': [int(k) for k in np.flatnonzero(E > 20)]}
    # no-harm
    nh = {}
    for d in sorted(O.glob('ep*'), key=lambda p: int(p.name[2:])):
        ep = int(d.name[2:])
        if ep == 23 or not (d / 'noharm.json').exists():
            continue
        j = json.load(open(d / 'noharm.json'))
        e = {'separations': len(j['separations']), 'max_translation_diff_mm': max(j['max_translation_diff_mm'].values()) if j['max_translation_diff_mm'] else None,
             'world_T_cam_max_diff': j['world_T_cam_max_diff'], 'recover': j['recover']}
        if j['separations'] and step3 is not None and (step3 / f'ep{ep}' / 'poses.npz').exists():
            pn, ps = score(d / 'poses.npz', ep, gt_root, scan_root), score(step3 / f'ep{ep}' / 'poses.npz', ep, gt_root, scan_root)
            e['path_new'] = {n: strip(p) for n, p in pn.items()}; e['path_step3'] = {n: strip(p) for n, p in ps.items()}
        nh[ep] = e
    res['noharm'] = nh
    b2, b1n, b1o = p_new.get(B2, {}), p_new.get(B1, {}), p_off.get(B1, {})
    d1 = b1n['adds_median_mm'] - b1o['adds_median_mm'] if b1n and b1o else None
    fired = [ep for ep, e in nh.items() if e['separations']]
    moved = [ep for ep, e in nh.items() if not e['separations'] and (e['max_translation_diff_mm'] or 0) > 1]
    res['verdicts'] = {
        'H-rec1': {'board2': strip(b2), 'verdict': 'not falsified' if b2.get('tracked') else 'falsified'},
        'H-rec2': {'board1_adds_new': b1n.get('adds_median_mm'), 'board1_adds_off': b1o.get('adds_median_mm'),
                   'delta_mm': None if d1 is None else round(d1, 2), 'verdict': 'not falsified' if d1 is not None and abs(d1) <= 2 else 'falsified'},
        'H-rec3': {'episodes': len(nh), 'fired': fired, 'moved_without_separation': moved,
                   'verdict': 'INCOMPLETE (%d of 16 episodes)' % len(nh) if len(nh) < 16 else
                   'not falsified' if not fired and not moved else 'falsified'}}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res['verdicts'], indent=1, default=float))
    print(json.dumps(res['ep23']['common_alignment'], default=float)[:600])
    print('recover', res['ep23']['recover'], res['ep23'].get('recover_candidates'))


if __name__ == '__main__':
    main()
