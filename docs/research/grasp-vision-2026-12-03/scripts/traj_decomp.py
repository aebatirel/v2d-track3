"""Diagnostic (after inference; ground truth read only here): split object-track error into
(i) what the step-1/fit scorer saw (one world alignment from the first 10 all-rest frames, shared by the objects),
(ii) per-object world alignment W (Kabsch over all frames), (iii) per-object W plus a constant body-frame offset X
(alternating Kabsch): what remains is the time-varying trajectory error, independent of the mesh frame.
Usage: traj_decomp.py GT_ROOT MESH_ROOT POSES_NPZ EP"""
import sys, numpy as np, pyarrow.parquet as pq, trimesh
from scipy.spatial.transform import Rotation as R
gt_root, mesh_root, poses, ep = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
def T_of(p):
    T = np.eye(4); T[:3, 3] = p[:3]; T[:3, :3] = R.from_quat([p[4], p[5], p[6], p[3]]).as_matrix(); return T
def kabsch(A, B):  # 4x4 G with G A ~ B
    ca, cb = A.mean(0), B.mean(0); U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]); Rm = Vt.T @ D @ U.T
    G = np.eye(4); G[:3, :3] = Rm; G[:3, 3] = cb - Rm @ ca; return G
ap = lambda T, X: X @ T[:3, :3].T + T[:3, 3]
P = np.load(poses); names = [k[6:] for k in P.files if k.startswith('cam_T_')]
rows = pq.read_table(f'{gt_root}/data/chunk-000/episode_{ep:06d}.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
Tn = min(len(P['world_T_cam']), len(rows))
GT = {n: np.stack([T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows[:Tn]]) for n in names}
PW = {n: np.stack([P['world_T_cam'][k] @ P[f'cam_T_{n}'][k] for k in range(Tn)]) for n in names}
pts = {}
for n in names:
    import glob; f = sorted(glob.glob(f'{mesh_root}/{n}/*.glb'))[0]
    pts[n] = np.asarray(trimesh.sample.sample_surface(trimesh.load(f, force='mesh'), 500, seed=0)[0])
sp = np.stack([np.r_[np.inf, np.linalg.norm(np.diff(GT[n][:, :3, 3], axis=0), axis=1) * 20.25] for n in names], 1)
rest = [k for k in range(1, Tn) if (sp[k] < 0.01).all()][:10] or [0]
G = kabsch(np.concatenate([ap(PW[n][k], pts[n]) for k in rest for n in names]), np.concatenate([ap(GT[n][k], pts[n]) for k in rest for n in names]))
out = {}
for n in names:
    err = lambda W, X: np.array([np.linalg.norm(ap(W @ PW[n][k] @ X, pts[n]) - ap(GT[n][k], pts[n]), axis=1).mean() for k in range(Tn)])
    e1 = err(G, np.eye(4))
    W = kabsch(np.concatenate([ap(PW[n][k], pts[n]) for k in range(Tn)]), np.concatenate([ap(GT[n][k], pts[n]) for k in range(Tn)]))
    e2 = err(W, np.eye(4))
    X = np.eye(4)
    for it in range(30):
        W = kabsch(np.concatenate([ap(PW[n][k] @ X, pts[n]) for k in range(Tn)]), np.concatenate([ap(GT[n][k], pts[n]) for k in range(Tn)]))
        # body frame: X p ~ (W PW_k)^-1 GT_k p
        X = kabsch(np.concatenate([pts[n]] * Tn), np.concatenate([ap(np.linalg.inv(W @ PW[n][k]) @ GT[n][k], pts[n]) for k in range(Tn)]))
    e3 = err(W, X)
    from scipy.spatial import cKDTree
    def adds(W, X):  # symmetric (ADD-S): our posed points to the nearest mocap-posed point
        return np.array([cKDTree(ap(GT[n][k], pts[n])).query(ap(W @ PW[n][k] @ X, pts[n]))[0].mean() for k in range(Tn)])
    s1, s3 = adds(G, np.eye(4)), adds(W, X)
    ang = np.degrees(np.linalg.norm(R.from_matrix(X[:3, :3]).as_rotvec())); off = 1000 * np.linalg.norm(X[:3, 3])
    print(f'ep{ep} {n:18s} frames {Tn}  scorer {1000*np.median(e1):6.1f}  objW {1000*np.median(e2):6.1f}  objW+X {1000*np.median(e3):6.1f} '
          f'(p90 {1000*np.percentile(e3,90):6.1f})  X: {ang:5.1f} deg {off:5.1f} mm | ADD-S scorer {1000*np.median(s1):6.1f} W+X {1000*np.median(s3):5.1f} p90 {1000*np.percentile(s3,90):5.1f}')
