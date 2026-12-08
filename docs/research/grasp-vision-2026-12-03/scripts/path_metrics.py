"""Path error of one object track against mocap, with a centroid term (step A, 2026-12-05; owner go-ahead 07:1x UTC).

Why: ADD-S (mean nearest-point distance) cannot see a track sliding along an object's own symmetry axis. On 5 Dec
the episode 11 blue cup slid 25-47 mm up into a stacked cup while ADD-S reported 8.7 mm
(results/meshtrack-20261204-3c18f06/README.md, section 5). BOP's MSSD / MSPD handle this with explicit symmetry sets.
For objects whose symmetry is a rotation about one axis, ADD-S plus the centroid error gives the same protection, since
a slide along the axis moves the centroid and a turn about the axis does not.

Definitions (ground-truth side only; inference never imports this):
- W (mocap world <- our world) and X (constant body offset) by alternating Kabsch over all frames
  (pressure_map.align_WX, unchanged).
- Per frame k: adds_mm[k] = ADD-S of the 300 scan points; centre_mm[k] = distance between the scan centroid carried by
  our pose (W PW_k X) and by mocap (GT_k).
- tracked_adds (the old label): median(adds_mm) <= 20.
- tracked (the new label): median(adds_mm) <= 20 AND centre_mm > 20 in at most 10 % of frames.
- bad frame: adds_mm > 20 or centre_mm > 20. Used to drop frames from per-frame analyses."""
import numpy as np
from scipy.spatial import cKDTree

from pressure_map import align_WX, apply

LIM_MM, FRAC = 20.0, 0.10


def path_errors(PW, GT, pts):
    """PW, GT: (T, 4, 4) our world-from-object and mocap world-from-object; pts: (N, 3) scan points in the scan frame.
    Returns W, X, adds_mm (T,), centre_mm (T,)."""
    W, X, _ = align_WX(PW, GT, pts)
    c = pts.mean(0, keepdims=True)
    adds = np.array([cKDTree(apply(GT[k], pts)).query(apply(W @ PW[k] @ X, pts))[0].mean() for k in range(len(PW))])
    cen = np.array([np.linalg.norm(apply(W @ PW[k] @ X, c) - apply(GT[k], c)) for k in range(len(PW))])
    return W, X, 1000 * adds, 1000 * cen


def summary(adds_mm, centre_mm):
    adds_mm, centre_mm = np.asarray(adds_mm), np.asarray(centre_mm)
    over = float(np.mean(centre_mm > LIM_MM))
    med = float(np.median(adds_mm))
    bad = (adds_mm > LIM_MM) | (centre_mm > LIM_MM)
    return {'adds_median_mm': round(med, 2), 'adds_p90_mm': round(float(np.percentile(adds_mm, 90)), 2),
            'centre_median_mm': round(float(np.median(centre_mm)), 2),
            'centre_p90_mm': round(float(np.percentile(centre_mm, 90)), 2),
            'centre_max_mm': round(float(centre_mm.max()), 1),
            'centre_frac_over_20mm': round(over, 3),
            'tracked_adds': bool(med <= LIM_MM),
            'tracked': bool(med <= LIM_MM and over <= FRAC),
            'bad_frames': [int(k) for k in np.flatnonzero(bad)], 'frames': int(len(adds_mm))}
