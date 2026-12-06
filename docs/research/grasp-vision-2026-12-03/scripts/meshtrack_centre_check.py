"""Step 3, post-hoc diagnostic (NOT pre-registered; written 2026-12-05 after the verdicts). ADD-S takes the nearest
surface point, so it cannot see a cup sliding along its own axis. This recomputes each track's per-frame error of the
scan centroid after the same W and X (pressure_map.align_WX) as score_meshtrack.py. It flags tracks whose ADD-S says
tracked (median <= 20 mm) while the centroid error exceeds 20 mm in more than 10 % of frames.
Usage: python meshtrack_centre_check.py RESULTS_DIR GT_ROOT SCAN_ROOT OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pressure_map import align_WX, apply  # noqa: E402
from score_c1_mano import T_of  # noqa: E402


def main():
    res, gt_root, scan_root, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    rows_all, pts = [], {}
    for D in sorted(res.glob('*/ep*')):
        if not (D / 'poses.npz').exists() or (D / 'SAME_AS_V2').exists():
            continue
        arm, ep = D.parent.name, int(D.name[2:])
        rows = pq.read_table(gt_root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                             columns=['observation.objects']).column('observation.objects').to_pylist()
        P = np.load(D / 'poses.npz')
        Tg = min(len(P['world_T_cam']), len(rows))
        for n in [k[6:] for k in P.files if k.startswith('cam_T_')]:
            if n not in pts:
                sp = scan_root / n / f'{n}.glb'
                sp = sp if sp.exists() else scan_root / n / f'{n}_visual.glb'
                pts[n] = np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 300, seed=0)[0])
            PW = np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tg)])
            GT = np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:Tg]])
            W, X, m = align_WX(PW, GT, pts[n])
            c = pts[n].mean(0, keepdims=True)
            ec = 1000 * np.array([np.linalg.norm(apply(W @ PW[k] @ X, c) - apply(GT[k], c)) for k in range(Tg)])
            ea = 1000 * np.array([cKDTree(apply(GT[k], pts[n])).query(apply(W @ PW[k] @ X, pts[n]))[0].mean() for k in range(Tg)])
            r = {'arm': arm, 'episode': ep, 'object': n, 'adds_median_mm': round(float(np.median(ea)), 2),
                 'adds_max_mm': round(float(ea.max()), 1), 'centre_median_mm': round(float(np.median(ec)), 2),
                 'centre_p90_mm': round(float(np.percentile(ec, 90)), 1), 'centre_max_mm': round(float(ec.max()), 1),
                 'centre_frames_over_20mm': int((ec > 20).sum()), 'frames': Tg}
            r['hidden_by_adds'] = bool(r['adds_median_mm'] <= 20 and r['centre_frames_over_20mm'] > 0.1 * Tg)
            rows_all.append(r)
            print(json.dumps(r), flush=True)
    json.dump({'definitions': __doc__.split('Usage:')[0], 'tracks': rows_all,
               'hidden_by_adds': [r for r in rows_all if r['hidden_by_adds']]}, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
