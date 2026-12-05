"""Step A (2026-12-05): rescore object tracks with path_metrics (ADD-S plus the centroid term). Diagnostic side only:
reads mocap and the public scans after inference.
Input: a JSON list of {"set": label, "episode": N, "poses": path to poses.npz}. Every cam_T_<object> in the file is
scored.
Usage: python rescore_paths.py TRACKS.json GT_ROOT SCAN_ROOT OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from path_metrics import path_errors, summary  # noqa: E402
from score_c1_mano import T_of  # noqa: E402


def main():
    tracks, gt_root, scan_root, out = json.load(open(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    pts, res, gt_cache = {}, [], {}
    for t in tracks:
        ep = int(t['episode'])
        if ep not in gt_cache:
            gt_cache[ep] = pq.read_table(gt_root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                                         columns=['observation.objects']).column('observation.objects').to_pylist()
        rows = gt_cache[ep]
        P = np.load(t['poses'])
        Tg = min(len(P['world_T_cam']), len(rows))
        for n in [k[6:] for k in P.files if k.startswith('cam_T_')]:
            if n not in pts:
                sp = scan_root / n / f'{n}.glb'
                sp = sp if sp.exists() else scan_root / n / f'{n}_visual.glb'
                pts[n] = np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 300, seed=0)[0])
            PW = np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tg)])
            GT = np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:Tg]])
            _, _, ea, ec = path_errors(PW, GT, pts[n])
            r = {'set': t['set'], 'episode': ep, 'object': n, **summary(ea, ec)}
            res.append(r)
            print(json.dumps({k: v for k, v in r.items() if k != 'bad_frames'}), flush=True)
    json.dump({'definitions': sys.modules['path_metrics'].__doc__, 'tracks': res}, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
