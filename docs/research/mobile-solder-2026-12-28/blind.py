"""What if the arm did not look? Computed from a run, not simulated: an arm that knows the seams perfectly and trusts the cart's programme (start, speed, straight ahead) would put its tip here.
python3 blind.py <run dirs...>"""
import json
import sys

import numpy as np
for d in sys.argv[1:]:
    Z, s = np.load(f'{d}/run.npz'), json.load(open(f'{d}/score.json'))
    t, w, b = Z['t'], Z['work'], Z['base']
    x = s['plan']['speed'] * np.where(t < 1, 0, np.where(t < 2, (t - 1) ** 2 / 2, t - 1.5))         # the programme: wait 1 s, ramp 1 s, constant speed
    prog = np.c_[b[0, 0] + np.minimum(x, s['plan']['distance']), np.full(len(t), b[0, 1])]
    r = Z['tip'][:, :2] - prog
    c, k = np.cos(Z['turn']), np.sin(Z['turn'])
    tip = b[:, :2] + np.c_[c * r[:, 0] - k * r[:, 1], k * r[:, 0] + c * r[:, 1]]
    e = 1000 * np.linalg.norm(tip - Z['tip'][:, :2], axis=1)[w]
    print(f"{d}: tip off by median {np.median(e):.1f} mm, at the end {e[-1]:.1f} mm; seeing arm median {np.median(1000 * Z['err'][w]):.2f} mm")
