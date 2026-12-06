"""N1d box script (stepN1d_prereg.md): FoundationPose registration of raw wooden_piece_1's dumped proposals on ep 23 in
four arms. GT-free (no mocap is read). Masks come from n1d_prep.py at 1/4 resolution, upsampled x4 (nearest).
  A: unsplit mask, full depth           (merged proposals only; control: should reproduce the N1b dump)
  B: split mask, full depth             (merged proposals only; mask-only split)
  C: split mask, depth zeroed outside   (proposals with a non-empty split; the hypothesis)
  D: unsplit mask, depth zeroed outside (all proposals)
FoundationPose as in pipeline/perc2.py: gray vertex colours, KR of the rectified camera c, register(iteration=REG_ITERS=5).
Env: EP (23), MASKS (n1d_masks.npz), DEPTH (depths_fs0.5.npy, perc2's cache), MESH (library_v2/wooden_piece_1.glb),
OUT (directory), T3 (/content/t3: calib.json, v/ep<EP>_c.mp4), FP (/content/FoundationPose), MOCK=1 for a CPU plumbing
test without FoundationPose (poses = identity).
Output: OUT/n1d_poses.npz: frame, rank, prop, arm, pose (4x4, camera c rectified), sec, valid_px."""
import json
import os
import sys
import time

import cv2
import numpy as np
import trimesh

EP = int(os.environ.get('EP', 23))
T3, OUT, FP = os.environ.get('T3', '/content/t3'), os.environ['OUT'], os.environ.get('FP', '/content/FoundationPose')
MOCK = os.environ.get('MOCK', '0') == '1'
REG_ITERS = int(os.environ.get('REG_ITERS', 5))
os.makedirs(OUT, exist_ok=True)
t_all = time.time()


def log(*a):
    print(f'[{time.time() - t_all:7.1f}s]', *a, flush=True)


# ---- rectification exactly as pipeline/perc2.py ----
C = json.load(open(f'{T3}/calib.json')); cam = C['cameras']
sp = [p for p in C['stereo_pairs'] if p['camera'] == 'ego'][0]
K_ = lambda n: np.array(cam[n]['intrinsic_matrix'], float)  # noqa: E731
D_ = lambda n: np.array(cam[n]['distortion_coefficients'], float)  # noqa: E731
Kc, dc, Kb, db = K_('ego_cam_c'), D_('ego_cam_c'), K_('ego_cam_b'), D_('ego_cam_b')
E = np.array(sp['left_to_right'], float); R, T = E[:3, :3].copy(), E[:3, 3].reshape(3, 1).copy()
SZ, RSZ = (1280, 800), (1600, 1000)
R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(Kc, dc, Kb, db, SZ, R, T, alpha=0, newImageSize=RSZ, flags=cv2.CALIB_ZERO_DISPARITY)
MC = cv2.initUndistortRectifyMap(Kc, dc, R1, P1, RSZ, cv2.CV_32FC1)
KR = P1[:3, :3].copy()

A = np.load(os.environ['MASKS'])
H4, W4 = (int(x) for x in A['shape4'])
need = sorted({int(f) for f in A['frame']})
cap = cv2.VideoCapture(f'{T3}/v/ep{EP}_c.mp4'); rc = {}; i = 0
while i <= need[-1]:
    ok, fr = cap.read()
    if not ok:
        break
    if i in need:
        rc[i] = cv2.remap(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), MC[0], MC[1], cv2.INTER_LINEAR)
    i += 1
assert all(f in rc for f in need), 'video too short'
rgb = lambda g: np.repeat(g[..., None], 3, 2)  # noqa: E731
DEPTH = np.load(os.environ['DEPTH'], mmap_mode='r')
log('frames', len(rc), 'depth', DEPTH.shape, 'proposals', len(A['frame']))
up = lambda packed: np.kron(np.unpackbits(packed)[:H4 * W4].reshape(H4, W4), np.ones((4, 4), np.uint8)).astype(bool)  # noqa: E731

# ---- FoundationPose as in perc2 ----
m = trimesh.load(os.environ['MESH'], force='mesh')
try:
    m.visual = m.visual.to_color()
except Exception as e:
    log('to_color failed', e)
vc = np.asarray(m.visual.vertex_colors).copy()
vc[:, :3] = (0.299 * vc[:, 0] + 0.587 * vc[:, 1] + 0.114 * vc[:, 2]).astype(np.uint8)[:, None]
m.visual.vertex_colors = vc
if not MOCK:
    os.environ.setdefault('TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD', '1')
    os.chdir(FP); sys.path.insert(0, FP)
    import nvdiffrast.torch as dr  # noqa: E402
    from estimater import FoundationPose, PoseRefinePredictor, ScorePredictor  # noqa: E402
    est = FoundationPose(model_pts=m.vertices, model_normals=m.vertex_normals, mesh=m, scorer=ScorePredictor(),
                         refiner=PoseRefinePredictor(), debug_dir=f'{OUT}/dbg', debug=0, glctx=dr.RasterizeCudaContext())
    register = lambda img, dep, mask: est.register(K=KR, rgb=img, depth=dep, ob_mask=mask, iteration=REG_ITERS)  # noqa: E731
else:
    register = lambda img, dep, mask: np.eye(4)  # noqa: E731

jobs = []
for k in range(len(A['frame'])):
    if A['merged'][k]:
        jobs += [(k, 'A'), (k, 'B')]
    if A['split_ok'][k]:
        jobs.append((k, 'C'))
    jobs.append((k, 'D'))
log('registrations', len(jobs), {a: sum(j[1] == a for j in jobs) for a in 'ABCD'})
res = {x: [] for x in ('frame', 'rank', 'prop', 'arm', 'pose', 'sec', 'valid_px')}
for n, (k, arm) in enumerate(jobs):
    f = int(A['frame'][k])
    mask = up(A['split'][k] if arm in 'BC' else A['unsplit'][k])
    dep = np.asarray(DEPTH[f], np.float32)
    if arm in 'CD':
        dep = np.where(mask, dep, 0).astype(np.float32)
    t0 = time.time()
    pose = np.asarray(register(rgb(rc[f]), dep, mask), float)
    for x, v in (('frame', f), ('rank', int(A['rank'][k])), ('prop', int(A['prop'][k])), ('arm', arm), ('pose', pose.astype(np.float32)),
                 ('sec', time.time() - t0), ('valid_px', int((mask & (dep > 0)).sum()))):
        res[x].append(v)
    if n % 25 == 0 or n == len(jobs) - 1:
        log(f'{n + 1}/{len(jobs)} f{f} rank {int(A["rank"][k])} arm {arm} {time.time() - t0:.2f}s')
        np.savez(f'{OUT}/n1d_poses.npz', **{x: np.array(v) for x, v in res.items()})   # partial save (watchdog progress)
np.savez(f'{OUT}/n1d_poses.npz', **{x: np.array(v) for x, v in res.items()})
log('done', len(jobs), 'registrations, median %.2f s' % float(np.median(res['sec'])))
