"""Articulated, stereo-anchored hand fit to a tracked object (components.md §5 rank 1). CPU (torch). Library.

Written 2026-12-04, developed on dev episodes 18 / 24 / 39 only.

Hand model: "delta skinning" of the WiLoR MANO output. WiLoR gives, per detection, the posed 778 vertices and the 21
joints. The 16 MANO joints are among the 21 (OpenPose order), and the 5 fingertips are the vertices 744 / 320 / 443 /
554 / 671 (checked: distance 0). The MANO skinning weights come from mano_aux.npz (MANO-derived; never in git). The
fit changes the posed hand by:
  - a root rotation r0 about the wrist and a translation t;
  - a rotation per finger joint, in a local basis (flexion, abduction, twist) built from the posed joints: twist =
    the bone towards the child joint (or the tip), flexion = palm normal x twist, abduction = twist x flexion.
Joint j's segment moves rigidly: M_j(x) = Q_j (x - J_j) + J'_j, Q_j = Q_parent exp(theta_j), J'_j = M_parent(J_j);
vertices are blended with the skinning weights (linear blend skinning relative to the WiLoR pose; MANO's pose
corrective shapes are ignored, fine for small changes). The model file itself is not needed.

Fit of one hold (all its matched frames together), in OUR perceived object frame. Terms:
  2d    MediaPipe 2-D keypoints of cam_a (frames where MediaPipe measured the hand): Huber on the pixel distance of the
        21 projected joints (undistorted, pinhole);
  3d    our stereo 21 joints (frames with stereo depth): Huber, weak (they are MediaPipe's own hand shape fitted to
        depth, so the finger articulation in them is not measured);
  pen   no vertex deeper than 2 mm inside the scan (signed distance by the nearest surface sample's normal);
  con   vertices within PULL_MM of the surface at the current iterate are pulled to within 2 mm of it; cfg
        'pull_verts' (GC2, 2026-12-07; bool per MANO vertex, default None = all vertices) limits which vertices may be
        pulled, as ObMan's attraction is limited to frequent-contact regions (Hasson et al. 2019);
  temp  during a hold the hand is nearly still on the object: joint positions change little between consecutive frames;
  cap   (optional, tcap_mm) in frames with stereo depth the translation stays within tcap_mm of the start (added on
        dev 2026-12-04: on episode 24, whose object track is 15-18 cm off, the hand was dragged ~14 cm along the
        camera ray onto the wrong surface);
  prior rotations stay small (flexion loose, abduction and twist tight; thumb looser), root rotation and translation
        bounded.
No ground truth is read here."""
import cv2
import numpy as np
import torch
import trimesh
from scipy.spatial import cKDTree

PARENT = [-1, 0, 1, 2, 0, 4, 5, 0, 7, 8, 0, 10, 11, 0, 13, 14]
OP_OF_MANO = [0, 5, 6, 7, 9, 10, 11, 17, 18, 19, 13, 14, 15, 1, 2, 3]   # MANO joint -> index in the 21 (OpenPose)
TIP_OP = {15: 4, 3: 8, 6: 12, 12: 16, 9: 20}                           # distal MANO joint -> fingertip (OpenPose)
TIP_VERT = {4: 744, 8: 320, 12: 443, 16: 554, 20: 671}                 # fingertip (OpenPose) -> MANO vertex
THUMB = (13, 14, 15)

DEFAULTS = dict(w2d=1.0, w3d=0.3, wpen=10.0, wcon=1.0, wtemp=1.0, wprior=1.0, sigma_px=8.0, sigma_3d=0.02,
                pull_mm=15.0, tol_mm=2.0, sig_temp=0.005, sig_flex=0.6, sig_abd=0.15, sig_twist=0.08,
                sig_thumb=0.4, sig_root=0.3, sig_t=0.03, outer=8, inner=25, lr=0.02, tcap_mm=None, wcap=10.0,
                pull_verts=None, tprior=None, wtprior=1.0)

