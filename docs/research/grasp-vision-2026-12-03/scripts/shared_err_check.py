"""Is a bad track a camera-path error (shared by all objects) or an object error? [D] diagnostic, dev only."""
import sys, json, glob
import numpy as np, pyarrow.parquet as pq, trimesh
from scipy.spatial.transform import Rotation as R
gt_root, mesh_root, poses, ep = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
def T_of(p):
    T = np.eye(4); T[:3, 3] = p[:3]; T[:3, :3] = R.from_quat([p[4], p[5], p[6], p[3]]).as_matrix(); return T
def kabsch(A, B):
    ca, cb = A.mean(0), B.mean(0); U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]); Rm = Vt.T @ D @ U.T
    G = np.eye(4); G[:3, :3] = Rm; G[:3, 3] = cb - Rm @ ca; return G
ap = lambda T, X: X @ T[:3, :3].T + T[:3, 3]
P = np.load(poses); names = [k[6:] for k in P.files if k.startswith('cam_T_')]
rows = pq.read_table(f'{gt_root}/data/chunk-000/episode_{ep:06d}.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
Tn = min(len(P['world_T_cam']), len(rows))
GT = {n: np.stack([T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows[:Tn]]) for n in names}
PW = {n: np.stack([P['world_T_cam'][k] @ P[f'cam_T_{n}'][k] for k in range(Tn)]) for n in names}
pts = {n: np.asarray(trimesh.sample.sample_surface(trimesh.load(sorted(glob.glob(f'{mesh_root}/{n}/*.glb'))[0], force='mesh'), 300, seed=0)[0]) for n in names}
# per-object body offset X_n (alternating with a per-object W), then ONE shared world alignment over all objects
X = {}
for n in names:
    Xn = np.eye(4)
    for _ in range(20):
        W = kabsch(np.concatenate([ap(PW[n][k] @ Xn, pts[n]) for k in range(Tn)]), np.concatenate([ap(GT[n][k], pts[n]) for k in range(Tn)]))
        Xn = kabsch(np.concatenate([pts[n]] * Tn), np.concatenate([ap(np.linalg.inv(W @ PW[n][k]) @ GT[n][k], pts[n]) for k in range(Tn)]))
    X[n] = Xn
Ws = kabsch(np.concatenate([ap(PW[n][k] @ X[n], pts[n]) for n in names for k in range(Tn)]), np.concatenate([ap(GT[n][k], pts[n]) for n in names for k in range(Tn)]))
c = {n: pts[n].mean(0) for n in names}
res = {n: np.stack([ap(Ws @ PW[n][k] @ X[n], c[n][None])[0] - ap(GT[n][k], c[n][None])[0] for k in range(Tn)]) for n in names}
# camera-frame relative check: object a in object b's frame, ours vs mocap (no world or camera path involved)
out = {'episode': ep, 'per_object_shared_W_mm': {n: round(1000 * float(np.median(np.linalg.norm(res[n], axis=1))), 1) for n in names}}
pairs = {}
for i, a in enumerate(names):
    for b in names[i + 1:]:
        rel = [np.linalg.norm(ap(np.linalg.inv(PW[b][k] @ X[b]) @ PW[a][k] @ X[a], c[a][None])[0] - ap(np.linalg.inv(GT[b][k]) @ GT[a][k], c[a][None])[0]) for k in range(Tn)]
        d = np.linalg.norm(res[a] - res[b], axis=1)
        pairs[f'{a}|{b}'] = {'relative_pose_err_mm': round(1000 * float(np.median(rel)), 1),
                             'residual_difference_mm': round(1000 * float(np.median(d)), 1)}
out['pairs'] = pairs
print(json.dumps(out))
