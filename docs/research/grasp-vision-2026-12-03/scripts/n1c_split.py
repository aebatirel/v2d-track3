"""N1c (stepN1c_prereg.md): depth-ordered mask split for the carried board, CPU check on ep 23.
The split is GT-free: it uses raw wooden_piece_2's tracked pose (the other object), its library_v2 mesh, perc2's KR and the
FoundationStereo depth cache. Scoring reads mocap afterwards (diagnostic side): true visible pixels of each board from a
joint z-buffer of the scan meshes under the common alignment of score_n1b.py.
Usage: python n1c_split.py N1_RUN_DIR N1B_RUN_DIR DATA_ROOT LIB_V2_DIR DEPTH_Q.npz OUT.json
       python n1c_split.py --posthoc-init N1_RUN_DIR N1B_RUN_DIR DATA_ROOT LIB_V2_DIR DEPTH_Q.npz OUT.json  (post hoc)
DEPTH_Q.npz: frames, depth (perc2's depths_fs0.5.npy at those frames, sampled [::4, ::4])."""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.ndimage import grey_erosion
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n1b_posthoc import rect_K  # noqa: E402
from pressure_map import align_WX, apply  # noqa: E402
from score_c1_mano import T_of  # noqa: E402

B1, B2 = 'wooden_piece_1', 'wooden_piece_2'
H4, W4, TAU, NS = 250, 400, 0.02, 100_000


def zbuf(pts_cam, K4):
    """Min depth per pixel at 1/4 resolution (inf where empty)."""
    Z = np.full((H4, W4), np.inf)
    z = pts_cam[:, 2]; ok = z > 0
    uv = (pts_cam[ok] @ K4.T)[:, :2] / z[ok, None]
    u, v = np.floor(uv[:, 0]).astype(int), np.floor(uv[:, 1]).astype(int)
    k = (u >= 0) & (u < W4) & (v >= 0) & (v < H4)
    np.minimum.at(Z, (v[k], u[k]), z[ok][k])
    return Z


