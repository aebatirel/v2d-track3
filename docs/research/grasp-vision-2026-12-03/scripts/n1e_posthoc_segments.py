"""N1e POST-HOC diagnostic (not pre-registered; written 2026-12-05 ~17:12 UTC after score_n1e.py's verdicts). Reads mocap
after inference. Where do physical board 2's path-metric errors on ep 23 sit, and how much of H-rec1's failure is the
least-squares alignment pulled by the few outlier frames?
- Segments: 0-144 (before the hold; new and off tracks identical there), 145-148 (lift, before the first accepted
  frame), 149-242 (accepted recovery frames), 243-244 (release), 245-end (base track after the release).
- Fits: PREREG = path_metrics.path_errors (pressure_map.align_WX over all frames); POSTHOC = the same alternating
  Kabsch fitted on frames 0-144 only (chosen after seeing the data: it is not a verdict, only a read of the errors).
Usage: python n1e_posthoc_segments.py NEW_POSES.npz OFF_POSES.npz GT_ROOT SCAN_ROOT OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from path_metrics import path_errors, summary  # noqa: E402
from pressure_map import apply, kabsch  # noqa: E402
from score_c1_mano import T_of  # noqa: E402
from score_handguard import scan_pts  # noqa: E402

N = 'wooden_piece_2'


def fit(PW, GT, pts, idx, iters=30):
    X = np.eye(4)
    for _ in range(iters):
        W = kabsch(np.concatenate([apply(PW[k] @ X, pts) for k in idx]), np.concatenate([apply(GT[k], pts) for k in idx]))
        X = kabsch(np.concatenate([pts] * len(idx)), np.concatenate([apply(np.linalg.inv(W @ PW[k]) @ GT[k], pts) for k in idx]))
    return W, X


def main():
    new, off, gt, sr, out = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
    rows = pq.read_table(gt / 'data/chunk-000/episode_000023.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
    pts = scan_pts(sr, N); c = pts.mean(0, keepdims=True)
    res = {'definitions': __doc__}
    for arm, p in (('new', new), ('off', off)):
        P = np.load(p); T = min(len(P['world_T_cam']), len(rows))
        PW = np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{N}'][k].astype(float) for k in range(T)])
        GT = np.stack([T_of(np.array([x for x in r if x['name'] == N][0]['pose'], float)) for r in rows[:T]])
        segs = ((0, 145), (145, 149), (149, 243), (243, 245), (245, T))
        _, _, a, e = path_errors(PW, GT, pts)
        W2, X2 = fit(PW, GT, pts, list(range(145)))
        a2 = 1000 * np.array([cKDTree(apply(GT[k], pts)).query(apply(W2 @ PW[k] @ X2, pts))[0].mean() for k in range(T)])
        e2 = 1000 * np.array([np.linalg.norm(apply(W2 @ PW[k] @ X2, c) - apply(GT[k], c)) for k in range(T)])
        res[arm] = {}
        for nm, (A, E) in (('prereg_fit', (a, e)), ('posthoc_fit_0_144', (a2, e2))):
            s = summary(A, E); s.pop('bad_frames')
            res[arm][nm] = {'summary': s, 'segments': {f'{lo}-{hi - 1}': {
                'adds_median_mm': round(float(np.median(A[lo:hi])), 1), 'centre_median_mm': round(float(np.median(E[lo:hi])), 1),
                'centre_over_20mm': int((E[lo:hi] > 20).sum()), 'frames': hi - lo} for lo, hi in segs}}
    json.dump(res, open(out, 'w'), indent=1)
    for arm in ('new', 'off'):
        for nm, r in res[arm].items():
            s = r['summary']
            print(arm, nm, 'adds %.1f centre %.1f frac>20 %.3f tracked %s' % (s['adds_median_mm'], s['centre_median_mm'], s['centre_frac_over_20mm'], s['tracked']))
            for k, v in r['segments'].items():
                print('   ', k, v)


if __name__ == '__main__':
    main()
