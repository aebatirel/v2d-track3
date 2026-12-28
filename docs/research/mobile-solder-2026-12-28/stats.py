"""Numbers of finished runs, for the rough cart: python3 stats.py <run dirs...>    (reads the truth: scoring only)
ride: where the tip would go if the arm held still, i.e. the shake at the tip, against its own 2 s average."""
import json
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d


def ride(Z):
    """Sideways, ahead and up-down shake (mm) at the working place, 50 Hz."""
    q = Z['q']
    w, x, y, z = q[:, 3:7].T
    R = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y), 2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x), 2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)
    P = 1000 * (q[:, :3] + R @ np.array([.12, .56, .70]))
    return P - uniform_filter1d(P, 100, axis=0)


if __name__ == '__main__':
    E = []
    for f in sys.argv[1:]:
        Z, s = np.load(f'{f}/run.npz'), json.load(open(f'{f}/score.json'))
        w, e, r = Z['work'], 1000 * Z['err'], ride(Z)
        so = Z['state'] == 'solder'
        e_ = e[w]
        E.append(e_)
        print(f"{f[-22:]:>22}: shake rms {np.sqrt((r[w][:, :2] ** 2).sum(1).mean()):.2f} largest {np.hypot(*r[w][:, :2].T).max():.1f} up-down {np.abs(r[w][:, 2]).max():.1f} | error median {np.median(e_):.2f} p95 {np.percentile(e_, 95):.2f} p99 {np.percentile(e_, 99):.2f} max {e_.max():.2f}"
              f" within 1 mm {100 * (e_ < 1).mean():.1f} % | push {Z['force'][so].min():.1f}-{Z['force'][so].max():.1f} N, off the metal {100 * (Z['force'][so] < .4).mean():.1f} % | soldered {s['soldered_share']} runs {s['runs']}")
    e = np.concatenate(E)
    print(f"{'all':>22}: error median {np.median(e):.2f} p95 {np.percentile(e, 95):.2f} p99 {np.percentile(e, 99):.2f} max {e.max():.2f} within 1 mm {100 * (e < 1).mean():.1f} %")