def main():
    n1, n1b, data, lib = (Path(a) for a in sys.argv[1:5])
    dq, out = np.load(sys.argv[5]), sys.argv[6]
    K4 = rect_K(data / 't3/track_3/public/meta/camera_calibration.json').copy(); K4[:2] /= 4
    smp = lambda p: np.asarray(trimesh.sample.sample_surface(trimesh.load(p, force='mesh'), NS, seed=0)[0])  # noqa: E731
    lib_other = smp(lib / 'wooden_piece_2.glb')                     # tracking mesh of the other object (raw wp2)
    d = n1b / 'results/handguard/grip/ep23'
    raw = np.load(d / 'poses_as_tracked.npz')
    D = np.load(d / 'guard_dump.npz'); names = [str(x) for x in D['names']]
    sel = np.flatnonzero(D['object'] == names.index(B1))
    DEP = dict(zip([int(f) for f in dq['frames']], dq['depth']))
    # ---- split (GT-free) ----
    split = {}
    for j in sel:
        f = int(D['frame'][j])
        m = np.unpackbits(D['mask'][j])[:H4 * W4].reshape(H4, W4).astype(bool)
        Z1 = zbuf(apply(raw[f'cam_T_{B2}'][f].astype(float), lib_other), K4)
        Zg = grey_erosion(np.where(np.isfinite(Z1), Z1, 1e9), size=3)      # grow the silhouette by 1 px, nearest depth
        sil = Zg < 1e8
        Dm = DEP[f]
        front = (Dm > 0) & np.isfinite(Dm) & (Dm < Zg - TAU)
        split[int(j)] = m & (~sil | front)
    # ---- truth (diagnostic) ----
    rows = pq.read_table(data / 't3/track_3/public/data/chunk-000/episode_000023.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    sc = {n: smp(data / f't3mesh/track_3/public/mesh/{n}/{n}_visual.glb') for n in (B1, B2)}
    P = np.load(n1 / 'results/handguard/off/ep23/poses.npz')
    T = len(P['world_T_cam'])
    GT = {n: np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]]) for n in (B1, B2)}
    PW = lambda n: np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)])  # noqa: E731
    W = align_WX(PW(B1), GT[B1], sc[B1][:300])[0]; Wi = np.linalg.inv(W)
    W_C = np.load(d / 'poses.npz')['world_T_cam'].astype(float)
    res = {'definitions': __doc__, 'frames': []}
    for f in sorted({int(D['frame'][j]) for j in sel}):
        Zt = {n: zbuf(apply(np.linalg.inv(W_C[f]) @ Wi @ GT[n][f], sc[n]), K4) for n in (B1, B2)}
        vis2 = np.isfinite(Zt[B2]) & (Zt[B2] <= Zt[B1]); vis1 = np.isfinite(Zt[B1]) & (Zt[B1] < Zt[B2])
        Z1 = zbuf(apply(raw[f'cam_T_{B2}'][f].astype(float), lib_other), K4)
        san = (vis1 & np.isfinite(Z1) & (DEP[f] > 0))
        rows_f = []
        for j in sel[D['frame'][sel] == f]:
            m = np.unpackbits(D['mask'][j])[:H4 * W4].reshape(H4, W4).astype(bool); s = split[int(j)]
            met = lambda x: (round(float((x & vis2).sum() / max(vis2.sum(), 1)), 3), round(float((x & vis1).sum() / max(x.sum(), 1)), 3))  # noqa: E731
            r2, c1 = met(m); r2s, c1s = met(s)
            rows_f.append({'rank': int(D['rank'][j]), 'assigned': int(D['assigned'][j]), 'px': int(m.sum()), 'px_split': int(s.sum()),
                           'removed': round(1 - s.sum() / max(m.sum(), 1), 3), 'recall2': r2, 'contam1': c1,
                           'recall2_split': r2s, 'contam1_split': c1s,
                           'iso': bool(r2 >= 0.6 and c1 <= 0.2), 'iso_split': bool(r2s >= 0.6 and c1s <= 0.2)})
        ch = [r for r in rows_f if r['removed'] >= 0.10]
        gtfree = max(ch, key=lambda r: r['px_split']) if ch else None
        best = max(rows_f, key=lambda r: r['recall2'])
        res['frames'].append({'frame': f, 'vis2_px': int(vis2.sum()), 'vis1_px': int(vis1.sum()),
                              'sanity_D_minus_Z1_m': round(float(np.median(DEP[f][san] - Z1[san])), 4) if san.any() else None,
                              'any_iso': any(r['iso'] for r in rows_f), 'any_iso_split': any(r['iso_split'] for r in rows_f),
                              'gtfree_iso_split': bool(gtfree and gtfree['iso_split']), 'gtfree': gtfree,
                              'best_cover_removed_vis2': round(1 - best['recall2_split'] / best['recall2'], 3) if best['recall2'] > 0 else None,
                              'proposals': rows_f})
    car = [x for x in res['frames'] if 161 <= x['frame'] <= 239]
    n_iso = sum(x['any_iso_split'] for x in car)
    res['test'] = {'carry_frames': len(car),
                   'H-split': {'frames_isolated_split': n_iso, 'bar': 19, 'verdict': 'not falsified' if n_iso >= 19 else 'falsified'},
                   'reference_unsplit': sum(x['any_iso'] for x in car),
                   'gtfree_choice_isolated': sum(x['gtfree_iso_split'] for x in car),
                   'no_harm_149_155_removed_vis2': {x['frame']: x['best_cover_removed_vis2'] for x in res['frames'] if x['frame'] <= 155},
                   'sanity_median_D_minus_Z1_m': round(float(np.median([x['sanity_D_minus_Z1_m'] for x in car if x['sanity_D_minus_Z1_m'] is not None])), 4)}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res['test'], indent=1, default=float))
    for x in res['frames']:
        b = max(x['proposals'], key=lambda r: (r['iso_split'], r['recall2_split'] - r['contam1_split']))
        print(x['frame'], 'vis2', x['vis2_px'], 'vis1', x['vis1_px'], 'san', x['sanity_D_minus_Z1_m'], 'iso', x['any_iso'], 'iso_split', x['any_iso_split'],
              'gtfree', x['gtfree_iso_split'], '| best split: rank', b['rank'], 'rem', b['removed'], 'r2 %.2f->%.2f c1 %.2f->%.2f' % (b['recall2'], b['recall2_split'], b['contam1'], b['contam1_split']))


def init_translation(mask4, depth4, K4):
    """FoundationPose's guess_translation (estimater.py, NVlabs/FoundationPose main): the mask's bounding-box centre,
    back-projected at the median valid depth inside the mask. Computed here at 1/4 resolution (K scaled to match)."""
    vs, us = np.nonzero(mask4)
    if not len(us):
        return None
    valid = mask4 & (depth4 >= 0.001)
    if not valid.any():
        return None
    uc, vc = (us.min() + us.max()) / 2.0, (vs.min() + vs.max()) / 2.0
    return (np.linalg.inv(K4) @ np.array([uc, vc, 1.0])) * float(np.median(depth4[valid]))


