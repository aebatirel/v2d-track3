"""H7 (lit-modify.md §5): does EgoTac's predicted force follow the load the hands must carry? CPU only.

PRE-REGISTERED: written and committed on 2026-12-04 before this script ran. Earlier results on the same EgoTac outputs:
force vs object speed rho 0.05 (score_t3_egotac.py), and force vs the LP minimum on HACO contacts, median rho -0.25
over 6 holds (P3). H7 asks the simplest form: within a lift, total grip force should rise and fall with the load
|m (a - g)| (Flanagan & Wing 1997: grip tracks load, cross-correlation 0.76-0.90 in humans).

Data: the 20 Track 3 PUBLIC episodes; EgoTac outputs of run 20261203-gcpP1-7819f8a (`egotac/t3/ep{N}.npz`, force
(T, 1556) for the colour frames). Mocap object poses are read only here, after inference.
- Lift: per object, frames where its mocap origin is >= 2 cm above its rest height (median z of the episode's first
  10 frames; mocap z is up), as score_c2_lp.py. A lift run = a maximal run of consecutive lifted frames; runs of
  >= 20 frames count (about 1 s).
- Load per unit mass: |a - g|, a from the mocap positions (Savitzky-Golay window 9, order 2, 20.25 fps), g = (0, 0,
  -9.81). The mass is constant within a run, so ranks do not depend on it.
- EgoTac: total force = sum over all 1556 vertices (both hands), colour frame k + 1 for parquet frame k (A_OFFSET).
- Per run: Spearman rho(total force, |a - g|). Also reported: rho with lag, EgoTac shifted by -3..+3 frames (best
  lag; exploratory).
H7 is falsified if the median rho over runs <= 0.3. Then EgoTac is not used for force magnitude or timing.
Usage: python score_h7_egotac_load.py --egotac DIR --t3 PUBLIC_ROOT --out OUT.json"""
import argparse
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.signal import savgol_filter
from scipy.stats import spearmanr

A_OFFSET = 1
FPS = 20.25
G = np.array([0.0, 0.0, -9.81])
MIN_RUN = 20


def runs(b):
    out, s = [], None
    for k, v in enumerate(np.r_[b, False]):
        if v and s is None:
            s = k
        elif not v and s is not None:
            out.append((s, k))
            s = None
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ('egotac', 't3', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
    res = []
    for f in sorted(Path(a.egotac).glob('ep*.npz'), key=lambda p: int(p.stem[2:])):
        ep = int(f.stem[2:])
        fo = np.load(f)['force'].sum(1)
        rows = pq.read_table(Path(a.t3) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                             columns=['observation.objects']).column('observation.objects').to_pylist()
        for j, o in enumerate(x['name'] for x in rows[0]):
            X = np.array([r[j]['pose'][:3] for r in rows], float)
            if len(X) < 15:
                continue
            load = np.linalg.norm(savgol_filter(X, 9, 2, deriv=2, axis=0) * FPS ** 2 - G, axis=1)
            for s, e in runs(X[:, 2] >= np.median(X[:10, 2]) + 0.02):
                e = min(e, len(fo) - A_OFFSET - 3)
                if e - s < MIN_RUN:
                    continue
                k = np.arange(s, e)
                rho = float(spearmanr(fo[k + A_OFFSET], load[k])[0])
                lag = {L: round(float(spearmanr(fo[k + A_OFFSET + L], load[k])[0]), 3)
                       for L in range(-3, 4) if k[0] + A_OFFSET + L >= 0}
                res.append({'ep': ep, 'object': o, 'frames': [int(s), int(e)], 'rho': round(rho, 3), 'rho_by_lag': lag,
                            'load_range_m_s2': [round(float(load[k].min()), 2), round(float(load[k].max()), 2)]})
        print(ep, sum(r['ep'] == ep for r in res), 'runs', flush=True)
    rhos = [r['rho'] for r in res if r['rho'] == r['rho']]
    best = [float(np.nanmax(list(r['rho_by_lag'].values()))) for r in res]
    out = {'definitions': __doc__.split('Usage:')[0], 'runs': res,
           'summary': {'runs': len(res), 'median_rho': round(float(np.median(rhos)), 3) if rhos else None,
                       'rho_p25_p75': [round(float(x), 3) for x in np.percentile(rhos, [25, 75])] if rhos else None,
                       'share_rho_above_0.3': round(float(np.mean(np.array(rhos) > 0.3)), 3) if rhos else None,
                       'median_best_lag_rho_exploratory': round(float(np.median(best)), 3) if best else None}}
    out['summary']['H7'] = ('no runs' if not rhos else 'falsified' if out['summary']['median_rho'] <= 0.3
                            else 'not falsified')
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(out['summary'], indent=1))


if __name__ == '__main__':
    main()
