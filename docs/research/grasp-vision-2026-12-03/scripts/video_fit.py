"""Ground-truth-free "fit to video" score of one object track (step 3, step3_prereg.md, H-mt2). Runs on the GPU box,
where the FoundationStereo depth cache lives (1600 x 1000 float32 per frame, too large to move).

Per object and every STEP-th frame:
- render our mesh's depth at our pose (perc2's rectified left camera KR) at half resolution: a z-buffer of 200,000
  surface samples (numpy only; open3d needs libEGL, which the box may lack);
- compare with our stereo depth at the same pixels (nearest half-resolution sample);
- VISIBLE pixel: rendered, stereo depth valid, and stereo depth >= rendered - 2 cm (nothing, e.g. a hand, in front);
- INLIER: visible and |stereo - rendered| <= 1 cm.
Frame score = inliers / visible pixels (nan if < 50 visible pixels). Object score = median over frames.
A mesh larger than the object, or a wrong pose, renders over background, which shows up as deeper stereo depth: low
score. A mesh smaller than the object is not penalised (no mask). Reads no ground truth.
Usage: python video_fit.py EP PERC_DIR MESH_DIR OUT.json [STEP=3]   (calibration: $CALIB, default /content/t3/calib.json;
VF_FRAMES=1 also writes each object's per-frame scores)"""
import json
import sys

import cv2
import numpy as np
import os
import trimesh

ep, pdir, mdir, out = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
STEP = int(sys.argv[5]) if len(sys.argv) > 5 else 3
C = json.load(open(os.environ.get('CALIB', '/content/t3/calib.json'))); cam = C['cameras']     # rectification exactly as perc2.py
sp = [p for p in C['stereo_pairs'] if p['camera'] == 'ego'][0]
K_ = lambda n: np.array(cam[n]['intrinsic_matrix'], float)     # noqa: E731
D_ = lambda n: np.array(cam[n]['distortion_coefficients'], float)     # noqa: E731
E = np.array(sp['left_to_right'], float)
SZ, RSZ = (1280, 800), (1600, 1000)
R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(K_('ego_cam_c'), D_('ego_cam_c'), K_('ego_cam_b'), D_('ego_cam_b'), SZ,
                                            E[:3, :3].copy(), E[:3, 3].reshape(3, 1).copy(), alpha=0, newImageSize=RSZ,
                                            flags=cv2.CALIB_ZERO_DISPARITY)
KR = P1[:3, :3].copy()
K2 = KR.copy(); K2[:2] *= 0.5
W2, H2 = RSZ[0] // 2, RSZ[1] // 2
P = np.load(f'{pdir}/poses.npz')
depth = np.load(f'{pdir}/depths_fs0.5.npy', mmap_mode='r')
names = [k[6:] for k in P.files if k.startswith('cam_T_')]
res = {}


def render(pts, Tk):
    X = pts @ Tk[:3, :3].T + Tk[:3, 3]
    X = X[X[:, 2] > 0.05]
    iu = np.floor(K2[0, 0] * X[:, 0] / X[:, 2] + K2[0, 2]).astype(int)
    iv = np.floor(K2[1, 1] * X[:, 1] / X[:, 2] + K2[1, 2]).astype(int)
    ok = (iu >= 0) & (iu < W2) & (iv >= 0) & (iv < H2)
    zb = np.full(H2 * W2, np.inf)
    np.minimum.at(zb, iv[ok] * W2 + iu[ok], X[ok, 2])
    return zb.reshape(H2, W2)


for n in names:
    m = trimesh.load(f'{mdir}/{n}.glb', force='mesh')
    pts = np.asarray(trimesh.sample.sample_surface(m, 200_000, seed=0)[0])
    T = P[f'cam_T_{n}']
    fr = []
    for k in range(0, min(len(T), len(depth)), STEP):
        t = render(pts, T[k])
        hit = np.isfinite(t)
        if hit.sum() < 50:
            fr.append(float('nan'))
            continue
        z = np.asarray(depth[k])[1::2, 1::2][:H2, :W2]
        vis = hit & (z > 0) & (z >= t - 0.02)
        nv = int(vis.sum())
        fr.append(float((np.abs(z - t) <= 0.01)[vis].sum() / nv) if nv >= 50 else float('nan'))
    fr = np.array(fr)
    res[n] = {'score': float(np.nanmedian(fr)) if np.isfinite(fr).any() else None,
              'p10': float(np.nanpercentile(fr, 10)) if np.isfinite(fr).any() else None,
              'frames': int(np.isfinite(fr).sum()), 'step': STEP}
    if os.environ.get('VF_FRAMES') == '1':          # N1g (2026-12-05): per-frame scores [frame, score or None] as well
        res[n]['per_frame'] = [[k, None if not np.isfinite(v) else round(float(v), 4)] for k, v in zip(range(0, min(len(T), len(depth)), STEP), fr)]
json.dump({'episode': ep, 'mesh_dir': mdir, 'objects': res}, open(out, 'w'), indent=1)
print(json.dumps(res))
