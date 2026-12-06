"""Step C mask validity (stepC_prereg.md), GROUND-TRUTH side, run after the masked scores. It asks: does the SAM2 mask
of each object cover the object where mocap says it is?

Per episode, using the v2 track's camera trajectory and the library_v2 meshes:
- per object, W and X from path_metrics.path_errors (the v2 track against mocap, 300 scan points);
- the mocap pose in our camera, template frame: cam_T_k = world_T_cam_k^-1 W^-1 GT_k X^-1;
- all objects rendered jointly at these poses with masked_fit.silhouettes;
- IoU with the SAM2 mask every STEP-th frame.
Per (episode, object): median IoU; valid = median >= 0.5. This is also the ceiling a perfect track can reach under this
mask, with hand occlusion and mask errors included.
Usage: python mask_check.py MASK_ROOT TRACK_ROOT(v2 arm: ep<N>/poses.npz) GT_ROOT SCAN_ROOT LIB CALIB OUT.json [STEP=3]"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import masked_fit as mf  # noqa: E402
from path_metrics import path_errors  # noqa: E402
from score_c1_mano import T_of  # noqa: E402


def main():
    mroot, troot, gt_root, scan_root, lib, calib, out = [Path(x) for x in sys.argv[1:6]] + [sys.argv[6], sys.argv[7]]
    step = int(sys.argv[8]) if len(sys.argv) > 8 else 3
    cam = mf.make_cam(calib, mf.rectify_R1(calib))
    res = []
    for mz in sorted(mroot.glob('ep*/masks.npz'), key=lambda p: int(p.parent.name[2:])):
        ep = int(mz.parent.name[2:])
        Z = np.load(mz)
        shp = tuple(Z['shape']); mnames = [str(x) for x in Z['names']]; scale = float(Z['scale'])
        P = np.load(troot / f'ep{ep}' / 'poses.npz')
        rows = pq.read_table(gt_root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                             columns=['observation.objects']).column('observation.objects').to_pylist()
        names = [k[6:] for k in P.files if k.startswith('cam_T_')]
        Tn = min(len(P['world_T_cam']), len(rows), shp[0])
        WC = P['world_T_cam'][:Tn].astype(float)
        camT, objs = {}, {}
        for n in names:
            PW = np.stack([WC[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)])
            GT = np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:Tn]])
            sp = scan_root / n / f'{n}.glb'
            sp = sp if sp.exists() else scan_root / n / f'{n}_visual.glb'
            pts = np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 300, seed=0)[0])
            W, X, _, _ = path_errors(PW, GT, pts)
            Wi, Xi = np.linalg.inv(W), np.linalg.inv(X)
            camT[n] = np.stack([np.linalg.inv(WC[k]) @ Wi @ GT[k] @ Xi for k in range(Tn)])
            objs[n] = np.asarray(trimesh.sample.sample_surface(trimesh.load(lib / f'{n}.glb', force='mesh'),
                                                               mf.RENDER_PTS, seed=0)[0])
        fr = {n: [] for n in names}
        for k in range(0, Tn, step):
            S = mf.silhouettes(cam, objs, {n: camT[n][k] for n in names}, scale, shp[2], shp[3])
            for n in names:
                M = np.unpackbits(Z['masks'][k, mnames.index(n)], axis=-1, count=shp[3]).astype(bool)
                u = (S[n] | M).sum()
                fr[n].append(float((S[n] & M).sum() / u) if u else np.nan)
        for n in names:
            f = np.array(fr[n]); ok = np.isfinite(f)
            med = float(np.median(f[ok])) if ok.any() else None
            r = {'episode': ep, 'object': n, 'mask_vs_mocap_iou_median': None if med is None else round(med, 4),
                 'p10': round(float(np.percentile(f[ok], 10)), 4) if ok.any() else None, 'frames': int(ok.sum()),
                 'valid': bool(med is not None and med >= 0.5)}
            res.append(r)
            print(json.dumps(r), flush=True)
    json.dump({'definitions': __doc__.split('Usage:')[0], 'objects': res}, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
