# Post-hoc diagnosis of the N1 hand-guard run (ep 23), 2026-12-05 ~13:07 UTC. Diagnostic side (mocap).
# Usage: python hg_posthoc.py DATA_ROOT RUN_DIR (DATA_ROOT holds t3/, t3mesh/ and the G1 hands under hc/in/runs/...)
"""Post-hoc: (a) both arms' board-2 errors under the common world alignment (from board 1); (b) the grip point in the
board's own frame (nearest board surface point to the right hand's joints, OUR pose and OUR mesh, no mocap) at the hold
frames and at the accepted re-detections. Physical board 2 = perc2's raw wooden_piece_1 (identity_fix: swapped, Rx)."""
import sys, json, numpy as np, pyarrow.parquet as pq, trimesh
sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts')
from pressure_map import align_WX, apply
from score_c1_mano import T_of
from scipy.spatial import cKDTree
G, R = sys.argv[1], sys.argv[2]
rows = pq.read_table(f'{G}/t3/track_3/public/data/chunk-000/episode_000023.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
H = np.load(f'{G}/hc/in/runs/20261025-g1-022fece/refs/perc2m/ep23/hands.npz'); J, M = H['joints_right'], H['measured_right']
sc = lambda n: np.asarray(trimesh.sample.sample_surface(trimesh.load(f'{G}/t3mesh/track_3/public/mesh/{n}/{n}_visual.glb', force='mesh'), 300, seed=0)[0])
P = {a: np.load(f'{R}/results/handguard/{a}/ep23/poses.npz') for a in ('off', 'on')}
T = len(P['off']['world_T_cam'])
GT = {n: np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]]) for n in ('wooden_piece_1', 'wooden_piece_2')}
PWf = lambda a, n, src='poses': np.stack([P[a]['world_T_cam'][k].astype(float) @ P[a][f'cam_T_{n}'][k].astype(float) for k in range(T)])
p1 = sc('wooden_piece_1'); p2 = sc('wooden_piece_2'); c2 = p2.mean(0, keepdims=True)
W, _, _ = align_WX(PWf('off', 'wooden_piece_1'), GT['wooden_piece_1'], p1); Wi = np.linalg.inv(W)
from scipy.spatial.transform import Rotation as Rot
out = {}
for a in ('off', 'on'):
    PW = PWf(a, 'wooden_piece_2')
    Xs = [np.linalg.inv(PW[k]) @ Wi @ GT['wooden_piece_2'][k] for k in range(100)]
    X = np.eye(4); X[:3, :3] = Rot.from_matrix(np.stack([x[:3, :3] for x in Xs])).mean().as_matrix(); X[:3, 3] = np.median([x[:3, 3] for x in Xs], 0)
    e = np.array([np.linalg.norm(apply(W @ PW[k] @ X, c2) - apply(GT['wooden_piece_2'][k], c2)) * 1000 for k in range(T)])
    out[a] = {'all_median_mm': round(float(np.median(e)), 1), 'all_share_over_20': round(float(np.mean(e > 20)), 3),
              'f146_244_median_mm': round(float(np.median(e[146:245])), 1), 'f146_244_share_over_20': round(float(np.mean(e[146:245] > 20)), 3),
              'frames_over_20': int((e > 20).sum())}
print('common-W board-2 centroid error:', json.dumps(out))
# (b) grip point in our board frame, our raw track (perc2 name wooden_piece_1 = physical board 2), our library mesh
lib = np.asarray(trimesh.sample.sample_surface(trimesh.load('/home/user/v2d-track3/meshes/library_v2/wooden_piece_1.glb', force='mesh'), 2000, seed=0)[0])
print('board extents (lib, m):', np.round(lib.max(0) - lib.min(0), 3))
A = np.load(f'{R}/results/handguard/on/ep23/poses_as_tracked.npz')
for k in (130, 136, 140, 143, 146, 149, 150, 154, 155, 197, 198, 217, 225, 245, 260):
    if not M[k]: print(k, 'hand unmeasured'); continue
    Mx = A['world_T_cam'][k].astype(float) @ A['cam_T_wooden_piece_1'][k].astype(float)
    Jo = apply(np.linalg.inv(Mx), J[k].astype(float))        # hand joints in the board frame
    d, i = cKDTree(lib).query(Jo)
    g = lib[i[np.argmin(d)]]
    print(k, 'grip point (board frame, cm):', np.round(100 * g, 1), ' min d cm', round(100 * float(d.min()), 1), ' palm in board frame cm', np.round(100 * Jo[0], 1))
