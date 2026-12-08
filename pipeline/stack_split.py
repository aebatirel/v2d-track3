"""Depth-ordered split of a detection proposal (N1c / N1d, 2026-12-05; docs/research/grasp-vision-2026-12-03/
results/n1d-20261205/). GT-free: drop the pixels of a proposal that other objects explain at their tracked poses, unless
the measured depth lies >= tau in front of them. Rendering at 1/scale resolution by splatting surface samples into a
z-buffer, silhouette grown by 1 px (nearest depth), as in scripts/n1c_split.py / n1d_prep.py."""
import numpy as np
from scipy.ndimage import grey_erosion


def zbuf(pts_cam, K, shape):
    Z = np.full(shape, np.inf)
    z = pts_cam[:, 2]; ok = z > 0
    uv = (pts_cam[ok] @ K.T)[:, :2] / z[ok, None]
    u, v = np.floor(uv[:, 0]).astype(int), np.floor(uv[:, 1]).astype(int)
    k = (u >= 0) & (u < shape[1]) & (v >= 0) & (v < shape[0])
    np.minimum.at(Z, (v[k], u[k]), z[ok][k])
    return Z


def drop_map(others_cam, depth, K, tau=0.02, scale=4):
    """others_cam: list of (n, 3) surface samples of the other objects in the camera frame. depth: full-resolution
    depth (H, W). Returns a full-resolution bool map of the pixels to drop."""
    H, W = depth.shape
    Kq = K.copy(); Kq[:2] /= scale
    shp = ((H + scale - 1) // scale, (W + scale - 1) // scale)
    Z = np.full(shp, np.inf)
    for p in others_cam:
        Z = np.minimum(Z, zbuf(p, Kq, shp))
    Zg = grey_erosion(np.where(np.isfinite(Z), Z, 1e9), size=3)
    sil = Zg < 1e8
    Dq = depth[::scale, ::scale]
    front = (Dq > 0) & np.isfinite(Dq) & (Dq < Zg - tau)
    drop = sil & ~front
    return np.kron(drop, np.ones((scale, scale), bool))[:H, :W]
