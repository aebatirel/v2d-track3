"""Path error of each of our tracks against EVERY mocap object (one rigid alignment of the centroid path), to spot
identity swaps. [D] diagnostic, dev only (2026-12-04, episode 24). Usage: swap_check.py GT_ROOT SCAN_ROOT POSES.npz EP"""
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
out = {}
for a in names:          # our track a
    for b in names:      # against mocap of b: is our a following b?
        c = pts[a].mean(0)[None]
        # translation-only path comparison of centroids after one rigid world alignment (body offset absorbed by a constant)
        A = np.stack([ap(PW[a][k], c)[0] for k in range(Tn)]); B = np.stack([GT[b][k][:3, 3] for k in range(Tn)])
        W = kabsch(A, B); e = np.linalg.norm(ap(W, A) - B, axis=1)
        out[f'ours {a} vs mocap {b}'] = round(1000 * float(np.median(e)), 1)
print(json.dumps(out, indent=0))
