"""Track 2 tier 1 (SOMA-X MHR capture): hand-surface distance to the tracked object scan, per frame and hand vertex.

Runs on the GPU box only: it executes SOMA-X (third-party model code, MHR TorchScript asset), which the owner allowed
on the rented box on 2026-12-03. Pilot P1, hypothesis T1 (README §6).

Per episode:
  1. SOMA-X body (identity_model_type "mhr", lod --lod) from identity_coeffs (45), scale_params (68),
     bone_length_flexibles (6, MHR kwargs), pose (77 local rotation vectors), translation (Hips, metres).
     prepare_identity + pose run per chunk of --chunk frames, with the per-frame identity values (constant in practice;
     the spread is logged). SOMA-X outputs a Y-up body; the objects and ground planes are in the OpenCV world frame
     (Y down). --body-to-world flipyz (default) rotates the body 180 deg about X. Evidence (run 20261203-gcpP1-7819f8a,
     episodes 3, 16, 25): feet joints then sit +0.044..+0.050 m above the episode ground plane (the dataset's own foot
     statistic: median 0.03 m) and wrist-object distances p10 0.14-0.15 m; without it, feet +2.7 m and hands 5+ m away
     (v1 output of that run: every hand >= 0.5 m from its object).
  2. Hand vertices = vertices whose public skinning weight on {Left,Right}Hand* joints is >= 0.5; each is labelled
     with its dominant hand joint (Hand = palm, Thumb1..3, Index1..4, ...).
  3. Object: mesh/<name>/<name>.glb at world_T_object = observation.object.pose [x y z qw qx qy qz] (OpenCV world frame,
     README of the tier). The surface is sampled densely (2 mm spacing, 100 K to 2 M points, face normals); every hand
     vertex is moved into the object frame and matched to its nearest sample (cKDTree). Distance error <= about half
     the sample spacing.
  4. dist = unsigned distance (metres) with the sign of the nearest sample's normal (negative = behind the surface,
     i.e. inside if the scan's normals point outwards), clipped to +-0.5 m, float16; NaN when the object is not visible.
Outputs (--out): t2_ep{N}.npz (dist, joints, visible, hand_vid, hand_side, hand_joint), soma_hand_vertices.json
(once), summary.json (per episode and hand: contact shares at 10 mm, median min distance, penetration).
Usage: python soma_t2_contact.py --root <tier_1_multiview_caption dir> --out <dir> [--episodes 0 1 ...]"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import torch
import trimesh
from scipy.spatial import cKDTree

CLIP = 0.5


def quat_wxyz_to_R(q):
    w, x, y, z = (q / np.linalg.norm(q, axis=-1, keepdims=True)).T
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def surface_samples(mesh_path, spacing=0.002, nmin=100_000, nmax=2_000_000, seed=0):
    m = trimesh.load(mesh_path, force='mesh')
    n = int(np.clip(m.area / spacing ** 2, nmin, nmax))
    rng = np.random.default_rng(seed)
    w = m.area_faces / m.area_faces.sum()
    fid = rng.choice(len(w), n, p=w)
    r = rng.random((n, 2))
    flip = r.sum(1) > 1
    r[flip] = 1 - r[flip]
    tri = m.triangles[fid]
    pts = tri[:, 0] + r[:, :1] * (tri[:, 1] - tri[:, 0]) + r[:, 1:] * (tri[:, 2] - tri[:, 0])
    return pts, m.face_normals[fid], {'faces': int(len(m.faces)), 'area_m2': round(float(m.area), 4), 'samples': n,
                                      'spacing_mm': round(1000 * float(np.sqrt(m.area / n)), 2),
                                      'watertight': bool(m.is_watertight),
                                      'extent_m': [round(float(e), 3) for e in m.extents]}


def col(t, name):
    return np.stack(t.column(name).to_numpy(zero_copy_only=False)).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--episodes', type=int, nargs='*')
    ap.add_argument('--lod', default='mid')
    ap.add_argument('--mode', default='warp')
    ap.add_argument('--chunk', type=int, default=128)
    ap.add_argument('--body-to-world', choices=('flipyz', 'none'), default='flipyz')
    a = ap.parse_args()
    from soma import SOMALayer  # third-party (py-soma-x); imported here so --help works without it

    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    info = json.load(open(root / 'meta' / 'info.json'))
    names = [n.rsplit('.', 1)[0] for n in info['features']['observation.human.pose']['names'][::3]]
    meta = [json.loads(x) for x in open(root / 'meta' / 'episodes_metadata.jsonl')]
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    try:
        layer = SOMALayer(device=dev, identity_model_type='mhr', lod=a.lod, mode=a.mode)
    except Exception as e:  # warp kernel problems on a new GPU: fall back to the dense torch skinning
        print(f'SOMALayer mode={a.mode} failed ({e!r}); retrying with mode=torch', flush=True)
        layer = SOMALayer(device=dev, identity_model_type='mhr', lod=a.lod, mode='torch')
    pub = list(layer.public_joint_names)
    print('public joints', len(pub), pub[:3], flush=True)
    body = [n for n in pub if n != 'Root']
    if body != names:
        raise SystemExit(f'joint order differs from meta/info.json: {set(body) ^ set(names)}')
    W = layer.public_skinning_weights().float().cpu().numpy()
    hv, hs, hj = [], [], []
    for side_i, side in enumerate(('Left', 'Right')):
        cols = [i for i, n in enumerate(pub) if n.startswith(f'{side}Hand')]
        share = W[:, cols].sum(1)
        v = np.nonzero(share >= 0.5)[0]
        hv.append(v)
        hs.append(np.full(len(v), side_i, np.int8))
        hj.append(np.array(cols)[W[v][:, cols].argmax(1)])
    hand_vid, hand_side, hand_joint = np.concatenate(hv), np.concatenate(hs), np.concatenate(hj).astype(np.int16)
    json.dump({'public_joint_names': pub, 'lod': a.lod, 'n_vertices': int(W.shape[0]),
               'hand_vid': hand_vid.tolist(), 'hand_side': hand_side.tolist(), 'hand_joint': hand_joint.tolist()},
              open(out / 'soma_hand_vertices.json', 'w'))
    print(f'hand vertices: left {len(hv[0])}, right {len(hv[1])} of {W.shape[0]}', flush=True)

    summ_path = out / 'summary.json'
    summary = json.load(open(summ_path)) if summ_path.exists() else {}
    eps = a.episodes if a.episodes else list(range(info['total_episodes']))
    for ep in eps:
        key = f'ep{ep}'
        if (out / f't2_{key}.npz').exists() and key in summary:
            continue
        t0 = time.time()
        t = pq.read_table(root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet')
        P = col(t, 'observation.human.pose').reshape(-1, 77, 3)
        T = len(P)
        idc, scl = col(t, 'observation.human.identity_coeffs'), col(t, 'observation.human.scale_params')
        blf, tr = col(t, 'observation.human.bone_length_flexibles'), col(t, 'observation.human.translation')
        O = col(t, 'observation.object.pose')
        vis = np.asarray(t.column('observation.object.visible').to_numpy(zero_copy_only=False), bool).reshape(-1)
        md = next((m for m in meta if m.get('episode_index') == ep), {})
        obj = md.get('object') or json.loads((t.schema.metadata or {}).get(b'objects', b'[""]').decode())[0]
        mesh_path = root / 'mesh' / obj / f'{obj}.glb'
        pts, nrm, minfo = surface_samples(mesh_path)
        tree = cKDTree(pts)
        dist = np.full((T, len(hand_vid)), np.nan, np.float16)
        joints = np.zeros((T, 77, 3), np.float32)
        B = a.chunk
        for s in range(0, T, B):
            idx = np.minimum(np.arange(s, s + B), T - 1)  # pad the last chunk by repeating its last frame
            g = lambda x: torch.from_numpy(x[idx]).to(dev)
            with torch.no_grad():
                layer.prepare_identity(g(idc), g(scl), kwargs={'bone_length_flexibles': g(blf)})
                o = layer.pose(g(P), transl=g(tr))
            n = min(B, T - s)
            flip = np.array([1.0, -1.0, -1.0], np.float32) if a.body_to_world == 'flipyz' else np.ones(3, np.float32)
            V = o['vertices'][:n].float().cpu().numpy() * flip
            joints[s:s + n] = o['joints'][:n].float().cpu().numpy() * flip
            for k in range(n):
                f = s + k
                if not vis[f]:
                    continue
                R, p = quat_wxyz_to_R(O[f, 3:7][None])[0], O[f, :3]
                q = (V[k, hand_vid] - p) @ R  # world -> object frame (R^T (v - p)), row-vector form
                d, ii = tree.query(q, workers=-1)
                sgn = np.sign(np.einsum('ij,ij->i', q - pts[ii], nrm[ii]))
                dist[f] = np.clip(sgn * d, -CLIP, CLIP).astype(np.float16)
        np.savez_compressed(out / f't2_{key}.npz', dist=dist, joints=joints, visible=vis, hand_vid=hand_vid,
                            hand_side=hand_side, hand_joint=hand_joint)
        rec = {'object': obj, 'frames': T, 'body_to_world': a.body_to_world, 'visible_share': round(float(vis.mean()), 3), 'mesh': minfo,
               'identity_spread': round(float(np.ptp(idc, 0).max()), 6), 'scale_spread': round(float(np.ptp(scl, 0).max()), 6),
               'seconds': round(time.time() - t0, 1)}
        for side_i, side in enumerate(('Left', 'Right')):
            m = hand_side == side_i
            D = dist[vis][:, m].astype(np.float32)
            if not len(D):
                rec[side] = None
                continue
            mn = np.abs(D).min(1)
            rec[side] = {'contact10_share': round(float((mn <= 0.010).mean()), 3),
                         'contact20_share': round(float((mn <= 0.020).mean()), 3),
                         'min_dist_p10_p50_m': [round(float(np.percentile(mn, q)), 4) for q in (10, 50)],
                         'deepest_neg_mm': round(float(1000 * D.min()), 1)}
        summary[key] = rec
        json.dump(summary, open(summ_path, 'w'), indent=1)
        print(key, json.dumps(rec), flush=True)


if __name__ == '__main__':
    main()
