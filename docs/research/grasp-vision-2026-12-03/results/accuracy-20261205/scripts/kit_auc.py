"""DIAGNOSTIC (after inference, reads mocap): the kit's Track-3 registered AUC (vo variant, as perc2 scores it) on the
before/after track sets of before_after.py. The kit aligns the whole scene on object 0's frame-0 pose."""
import json, sys, importlib
from pathlib import Path
import numpy as np, pyarrow.parquet as pq, trimesh
from scipy.spatial.transform import Rotation as Rot
G = Path(sys.argv[1]); GT = G / 't3/track_3/public'; SC = G / 't3mesh/track_3/public/mesh'
sys.path.insert(0, str(G / 'n1f/dry/kit/v2d_submission_kit/metric_code/track_3')); A = importlib.import_module('AUC')
def T_of(p):
    M = np.eye(4); M[:3, :3] = Rot.from_quat([p[4], p[5], p[6], p[3]]).as_matrix(); M[:3, 3] = p[:3]; return M
def xyzw(M): return np.r_[M[:3, 3], Rot.from_matrix(M[:3, :3]).as_quat()]
def scan(n):
    sp = SC / n / f'{n}.glb'; sp = sp if sp.exists() else SC / n / f'{n}_visual.glb'
    return np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 500, seed=0)[0])
def auc(poses, ep):
    rows = pq.read_table(GT / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
    P = np.load(poses); N = min(len(P['world_T_cam']), len(rows)); objs = [o['name'] for o in rows[0]]
    gt = {n: [T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows[:N]] for n in objs}
    ach = np.stack([[xyzw(P['world_T_cam'][i].astype(float) @ P[f'cam_T_{n}'][i].astype(float)) for n in objs] for i in range(N)])[:, None]
    ref = np.stack([[xyzw(gt[n][i]) for n in objs] for i in range(N)])[:, None]
    ach = A._warp_to_reference_start(ach, ref)
    add = A._object_add(ach, ref, np.stack([scan(n) for n in objs]))
    return float(A._add_auc(add)), {n: round(float(A._add_auc(add[:, :, b:b + 1])), 3) for b, n in enumerate(objs)}, objs[0]
I = json.load(open(G / 'hc/inputs.json')); S3 = G / 'mt2dl/runs/20261204-meshtrack2-3c18f06/results/meshtrack/v2'
before = {int(e): v['g1'] for e, v in I.items() if 'g1' in v}; before[24] = str(G / 'idfix/dev_ep24/poses_as_tracked.npz')
after = {e: str(S3 / f'ep{e}/poses.npz') for e in list(before) + [12, 18, 27]}
after[24] = str(G / 'idfix/v2_ep24/poses.npz'); after[23] = str(G / 'n1f/dl/runs/20261205-n1f-54eb9c4/results/n1f/ep23/poses.npz')
res = {}
for ep in sorted(after):
    b = auc(before[ep], ep) if ep in before else None; a = auc(after[ep], ep)
    res[ep] = {'before': b[0] if b else None, 'after': a[0], 'anchor_object': a[2], 'before_obj': b[1] if b else None, 'after_obj': a[1]}
    print(ep, a[2], 'before', None if b is None else round(b[0], 3), b and b[1], 'after', round(a[0], 3), a[1])
P = [e for e in res if res[e]['before'] is not None]
print('paired', len(P), 'mean before %.3f after %.3f' % (np.mean([res[e]['before'] for e in P]), np.mean([res[e]['after'] for e in P])))
print('all 20 after mean %.3f' % np.mean([res[e]['after'] for e in res]))
json.dump(res, open(sys.argv[2], 'w'), indent=1)