# GC8 (stepGC8_prereg.md, 2026-12-08): grasp-type finger prior. Bend angles at the finger and thumb joints from the 21
# joints (OpenPose order; fingertips = TIP_VERT vertices, as forward()); cfg 'tprior' = (mu (15,), sig (15,)) in radians
# for the hold's image grasp type, learned from HOGraspNet hands (gc8_prior.py); the term is
# sum over angles ((angle - mu) / sig)^2, mean over frames, weight wtprior. None = off (the frozen fit).
BEND = [(0, 5, 6), (5, 6, 7), (6, 7, 8), (0, 9, 10), (9, 10, 11), (10, 11, 12), (0, 13, 14), (13, 14, 15), (14, 15, 16),
        (0, 17, 18), (17, 18, 19), (18, 19, 20), (0, 1, 2), (1, 2, 3), (2, 3, 4)]   # (a, b, c): angle at b of a->b, b->c


def bend_angles_np(J):
    """(..., 21, 3) -> (..., 15) radians, unsigned, same as the torch term."""
    J = np.asarray(J, float); a, b, c = (np.array(x) for x in zip(*BEND))
    u, v = J[..., b, :] - J[..., a, :], J[..., c, :] - J[..., b, :]
    return np.arctan2(np.sqrt((np.cross(u, v) ** 2).sum(-1) + 1e-12), (u * v).sum(-1))


def bend_angles(J):
    a, b, c = (list(x) for x in zip(*BEND))
    u, v = J[..., b, :] - J[..., a, :], J[..., c, :] - J[..., b, :]
    return torch.atan2(torch.sqrt((torch.linalg.cross(u, v) ** 2).sum(-1) + 1e-12), (u * v).sum(-1))


class ScanN:
    """Surface samples (2 mm spacing as score_c1_mano.Scan) with outward face normals, and a KD-tree."""

    def __init__(self, path, spacing=0.002, nmax=1_000_000):
        m = trimesh.load(path, force='mesh')
        n = int(np.clip(m.area / spacing ** 2, 50_000, nmax))
        P, fi = trimesh.sample.sample_surface(m, n, seed=0)
        self.P, self.N = np.asarray(P), np.asarray(m.face_normals[fi])
        self.kd = cKDTree(self.P)

    def signed(self, X):
        _, i = self.kd.query(X, workers=-1)
        return np.einsum('...k,...k->...', X - self.P[i], self.N[i]), self.P[i], self.N[i]


def rodrigues(a):
    """(..., 3) axis-angle -> (..., 3, 3), safe at 0."""
    th = torch.sqrt((a * a).sum(-1, keepdim=True) + 1e-12)
    k = a / th
    K = torch.zeros(a.shape[:-1] + (3, 3), dtype=a.dtype)
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 0] = -k[..., 2], k[..., 1], k[..., 2]
    K[..., 1, 2], K[..., 2, 0], K[..., 2, 1] = -k[..., 0], -k[..., 1], k[..., 0]
    s, c = torch.sin(th)[..., None], torch.cos(th)[..., None]
    return torch.eye(3, dtype=a.dtype) + s * K + (1 - c) * (K @ K)


