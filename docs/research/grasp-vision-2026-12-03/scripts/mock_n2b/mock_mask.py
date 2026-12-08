"""Mock test of perc2.py's MASK_OTHERS block: the exact source block exec'd with a stub tracker (track_one returns the
pose it was last set to, so the second pass must reproduce the first pass where nothing is implausible) on ep 11's real
depth, intrinsics and first-pass poses (frames 0-40)."""
import os, sys, time, json, numpy as np, trimesh
sys.path.insert(0, '/home/user/v2d-track3/pipeline'); sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts')
from n1b_posthoc import rect_K
G = sys.argv[1]
src = open('/home/user/v2d-track3/pipeline/perc2.py').read()
blk = src[src.index('MASK_OTHERS, MASK_MARGIN ='):src.index('if HAND_RECOVER:\n    import stack_split')]
os.environ['MASK_OTHERS'] = '1'
P = np.load(G + '/n1f/dl/runs/20261205-n1f-54eb9c4/results/n1f/ep11/poses.npz')
N = 41; names = ['blue_cup', 'beige_cup']
class Est:
    def __init__(s, n): s.n, s.last, s.calls = n, None, 0
    def track_one(s, rgb, depth, K, iteration):
        s.calls += 1; s.k += 1; assert depth.dtype == np.float32 and depth.shape == (1000, 1600)
        X = P[f'cam_T_{s.n}'][s.k].astype(float)            # stub: the first-pass pose of the frame being tracked
        return X + 1 if (s.n, s.k) in bad else X            # an implausible pose on the marked frame
def set_last(est, X): est.last = X; est.k = int(np.argmin([np.abs(P[f'cam_T_{est.n}'][j] - X).max() for j in range(N)]))
bad = {('blue_cup', 20)}                                     # one implausible frame -> fallback to the first-pass pose
def plausible(n, X, i): return not np.allclose(X, P[f'cam_T_{n}'][i] + 1)
env = dict(os=os, np=np, trimesh=trimesh, time=time, names=names, N=N, KR=rect_K(G + '/t3/track_3/public/meta/camera_calibration.json'),
           depths=np.load(G + '/n2b/depth/cache/depth/public/ep11/depths_fs0.5.npy', mmap_mode='r'),
           poses={n: P[f'cam_T_{n}'][:N].astype(float) for n in names}, ests={n: Est(n) for n in names},
           meshes={n: trimesh.load(f'/home/user/v2d-track3/meshes/library_v2/{n}.glb', force='mesh') for n in names},
           W_C=P['world_T_cam'][:N].astype(float), rgb=lambda x: x, rc=[None] * N, TRACK_ITERS=2, TRACK_GUARD=True,
           set_last=set_last, plausible=plausible, log=lambda *a: print(*a), GLOG={})
t = time.time(); exec(blk, env); dt = time.time() - t
for n in names:
    d = np.abs(env['poses'][n] - P[f'cam_T_{n}'][:N]).max()
    print(n, 'max diff vs first pass', d, 'calls', env['ests'][n].calls)
    assert d < 1e-9 and env['ests'][n].calls == N - 1
print('GLOG', json.dumps(env['GLOG']))
assert env['GLOG']['mask_others']['blue_cup']['fallback_first_pass'] == 1
print('PASS; %.2f s per object-frame (CPU)' % (dt / (2 * (N - 1))))
