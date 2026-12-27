"""Verdicts on H32, H33, H34 (PLAN.md, retry option). python3 judge10.py <results dir>   with v71_retry0/ v71_retry3/ v7_retry0/ v7_retry3/ jobs/ in it.
Written before any fresh scene was run. Failures removed = net: (solved on - solved off) / failures off, so a scene that is lost counts against the option.
'open' = between the two thresholds. Also: how many of the failures with the option off ended at the 60 s limit (on: 180 s), because time alone could cure those."""
import json
import math
import os
import sys

from compare_retry import busy, load

SETS = [f'{t}_gemma{k}' for t in ('slidebox', 'chest') for k in (1, 2, 3)]


def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    m, h = (p + z * z / 2 / n) / d, z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d
    return max(0.0, m - h), min(1.0, m + h)


def pair(root, lib):
    A, B = {}, {}
    for s in SETS:
        a, b = (os.path.join(root, f'{lib}_retry{n}', s) for n in (0, 3))
        if not (os.path.isfile(os.path.join(a, 'summary.json')) and os.path.isfile(os.path.join(b, 'summary.json'))):
            print(f'  {lib} {s}: not there yet')
            continue
        A.update({(s, k): v for k, v in load(a).items()})
        B.update({(s, k): v for k, v in load(b).items()})
    K = sorted(set(A) & set(B))
    return K, A, B


def judged(good, bad):
    return 'holds' if good else 'FALSIFIED' if bad else 'open (between the thresholds)'


if __name__ == '__main__':
    root = sys.argv[1]
    for lib in ('v71', 'v7'):
        K, A, B = pair(root, lib)
        if not K:
            continue
        off, on = sum(A[k]['success'] for k in K), sum(B[k]['success'] for k in K)
        lost = [k for k in K if A[k]['success'] and not B[k]['success']]
        cured = [k for k in K if B[k]['success'] and not A[k]['success']]
        fails = len(K) - off
        slow = sum((not A[k]['success']) and (A[k].get('sim_time_s') or 0) >= 58 for k in K)
        gone, harm = (on - off) / max(1, fails), len(lost) / max(1, off)
        lo, hi = wilson(len(lost), off)
        print(f'{lib}: {len(K)} scenes, off {off}, on {on}; failures {fails}, of these at the 60 s limit {slow}; cured {len(cured)}, of these with a retry at work {sum(busy(B[k]) for k in cured)}; lost {lost}')
        print(f'   H32 failures removed {gone:.0%}: {judged(gone >= 0.5, gone < 0.25)}' + ('' if lib == 'v71' else '   (reported beside it; the verdict is the one on v7.1)'))
        print(f'   H33 lost {harm:.1%} (95% interval {lo:.1%} to {hi:.1%}): {judged(harm <= 0.01, harm >= 0.03)}' + ('' if lib == 'v71' else '   (as above)'))
    J = {}
    for t in ('slidebox', 'chest', 'bottle'):
        f = os.path.join(root, 'jobs', t, 'summary.json')
        if os.path.isfile(f):
            s = json.load(open(f))
            J[t] = 100 * s['successes'] / s['n']
            print(f"jobs {t}: {s['successes']} / {s['n']} {s['failures']} {s.get('other_failures')}")
    if len(J) == 3:
        print(f'   H34: {judged(min(J.values()) >= 97, min(J.values()) < 93)}')
