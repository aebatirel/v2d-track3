"""Verdicts of stepN1_prereg.md (hand-guarded re-detection, ep 23) from the run's outputs. DIAGNOSTIC SIDE: reads mocap
and the public scans after inference. Written 2026-12-05 ~12:55 UTC while the GPU run was still going (no output seen).
- H-hg1: on/ep23 logs a separation of a board track between frames 140 and 160.
- H-hg2: an accepted re-detection ('reacquired') follows within 30 frames of that separation.
- H-hg3: after identity_fix, on/ep23 physical board 2 is tracked (path_metrics: ADD-S median <= 20 mm and centroid > 20 mm
  in <= 10 % of frames).
- H-hg4: on/ep23 physical board 1 stays tracked with ADD-S median within 2 mm of off/ep23, and on/ep24 logs no separation.
Descriptive: off/ep23 against the stored step-3 ep 23 track (run-to-run noise), board 2's centroid error after the
separation frame per arm, video_fit per arm, every guard event.
Usage: python score_handguard.py RUN_DIR STEP3_EP23_FIXED_POSES.npz GT_ROOT SCAN_ROOT OUT.json
RUN_DIR holds results/handguard/<arm>/ep<N>/ as the job writes it."""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from path_metrics import path_errors, summary  # noqa: E402
from score_c1_mano import T_of  # noqa: E402

BOARDS = ('wooden_piece_1', 'wooden_piece_2')


def scan_pts(root, n):
    sp = root / n / f'{n}.glb'
    sp = sp if sp.exists() else root / n / f'{n}_visual.glb'
    return np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 300, seed=0)[0])


def score(poses, ep, gt_root, scan_root):
    rows = pq.read_table(gt_root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    P = np.load(poses)
    T = min(len(P['world_T_cam']), len(rows))
    out = {}
    for n in [k[6:] for k in P.files if k.startswith('cam_T_')]:
        PW = np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)])
        GT = np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]])
        _, _, ea, ec = path_errors(PW, GT, scan_pts(scan_root, n))
        out[n] = {**{k: v for k, v in summary(ea, ec).items() if k != 'bad_frames'}, '_centre': ec}
    return out


def main():
    run, step3, gt_root, scan_root, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
    H = run / 'results' / 'handguard'
    arms = {'off/ep23': (H / 'off' / 'ep23', 23), 'on/ep23': (H / 'on' / 'ep23', 23), 'on/ep24': (H / 'on' / 'ep24', 24)}
    res = {'definitions': __doc__, 'arms': {}}
    paths = {}
    for a, (d, ep) in arms.items():
        g = json.load(open(d / 'track_guard.json')) if (d / 'track_guard.json').exists() else {}
        idf = json.load(open(d / 'identity_fix.json')) if (d / 'identity_fix.json').exists() else None
        vf = json.load(open(d / 'video_fit.json')) if (d / 'video_fit.json').exists() else None
        paths[a] = score(d / 'poses.npz', ep, gt_root, scan_root) if (d / 'poses.npz').exists() else {}
        res['arms'][a] = {'guard_counts': {k: v for k, v in g.items() if k != 'hand_guard'},
                          'hand_guard_events': g.get('hand_guard'), 'identity_fix': idf, 'video_fit': vf,
                          'path': {n: {k: v for k, v in p.items() if k != '_centre'} for n, p in paths[a].items()}}
    paths['step3/ep23'] = score(step3, 23, gt_root, scan_root)
    res['arms']['step3/ep23 (stored)'] = {'path': {n: {k: v for k, v in p.items() if k != '_centre'}
                                                   for n, p in paths['step3/ep23'].items()}}
    ev = res['arms']['on/ep23']['hand_guard_events'] or []
    sep = [e for e in ev if e['event'] == 'separated' and e['object'] in BOARDS and 140 <= e['frame'] <= 160]
    s0 = sep[0] if sep else None
    reac = [e for e in ev if s0 and e['event'] == 'reacquired' and e['object'] == s0['object']
            and s0['frame'] <= e['frame'] <= s0['frame'] + 30]
    on, off = paths['on/ep23'], paths['off/ep23']
    b2, b1 = on.get('wooden_piece_2', {}), on.get('wooden_piece_1', {})
    d1 = (b1['adds_median_mm'] - off['wooden_piece_1']['adds_median_mm']) if b1 and 'wooden_piece_1' in off else None
    ev24 = res['arms']['on/ep24']['hand_guard_events'] or []
    res['verdicts'] = {
        'H-hg1': {'separation': s0, 'verdict': 'not falsified' if s0 else 'falsified'},
        'H-hg2': {'reacquired': reac[0] if reac else None,
                  'verdict': 'not testable (H-hg1 failed)' if not s0 else 'not falsified' if reac else 'falsified'},
        'H-hg3': {'board2_on': {k: v for k, v in b2.items() if k != '_centre'},
                  'board2_off': {k: v for k, v in off.get('wooden_piece_2', {}).items() if k != '_centre'},
                  'verdict': 'not testable (H-hg1 failed)' if not s0 else
                  'not falsified' if b2.get('tracked') else 'falsified'},
        'H-hg4': {'board1_on_tracked': b1.get('tracked'), 'board1_adds_delta_mm': round(d1, 2) if d1 is not None else None,
                  'ep24_separations': sum(e['event'] == 'separated' for e in ev24),
                  'verdict': 'not falsified' if (b1.get('tracked') and d1 is not None and abs(d1) <= 2
                                                 and not any(e['event'] == 'separated' for e in ev24)) else 'falsified'}}
    k0 = s0['frame'] if s0 else 149
    res['board2_centre_after_separation_mm'] = {
        a: {'from_frame': k0, 'median': round(float(np.median(p['wooden_piece_2']['_centre'][k0:])), 1),
            'p90': round(float(np.percentile(p['wooden_piece_2']['_centre'][k0:], 90)), 1),
            'share_over_20mm': round(float(np.mean(p['wooden_piece_2']['_centre'][k0:] > 20)), 3)}
        for a, p in paths.items() if 'wooden_piece_2' in p and a != 'on/ep24'}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps({'verdicts': res['verdicts'], 'after': res['board2_centre_after_separation_mm']}, indent=1, default=float))


if __name__ == '__main__':
    main()
