# post-hoc, scoring side: split the centroid error of the blue-cup tracks into the camera's depth axis and the image plane
import sys, json, numpy as np, trimesh, pyarrow.parquet as pq
sys.path.insert(0, sys.argv[1])
from path_metrics import path_errors
from score_c1_mano import T_of
G = sys.argv[2]; GT_ROOT = f'{G}/t3/track_3/public'; SCAN = f'{G}/t3mesh/track_3/public/mesh'
tr = {(t['arm'], t['episode']): t for t in json.load(open(f'{G}/maskC/tracks_c.json'))}
n = 'blue_cup'
sp = f'{SCAN}/{n}/{n}.glb'
import os
sp = sp if os.path.exists(sp) else f'{SCAN}/{n}/{n}_visual.glb'
pts = np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 300, seed=0)[0]); c = pts.mean(0)
for ep in (12, 13, 21, 22):
    rows = pq.read_table(f'{GT_ROOT}/data/chunk-000/episode_{ep:06d}.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
    for arm in ('v2', 'v5mix'):
        P = np.load(tr[(arm, ep)]['poses']); Tn = min(len(P['world_T_cam']), len(rows))
        WC = P['world_T_cam'][:Tn].astype(float)
        PW = np.stack([WC[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)])
        GT = np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:Tn]])
        W, X, adds, cen = path_errors(PW, GT, pts)
        dz, dxy = [], []
        for k in range(Tn):
            e = (W @ PW[k] @ X)[:3, :3] @ c + (W @ PW[k] @ X)[:3, 3] - (GT[k][:3, :3] @ c + GT[k][:3, 3])
            Rc = (W @ WC[k])[:3, :3]; ec = Rc.T @ e * 1000
            dz.append(abs(ec[2])); dxy.append(np.hypot(ec[0], ec[1]))
        print(ep, arm, 'ADD-S med', round(float(np.median(adds)), 1), 'centroid med', round(float(np.median(cen)), 1),
              '| depth-axis med', round(float(np.median(dz)), 1), 'image-plane med', round(float(np.median(dxy)), 1))
