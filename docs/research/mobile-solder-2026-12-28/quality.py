"""How well the seams are soldered, and what the pauses do: python3 quality.py <run dirs named by panel...>    (reads the truth: scoring only)
"beside": the iron is pressed on the metal more than 1 mm beside the seam, in any state, so solder ends up where it should not."""
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

import scene
from sim import dense


def numbers(f):
    Z, l, s = np.load(f'{f}/run.npz'), int(f.rstrip('/').split('/')[-1].split('_')[-1]), json.load(open(f'{f}/score.json'))
    t, e, st = Z['t'], 1000 * Z['err'], Z['state']
    on = Z['work'] & (Z['force'] > .4) & (Z['tip'][:, 2] < .7012)                     # and the tip on the metal: a knock compresses the spring in the air as well
    x = Z['tip'][:, :2]
    step = np.r_[0, np.linalg.norm(np.diff(x, axis=0), axis=1)] * 1000
    T = [dense(P) for P in scene.seams(l)]
    L = np.array([scene.length(P) for P in scene.seams(l)])
    near = cKDTree(x[on]) if on.any() else None
    cov = {r: float(sum(np.mean(near.query(P)[0] < r / 1000) * a for P, a in zip(T, L)) / L.sum()) if near else 0.0 for r in (1.0, 1.5)}
    seams = [float(np.mean(near.query(P)[0] < .0015)) if near else 0.0 for P in T]
    P = Z['pauses'] if 'pauses' in Z else np.zeros((0, 4))
    d = P[:, 3] - P[:, 0]
    return dict(panel=l, fault=s['fault'], seconds=float(t[-1]), done=sum(c > .95 for c in seams), of=len(T), soldered=cov[1.5], within1=cov[1.0], metres=float(L.sum()), missing_mm=1000 * float(sum((1 - c) * a for c, a in zip(seams, L))),
                beside_s=float((on & (e > 1)).sum() * .02), beside_mm=float(step[on & (e > 1)].sum()), pressed_s=float(on.sum() * .02), errors=e[on], pauses=len(P), pause_s=float(np.nansum(d)), pause_max=float(np.nanmax(d)) if np.isfinite(d).any() else 0.0,
                blind_s=float((~Z['trust'][:, 0]).sum() * .02) if 'trust' in Z else 0.0, reach=s['reach_x_mm'], seams=seams)


if __name__ == '__main__':
    R = [numbers(f) for f in sys.argv[1:]]
    for f, r in zip(sys.argv[1:], R):
        e = r['errors'] if len(r['errors']) else np.array([np.nan])
        print(f"{f[-24:]:>24}: {r['done']}/{r['of']} seams, soldered {100 * r['soldered']:.1f} % ({r['missing_mm']:.0f} mm missing), within 1 mm {100 * r['within1']:.1f} % | error median {np.median(e):.2f} p95 {np.percentile(e, 95):.2f} max {e.max():.2f}"
              f" | beside the seam {r['beside_s']:.1f} s, {r['beside_mm']:.0f} mm | {r['pauses']} pauses, {r['pause_s']:.0f} s, longest {r['pause_max']:.1f} | camera out {r['blind_s']:.1f} s | reach {r['reach']} | {r['seconds']:.0f} s {r['fault'] or ''}")
    e = np.concatenate([r['errors'] for r in R])
    m = sum(r['metres'] for r in R)
    print(f"{'all':>24}: {sum(r['done'] for r in R)}/{sum(r['of'] for r in R)} seams over 95 %, soldered {100 * sum(r['soldered'] * r['metres'] for r in R) / m:.2f} % of {m:.1f} m ({sum(r['missing_mm'] for r in R):.0f} mm missing), within 1 mm {100 * sum(r['within1'] * r['metres'] for r in R) / m:.2f} %"
          f" | error median {np.median(e):.2f} p95 {np.percentile(e, 95):.2f} p99 {np.percentile(e, 99):.2f} max {e.max():.2f} | beside {sum(r['beside_s'] for r in R):.1f} of {sum(r['pressed_s'] for r in R):.0f} s, {sum(r['beside_mm'] for r in R):.0f} mm | {sum(r['pauses'] for r in R)} pauses, {sum(r['pause_s'] for r in R):.0f} s")