def bases(J21):
    """(F, 21, 3) posed joints -> (F, 16, 3, 3) per MANO joint: columns flexion, abduction, twist (joint 0 unused)."""
    F = len(J21)
    J = J21[:, OP_OF_MANO]
    n = np.cross(J21[:, 5] - J21[:, 0], J21[:, 17] - J21[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    B = np.tile(np.eye(3), (F, 16, 1, 1))
    for j in range(1, 16):
        child = [c for c in range(16) if PARENT[c] == j]
        Pc = J[:, child[0]] if child else J21[:, TIP_OP[j]]
        tw = Pc - J[:, j]
        tw /= np.linalg.norm(tw, axis=1, keepdims=True) + 1e-12
        fx = np.cross(n, tw)
        fx /= np.linalg.norm(fx, axis=1, keepdims=True) + 1e-12
        ab = np.cross(tw, fx)
        B[:, j] = np.stack([fx, ab, tw], -1)
    return B


def forward(V0, J21, W, B, r0, t, th):
    """Posed V0 (F,778,3), J21 (F,21,3), weights W (778,16), bases B (F,16,3,3); r0, t (F,3), th (F,16,3) local.
    Returns V (F,778,3), J21' (F,21,3)."""
    J = J21[:, OP_OF_MANO]
    Q = [None] * 16
    Jn = [None] * 16
    Q[0] = rodrigues(r0)
    Jn[0] = J[:, 0] + t
    for j in range(1, 16):
        p = PARENT[j]
        Rj = rodrigues((B[:, j] @ th[:, j, :, None])[..., 0])
        Q[j] = Q[p] @ Rj
        Jn[j] = Jn[p] + (Q[p] @ (J[:, j] - J[:, p])[..., None])[..., 0]
    Qs = torch.stack(Q, 1)                                    # (F,16,3,3)
    Js = torch.stack(Jn, 1)                                   # (F,16,3)
    # per-joint transformed vertices, blended: sum_j w_ij (Q_j (v - J_j) + J'_j)
    rel = V0[:, None] - J[:, :, None]                         # (F,16,778,3)
    Tv = (Qs[:, :, None] @ rel[..., None])[..., 0] + Js[:, :, None]
    V = (W.T[None, :, :, None] * Tv).sum(1)
    out = torch.zeros_like(J21)
    out[:, OP_OF_MANO] = Js
    for op, vi in TIP_VERT.items():
        out[:, op] = V[:, vi]
    return V, out


def fit_hold(V0, J21, W, scan, to_cam, uvn, m2d, f_px, J3d, m3d, consec, cfg=None):
    """One hold. Arrays in OUR object frame:
      V0 (F,778,3), J21 (F,21,3): the starting hand (placement B + translation fit, as score_gate.py);
      to_cam (F,4,4): object frame -> cam_a; uvn (F,21,2) undistorted normalised MediaPipe keypoints, m2d (F,) bool;
      J3d (F,21,3) stereo joints in the object frame, m3d (F,) bool; consec (F,) bool: frame i-1 is the previous video
      frame (for the smoothness term); f_px focal length in pixels.
    Returns V (F,778,3), J21 (F,21,3) as numpy, and a small report."""
    c = dict(DEFAULTS, **(cfg or {}))
    dt = torch.float64
    F = len(V0)
    V0t, J21t = torch.tensor(V0, dtype=dt), torch.tensor(J21, dtype=dt)
    Wt = torch.tensor(W, dtype=dt)
    Bt = torch.tensor(bases(J21), dtype=dt)
    R_c = torch.tensor(to_cam[:, :3, :3], dtype=dt)
    t_c = torch.tensor(to_cam[:, :3, 3], dtype=dt)
    uv = torch.tensor(uvn, dtype=dt)
    m2 = torch.tensor(m2d, dtype=torch.bool)
    J3 = torch.tensor(J3d, dtype=dt)
    m3 = torch.tensor(m3d, dtype=torch.bool)
    cs = torch.tensor(consec, dtype=torch.bool)
    sig = torch.full((16, 3), 1.0, dtype=dt)
    sig[:, 0], sig[:, 1], sig[:, 2] = c['sig_flex'], c['sig_abd'], c['sig_twist']
    sig[list(THUMB)] = c['sig_thumb']
    r0 = torch.zeros(F, 3, dtype=dt, requires_grad=True)
    t = torch.zeros(F, 3, dtype=dt, requires_grad=True)
    th = torch.zeros(F, 16, 3, dtype=dt, requires_grad=True)
    opt = torch.optim.Adam([r0, t, th], lr=c['lr'])
    tol, pull = c['tol_mm'] / 1000, c['pull_mm'] / 1000
    allow = np.ones(V0.shape[1], bool) if c['pull_verts'] is None else np.asarray(c['pull_verts'], bool)
    tp = None if c['tprior'] is None else tuple(torch.tensor(np.asarray(x, float), dtype=dt) for x in c['tprior'])

    def huber(x, d):
        return torch.where(x < d, 0.5 * x ** 2, d * (x - 0.5 * d))

    def losses(V, J):
        L = {}
        Jc = (R_c[:, None] @ J[..., None])[..., 0] + t_c[:, None]
        pr = Jc[..., :2] / Jc[..., 2:].clamp(min=1e-3)
        e2 = f_px * torch.linalg.norm(pr - uv, dim=-1) / c['sigma_px']
        L['2d'] = huber(e2[m2], 1.0).mean() if m2.any() else torch.zeros((), dtype=dt)
        e3 = torch.linalg.norm(J - J3, dim=-1) / c['sigma_3d']
        L['3d'] = huber(e3[m3], 1.0).mean() if m3.any() else torch.zeros((), dtype=dt)
        sd = ((V - q) * nq).sum(-1)
        L['pen'] = (torch.relu(-sd - tol) / tol).pow(2).mean()
        L['con'] = ((torch.relu(sd.abs() - tol) / 0.005).pow(2) * cand).sum() / cand.sum().clamp(min=1)
        dJ = (J[1:] - J[:-1]).pow(2).sum(-1).mean(-1) / c['sig_temp'] ** 2
        L['temp'] = (dJ * cs[1:]).sum() / cs[1:].sum().clamp(min=1)
        if c['tcap_mm'] is not None:   # stereo frames: the hand stays within tcap of its stereo-anchored start
            L['cap'] = ((torch.relu(torch.linalg.norm(t[m3], dim=1) - c['tcap_mm'] / 1000) / 0.005) ** 2).mean() \
                if m3.any() else torch.zeros((), dtype=dt)
        if tp is not None:
            L['tprior'] = (((bend_angles(J) - tp[0]) / tp[1]) ** 2).sum(-1).mean()
        L['prior'] = ((th / sig) ** 2).sum((1, 2)).mean() + (r0 ** 2).sum(1).mean() / c['sig_root'] ** 2 \
            + (t ** 2).sum(1).mean() / c['sig_t'] ** 2
        return L

    W8 = {k: c['w' + k] for k in ('2d', '3d', 'pen', 'con', 'temp', 'prior', 'cap', 'tprior')}
    hist = []
    for it in range(c['outer']):
        with torch.no_grad():
            V, _ = forward(V0t, J21t, Wt, Bt, r0, t, th)
        sdn, qn, nn = scan.signed(V.numpy().reshape(-1, 3))
        q = torch.tensor(qn.reshape(F, -1, 3), dtype=dt)
        nq = torch.tensor(nn.reshape(F, -1, 3), dtype=dt)
        cand = torch.tensor((np.abs(sdn.reshape(F, -1)) <= pull) & allow[None], dtype=dt)
        for _ in range(c['inner']):
            opt.zero_grad()
            V, J = forward(V0t, J21t, Wt, Bt, r0, t, th)
            L = losses(V, J)
            tot = sum(W8[k] * v for k, v in L.items())
            tot.backward()
            opt.step()
        hist.append({k: round(float(v.detach()), 4) for k, v in L.items()})
    with torch.no_grad():
        V, J = forward(V0t, J21t, Wt, Bt, r0, t, th)
        r0d, td, thd = r0.detach(), t.detach(), th.detach()
    rep = {'first': hist[0], 'last': hist[-1],
           'mean_root_deg': round(float(np.degrees(torch.linalg.norm(r0d, dim=1).mean())), 2),
           'mean_t_mm': round(float(1000 * torch.linalg.norm(td, dim=1).mean()), 2),
           'mean_joint_deg': round(float(np.degrees(torch.linalg.norm(thd[:, 1:], dim=2).mean())), 2),
           'share_t_over_50mm': round(float((torch.linalg.norm(td, dim=1) > 0.05).double().mean()), 3)}
    return V.numpy(), J.numpy(), rep


def undistort(uv, K, D):
    """(N, 2) raw pixels -> (N, 2) normalised pinhole coordinates."""
    return cv2.undistortPoints(np.asarray(uv, np.float64).reshape(-1, 1, 2), K, D).reshape(-1, 2)