def posthoc_init(argv):
    """Post hoc (added ~14:00 UTC after the H-split result; not pre-registered). FoundationPose uses ob_mask only for the
    initial translation (refiner and scorer see the full RGB-D), so compare that translation for each carry-frame
    proposal unsplit vs split: distance to the true board 2 / board 1 centroids (camera frame; mocap, diagnostic), and the
    distance of the registered candidate to both."""
    n1, n1b, data, lib = (Path(a) for a in argv[1:5])
    dq = np.load(argv[5])
    K4 = rect_K(data / 't3/track_3/public/meta/camera_calibration.json').copy(); K4[:2] /= 4
    smp = lambda p, k=NS: np.asarray(trimesh.sample.sample_surface(trimesh.load(p, force='mesh'), k, seed=0)[0])  # noqa: E731
    lib_other = smp(lib / 'wooden_piece_2.glb'); lib_lost = smp(lib / 'wooden_piece_1.glb', 2000)
    d = n1b / 'results/handguard/grip/ep23'
    raw = np.load(d / 'poses_as_tracked.npz')
    D = np.load(d / 'guard_dump.npz'); names = [str(x) for x in D['names']]
    sel = np.flatnonzero(D['object'] == names.index(B1))
    DEP = dict(zip([int(f) for f in dq['frames']], dq['depth']))
    rows = pq.read_table(data / 't3/track_3/public/data/chunk-000/episode_000023.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    sc = {n: smp(data / f't3mesh/track_3/public/mesh/{n}/{n}_visual.glb', 2000) for n in (B1, B2)}
    P = np.load(n1 / 'results/handguard/off/ep23/poses.npz'); T = len(P['world_T_cam'])
    GT = {n: np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]]) for n in (B1, B2)}
    PW = lambda n: np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)])  # noqa: E731
    W = align_WX(PW(B1), GT[B1], sc[B1][:300])[0]; Wi = np.linalg.inv(W)
    W_C = np.load(d / 'poses.npz')['world_T_cam'].astype(float)
    out = []
    for j in sel:
        f = int(D['frame'][j])
        if not 161 <= f <= 239:
            continue
        m = np.unpackbits(D['mask'][j])[:H4 * W4].reshape(H4, W4).astype(bool)
        Z1 = zbuf(apply(raw[f'cam_T_{B2}'][f].astype(float), lib_other), K4)
        Zg = grey_erosion(np.where(np.isfinite(Z1), Z1, 1e9), size=3); sil = Zg < 1e8
        Dm = DEP[f]; s = m & (~sil | ((Dm > 0) & (Dm < Zg - TAU)))
        tc = {n: apply(np.linalg.inv(W_C[f]) @ Wi @ GT[n][f], sc[n]).mean(0) for n in (B1, B2)}   # true centroids, camera
        cc = apply(D['pose'][j].astype(float), lib_lost).mean(0)                                 # registered candidate
        r = {'frame': f, 'rank': int(D['rank'][j]), 'px': int(m.sum()), 'removed': round(1 - s.sum() / max(m.sum(), 1), 3),
             'cand_to_b2_mm': round(1000 * float(np.linalg.norm(cc - tc[B2]))), 'cand_to_b1_mm': round(1000 * float(np.linalg.norm(cc - tc[B1])))}
        for k, mk in (('unsplit', m), ('split', s)):
            t = init_translation(mk, Dm, K4)
            r[k] = None if t is None else {'to_b2_mm': round(1000 * float(np.linalg.norm(t - tc[B2]))), 'to_b1_mm': round(1000 * float(np.linalg.norm(t - tc[B1])))}
        out.append(r)
    return out


if __name__ == '__main__':
    if sys.argv[1] == '--posthoc-init':   # python n1c_split.py --posthoc-init N1 N1B DATA LIB DEPTH_Q OUT.json
        rows = posthoc_init(sys.argv[1:7])
        json.dump(rows, open(sys.argv[7], 'w'), indent=1)
        mg = [r for r in rows if 0.10 <= r['removed'] < 0.5 and r['split']]
        print('merged proposals (10-50 % removed):', len(mg), {k: int(np.median([r[a][b] for r in mg])) for k, (a, b) in
              {'init_unsplit_to_b2': ('unsplit', 'to_b2_mm'), 'init_unsplit_to_b1': ('unsplit', 'to_b1_mm'),
               'init_split_to_b2': ('split', 'to_b2_mm'), 'init_split_to_b1': ('split', 'to_b1_mm')}.items()},
              'cand_to_b2', int(np.median([r['cand_to_b2_mm'] for r in mg])), 'cand_to_b1', int(np.median([r['cand_to_b1_mm'] for r in mg])))
    else:
        main()
