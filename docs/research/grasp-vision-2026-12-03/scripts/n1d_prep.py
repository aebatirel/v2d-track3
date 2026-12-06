"""N1d input (stepN1d_prereg.md): the unsplit and split masks of raw wooden_piece_1's dumped proposals (N1b
guard_dump.npz), for masked-depth registration on the box. GT-free: the split uses only the tracked raw wooden_piece_2
(poses_as_tracked.npz), its library_v2 mesh, perc2's KR and the FoundationStereo depth cache, by the N1c rule
(scripts/n1c_split.py). Proposals with Si <= -10 are dropped, as perc2's candidates() drops them.
Usage: python n1d_prep.py N1B_RUN_DIR DATA_ROOT LIB_V2_DIR DEPTH_Q.npz OUT.npz"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.ndimage import grey_erosion

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n1b_posthoc import rect_K  # noqa: E402
from n1c_split import H4, NS, TAU, W4, zbuf  # noqa: E402
from pressure_map import apply  # noqa: E402

MIN_SPLIT_PX = 30


def main():
    n1b, data, lib = (Path(a) for a in sys.argv[1:4])
    dq, out = np.load(sys.argv[4]), sys.argv[5]
    K4 = rect_K(data / 't3/track_3/public/meta/camera_calibration.json').copy(); K4[:2] /= 4
    other = np.asarray(trimesh.sample.sample_surface(trimesh.load(lib / 'wooden_piece_2.glb', force='mesh'), NS, seed=0)[0])
    d = n1b / 'results/handguard/grip/ep23'
    raw = np.load(d / 'poses_as_tracked.npz')
    D = np.load(d / 'guard_dump.npz'); names = [str(x) for x in D['names']]
    DEP = dict(zip([int(f) for f in dq['frames']], dq['depth']))
    keep = np.flatnonzero((D['object'] == names.index('wooden_piece_1')) & (D['score'] > -10))
    rows = {k: [] for k in ('frame', 'rank', 'prop', 'score', 'unsplit', 'split', 'removed', 'split_px', 'dump_pose')}
    for j in keep:
        f = int(D['frame'][j])
        m = np.unpackbits(D['mask'][j])[:H4 * W4].reshape(H4, W4).astype(bool)
        Z1 = zbuf(apply(raw['cam_T_wooden_piece_2'][f].astype(float), other), K4)
        Zg = grey_erosion(np.where(np.isfinite(Z1), Z1, 1e9), size=3); sil = Zg < 1e8
        Dm = DEP[f]; s = m & (~sil | ((Dm > 0) & np.isfinite(Dm) & (Dm < Zg - TAU)))
        for k, v in (('frame', f), ('rank', int(D['rank'][j])), ('prop', int(D['prop'][j])), ('score', float(D['score'][j])),
                     ('unsplit', np.packbits(m)), ('split', np.packbits(s)), ('removed', 1 - s.sum() / max(m.sum(), 1)),
                     ('split_px', int(s.sum())), ('dump_pose', D['pose'][j].astype(np.float32))):
            rows[k].append(v)
    a = {k: np.stack(v) if k in ('unsplit', 'split', 'dump_pose') else np.array(v) for k, v in rows.items()}
    a['merged'] = (a['removed'] >= 0.10) & (a['removed'] < 0.90)
    a['split_ok'] = a['split_px'] >= MIN_SPLIT_PX
    a['shape4'] = np.array([H4, W4])
    np.savez_compressed(out, **a)
    print('proposals', len(a['frame']), 'merged', int(a['merged'].sum()), 'split_ok', int(a['split_ok'].sum()),
          'registrations A+B+C+D', 2 * int(a['merged'].sum()) + int(a['split_ok'].sum()) + len(a['frame']))


if __name__ == '__main__':
    main()
