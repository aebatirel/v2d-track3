"""Scores of test_drift.sh, old against new arm: python3 score_drift.py <out dir> [scores.json]    (reads the truth: scoring only)
Every number per condition and arm over all its panels. "beside": iron pressed on the metal, more than so many mm beside the seam."""
import glob
import json
import os
import sys

import numpy as np

from drift import AFTER, blind, pauses, wrong
from quality import numbers


def after_work(Z):
    """After the last seam, while the arm looks for another one: mm the belief is off, mm/s of the iron, m/s2 at the foot. (The search itself swings the iron at some 280 mm/s.)"""
    k = np.nonzero(np.isin(Z['state'], ['solder', 'back', 'hold', 'touch']))[0][-1] + 50
    if k >= len(Z['t']) - 5:
        return 0.0, 0.0, 0.0
    v = np.hypot(*np.gradient(1000 * Z['tip'][:, :2], axis=0).T) * 50
    return float(np.hypot(*wrong(Z)[k:].T).max()), float(np.percentile(v[k:], 99.8)), float(Z['jolt'][k:].max())


def score(fs):
    B, P, R, E, T, away = [], [], [], [], 0.0, {2: 0.0, 3: 0.0, 5: 0.0}
    for f in fs:
        Z = np.load(f + '/run.npz')
        b, x = blind(Z)
        B, P, T = B + b, P + pauses(Z), max(T, x)
        E.append(after_work(Z))
        R.append(numbers(f))
        for k in away:
            away[k] += float((R[-1]['errors'] > k).sum() * .02)
    B, P, e = np.array(B), np.array(P), np.concatenate([r['errors'] for r in R])
    m = sum(r['metres'] for r in R)
    rms = {x: (round(float(np.sqrt((v ** 2).mean())), 2), round(float(v.max()), 1), len(v)) for x in AFTER for v in [B[B[:, 0] == x, 1]] if len(v)}
    return dict(panels=[r['panel'] for r in R], seams=f"{sum(r['done'] for r in R)}/{sum(r['of'] for r in R)}", faults=[r['fault'] for r in R if r['fault']], soldered=round(100 * sum(r['soldered'] * r['metres'] for r in R) / m, 3),
                belief_rms_worst_n=rms, longest_blind_s=round(T, 1), pauses=len(P), stray_median=round(float(np.median(P[:, 2])), 1), stray_worst=round(float(P[:, 2].max()), 1), stray_over_1cm=int((P[:, 2] > 10).sum()), stray_over_2cm=int((P[:, 2] > 20).sum()),
                fastest_mm_s=round(float(P[:, 3].max())), foot_m_s2=round(float(P[:, 4].max()), 1), metal_median=round(float(np.median(e)), 2), metal_p95=round(float(np.percentile(e, 95)), 2), metal_worst=round(float(e.max()), 1),
                after_work_belief_mm_iron_mm_s_foot_m_s2=[round(x, 1) for x in np.max(E, 0)],
                beside_s={k: round(v, 2) for k, v in away.items()}, pause_s_per_panel=round(sum(r['pause_s'] for r in R) / len(R), 1))


if __name__ == '__main__':
    d, S = sys.argv[1].rstrip('/'), {}
    for c in ('long', 'knock', 'usual'):
        for a in ('new', 'old'):
            fs = sorted(f for f in glob.glob(f'{d}/{a}_{c}/*') if os.path.exists(f + '/score.json'))
            if fs:
                s = S[f'{a}_{c}'] = score(fs)
                print(f'== {c}, {a} arm\n   ' + '\n   '.join(f'{k}: {v}' for k, v in s.items()))
    if len(sys.argv) > 2:
        json.dump(S, open(sys.argv[2], 'w'), indent=1)
