"""EgoTac zero-shot on the 20 Track 3 PUBLIC episodes: does predicted force / contact rise while an object moves?
Descriptive (fixed 2026-12-03 before results; no pass/fail threshold). The pre-registered P3 needs the physics
minimum on predicted contacts (MANO stage), so it is not scored here.

Ground truth use: object mocap positions from the public parquets are read ONLY here, after inference, as diagnostics
(repo rule). EgoTac saw only the colour video.
- Object speed: visible mocap positions, 20.25 fps nominal (timestamps used), central difference, 5-frame median.
- Moving frame: any visible object faster than 5 cm/s. Rest frame: every visible object slower than 1 cm/s.
- Frame alignment: parquet frame k <-> colour frame k + 1 (A_OFFSET, pipeline/hands_mp.py).
- EgoTac per frame: total force = sum over all 1556 vertices (both hands); contact = max vertex probability.
Reported: AUROC (moving vs rest) of total force and of max contact probability, pooled over episodes and per
episode; Spearman rho between total force and the fastest object's speed over moving frames, per episode.
Usage: python score_t3_egotac.py --egotac DIR --t3 PUBLIC_ROOT --out OUT.json"""
import argparse
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import spearmanr

A_OFFSET = 1


def auroc(score, ref):
    pos, neg = score[ref], score[~ref]
    if not len(pos) or not len(neg):
        return None
    allv = np.concatenate([pos, neg])
    order = np.argsort(allv, kind='mergesort')
    ranks = np.empty(len(order))
    ranks[order] = np.arange(1, len(order) + 1)
    return round(float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))), 3)


def running_median(x, k=5):
    pad = np.pad(x, (k // 2, k // 2), mode='edge')
    return np.nanmedian(np.lib.stride_tricks.sliding_window_view(pad, k), axis=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--egotac', required=True)
    ap.add_argument('--t3', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    res, pool_f, pool_c, pool_m = {}, [], [], []
    for f in sorted((Path(a.t3) / 'data' / 'chunk-000').glob('episode_*.parquet')):
        ep = int(f.stem.split('_')[1])
        e_path = Path(a.egotac) / f'ep{ep}.npz'
        if not e_path.exists():
            continue
        t = pq.read_table(f, columns=['observation.objects', 'timestamp'])
        objs = t.column('observation.objects').to_pylist()
        ts = np.asarray(t.column('timestamp').to_pylist(), float)
        T, n = len(objs), len(objs[0])
        X = np.full((T, n, 3), np.nan)
        for k, row in enumerate(objs):
            for j, o in enumerate(row):
                if o['visible']:
                    X[k, j] = o['pose'][:3]
        sp = np.full((T, n), np.nan)
        sp[1:-1] = np.linalg.norm(X[2:] - X[:-2], axis=2) / (ts[2:] - ts[:-2])[:, None]
        sp = np.stack([running_median(sp[:, j]) for j in range(n)], 1)
        fastest = np.nanmax(np.nan_to_num(sp, nan=-1), axis=1)
        moving = fastest > 0.05
        rest = np.all(np.nan_to_num(sp, nan=0) < 0.01, axis=1) & np.isfinite(sp).any(1)
        z = np.load(e_path)
        fo, cp = z['force'], z['contact_prob']
        k = np.arange(T)
        ok = k + A_OFFSET < len(fo)
        F = np.full(T, np.nan)
        C = np.full(T, np.nan)
        F[ok] = fo[k[ok] + A_OFFSET].sum(1)
        C[ok] = cp[k[ok] + A_OFFSET].max(1)
        sel = ok & (moving | rest)
        pool_f.append(F[sel]); pool_c.append(C[sel]); pool_m.append(moving[sel])
        rho = spearmanr(F[ok & moving], fastest[ok & moving])[0] if (ok & moving).sum() > 10 else float('nan')
        res[f'ep{ep}'] = {'objects': [o['name'] for o in objs[0]], 'frames': T, 'colour_frames': int(len(fo)),
                          'moving': int((ok & moving).sum()), 'rest': int((ok & rest).sum()),
                          'auroc_force': auroc(F[sel], moving[sel]), 'auroc_contact': auroc(C[sel], moving[sel]),
                          'force_p50_moving_rest': [round(float(np.nanmedian(F[ok & moving])), 2) if (ok & moving).any() else None,
                                                    round(float(np.nanmedian(F[ok & rest])), 2) if (ok & rest).any() else None],
                          'rho_force_speed_moving': round(float(rho), 3)}
    F, C, M = map(np.concatenate, (pool_f, pool_c, pool_m))
    rhos = [r['rho_force_speed_moving'] for r in res.values() if np.isfinite(r['rho_force_speed_moving'])]
    out = {'definitions': __doc__.split('Usage:')[0], 'episodes': res,
           'pooled': {'frames': int(len(M)), 'moving': int(M.sum()), 'auroc_force': auroc(F, M),
                      'auroc_contact': auroc(C, M), 'median_episode_rho_force_speed': round(float(np.median(rhos)), 3) if rhos else None}}
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(out['pooled'], indent=1))
    for k, r in res.items():
        print(k, r['objects'], r['moving'], r['rest'], r['auroc_force'], r['auroc_contact'], r['rho_force_speed_moving'])


if __name__ == '__main__':
    main()
