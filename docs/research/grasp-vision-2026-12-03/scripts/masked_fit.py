"""Step C, CPU side (2026-12-05; stepC_prereg.md): the MASKED fit-to-video score of object tracks. Reads no ground
truth: our tracks, our meshes, the calibration, and the SAM2 masks of mask_video.py.

Per track (one arm, one episode) and every STEP-th stereo frame k:
- Render every object of the track jointly into camera a at the mask scale. Use RENDER_PTS surface samples per object,
  posed by cam_T_<object>[k] in perc2's rectified left camera, carried to camera a by det_rules.make_cam (rectified ->
  raw c -> camera a, with camera a's distortion). A shared z-buffer handles mutual occlusion: each pixel goes to the
  nearest object.
- The visible silhouette S_o of object o: its pixels, closed with a 5 x 5 kernel (fills splat holes).
- The mask M_o: the SAM2 mask of o on camera-a frame k + A_OFFSET.
- Frame IoU_o = |S_o and M_o| / |S_o or M_o|. It is 0 if exactly one of the two is empty, and skipped (nan) if both
  are.
Object score masked_iou = median of the frame IoUs (None if no frame counts). Reported with p10 and the frame count.
A mesh smaller or larger than the object, or a wrong pose, lowers the IoU. A hand in front of the object lowers it
for every arm alike. The output also keeps the per-frame IoUs (per_frame: k, iou), which step B uses.
Usage: python masked_fit.py TRACKS.json MASK_ROOT CALIB.json OUT.json [STEP=3]
  TRACKS.json: list of {"arm", "episode", "poses", "mesh_dir"}; MASK_ROOT/ep<N>/masks.npz."""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'pipeline'))
import det_rules  # noqa: E402

RENDER_PTS = 200_000
KERNEL = np.ones((5, 5), np.uint8)


def rectify_R1(calib):
    C = json.load(open(calib)); cam = C['cameras']
    sp = [p for p in C['stereo_pairs'] if p['camera'] == 'ego'][0]
    K_ = lambda n: np.array(cam[n]['intrinsic_matrix'], float)  # noqa: E731
    D_ = lambda n: np.array(cam[n]['distortion_coefficients'], float)  # noqa: E731
    E = np.array(sp['left_to_right'], float)
    R1 = cv2.stereoRectify(K_('ego_cam_c'), D_('ego_cam_c'), K_('ego_cam_b'), D_('ego_cam_b'), (1280, 800),
                           E[:3, :3].copy(), E[:3, 3].reshape(3, 1).copy(), alpha=0, newImageSize=(1600, 1000),
                           flags=cv2.CALIB_ZERO_DISPARITY)[0]
    return R1


def silhouettes(cam, objs, poses_k, scale, H, W):
    """objs: {name: (N,3) points}; poses_k: {name: 4x4 cam_T_obj}. Returns {name: bool (H, W)} visible silhouettes."""
    pix, zz, ids = [], [], []
    names = list(objs)
    for i, n in enumerate(names):
        X = objs[n] @ poses_k[n][:3, :3].T + poses_k[n][:3, 3]
        uv, ok = cam(X)
        Xa_z = cam.depth(X)
        ok &= np.isfinite(uv).all(1)
        u = np.floor(uv[ok, 0] * scale).astype(int); v = np.floor(uv[ok, 1] * scale).astype(int)
        good = (u >= 0) & (u < W) & (v >= 0) & (v < H)
        pix.append(v[good] * W + u[good]); zz.append(Xa_z[ok][good]); ids.append(np.full(good.sum(), i))
    pix, zz, ids = np.concatenate(pix), np.concatenate(zz), np.concatenate(ids)
    order = np.lexsort((zz, pix))
    pix, ids = pix[order], ids[order]
    first = np.r_[True, pix[1:] != pix[:-1]]
    lab = np.full(H * W, -1)
    lab[pix[first]] = ids[first]
    lab = lab.reshape(H, W)
    return {n: cv2.morphologyEx((lab == i).astype(np.uint8), cv2.MORPH_CLOSE, KERNEL).astype(bool) for i, n in enumerate(names)}


def make_cam(calib, R1):
    """det_rules.make_cam plus the camera-a depth of each point (for the z-buffer)."""
    cam = det_rules.make_cam(calib, R1)
    C = json.load(open(calib))['cameras']
    ext = lambda n: np.array(C[n]['extrinsics_to_stereo_left'], float)  # noqa: E731
    T_a_c = np.linalg.inv(ext('ego_cam_a')) @ ext('ego_cam_c')
    cam.depth = lambda X: ((X @ R1) @ T_a_c[:3, :3].T + T_a_c[:3, 3])[:, 2]
    return cam


def main():
    tracks, mroot, calib, out = json.load(open(sys.argv[1])), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
    step = int(sys.argv[5]) if len(sys.argv) > 5 else 3
    cam = make_cam(calib, rectify_R1(calib))
    pts_cache, res = {}, []
    for t in tracks:
        mz = mroot / f"ep{t['episode']}" / 'masks.npz'
        if not mz.exists():
            print('no masks for', t['episode'], flush=True)
            continue
        Z = np.load(mz)
        shp = tuple(Z['shape']); mnames = [str(x) for x in Z['names']]; scale = float(Z['scale'])
        Mb = Z['masks']
        P = np.load(t['poses'])
        names = [k[6:] for k in P.files if k.startswith('cam_T_')]
        objs = {}
        for n in names:
            key = (t['mesh_dir'], n)
            if key not in pts_cache:
                m = trimesh.load(Path(t['mesh_dir']) / f'{n}.glb', force='mesh')
                pts_cache[key] = np.asarray(trimesh.sample.sample_surface(m, RENDER_PTS, seed=0)[0])
            objs[n] = pts_cache[key]
        Tn = min(len(P[f'cam_T_{names[0]}']), shp[0])
        fr = {n: [] for n in names}
        ks = list(range(0, Tn, step))
        for k in ks:
            S = silhouettes(cam, objs, {n: P[f'cam_T_{n}'][k].astype(float) for n in names}, scale, shp[2], shp[3])
            for n in names:
                M = np.unpackbits(Mb[k, mnames.index(n)], axis=-1, count=shp[3]).astype(bool)
                a, b = S[n].sum(), M.sum()
                if a == 0 and b == 0:
                    fr[n].append(np.nan)
                else:
                    fr[n].append(float((S[n] & M).sum() / (S[n] | M).sum()))
        for n in names:
            f = np.array(fr[n])
            ok = np.isfinite(f)
            r = {'arm': t['arm'], 'episode': t['episode'], 'object': n,
                 'masked_iou': round(float(np.median(f[ok])), 4) if ok.any() else None,
                 'p10': round(float(np.percentile(f[ok], 10)), 4) if ok.any() else None, 'frames': int(ok.sum()),
                 'step': step}
            print(json.dumps(r), flush=True)
            r['per_frame'] = {'k': ks, 'iou': [None if not np.isfinite(x) else round(float(x), 4) for x in f]}
            res.append(r)
    json.dump({'definitions': __doc__.split('Usage:')[0], 'tracks': res}, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
