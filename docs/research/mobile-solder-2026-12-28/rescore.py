"""Score recorded runs again with the tip required to touch the metal: rescore.py <run dirs>
Why: until 2026-12-29 the iron counted as pressed whenever its spring was compressed by 0.8 mm while soldering, pausing or going back. A hard knock compresses the spring in the air as well."""
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

import scene
from sim import dense

UP = .0012                                                                # m over the metal: higher than this is not touching (solder already laid stands 0.4 mm)


def again(run):
    Z, J = np.load(run + '/run.npz'), json.load(open(run + '/score.json'))
    w = Z['work']
    on = w & (Z['tip'][:, 2] - scene.TOP < UP)
    e = 1000 * Z['err']
    truth = [dense(P) for P in scene.seams(J['layout'])]
    T = cKDTree(Z['tip'][on][:, :2]) if on.any() else cKDTree([[9., 9.]])
    share = [round(float(np.mean(T.query(P)[0] < .0015)), 4) for P in truth]
    if not on.any():
        return dict(layout=J['layout'], soldered_share=[0.0] * len(truth), before=J['soldered_share'], length=J['seams_m'], error_mm=None, error_before=J['error_mm'], pressed_s=0.0, air_s=round(float(w.sum() * .02), 2))
    f = lambda m: dict(median=round(float(np.median(e[m])), 2), p95=round(float(np.percentile(e[m], 95)), 2), max=round(float(e[m].max()), 2))
    return dict(layout=J['layout'], soldered_share=share, before=J['soldered_share'], length=J['seams_m'], error_mm=f(on), error_before=J['error_mm'], pressed_s=round(float(on.sum() * .02), 1), air_s=round(float((w & ~on).sum() * .02), 2))


if __name__ == '__main__':
    R = []
    for r in sys.argv[1:]:
        R.append(again(r))
        print(r[-24:], json.dumps(R[-1]))
    L = np.array([x for r in R for x in r['length']])
    for k in ('before', 'soldered_share'):
        print(k, 'length soldered %.2f %%' % (100 * np.sum(np.array([x for r in R for x in r[k]]) * L) / L.sum()), 'seams at 99 %% or more: %d of %d' % (sum(x >= .99 for r in R for x in r[k]), len(L)))
