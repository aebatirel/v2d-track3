"""Retry option off against on, scene by scene. python3 compare_retry.py <dir of the off arm> <dir of the on arm>   (each holds <set>/trials.jsonl)
per set: solved off, solved on, failures cured, solved scenes lost (H33), share of the failures removed (H32), scenes where a retry did something, simulated time."""
import json
import os
import sys


def load(d):
    return {r['seed']: r for r in map(json.loads, open(os.path.join(d, 'trials.jsonl')))}


def busy(r):
    """A run was repeated or an action repaired."""
    E = r['log'].get('events', [])
    return any(e['ev'] in ('retry_from', 'repair', 'retry_put_down') for e in E) or any(e['ev'] == 'job' and e['attempt'] > 1 for e in E)


if __name__ == '__main__':
    a, b = sys.argv[1:3]
    tot = [0] * 6
    print('| set | scenes | off | on | cured | lost | failures removed | retry at work | s per scene off / on |\n|---|---|---|---|---|---|---|---|---|')
    for s in sorted(x for x in os.listdir(b) if os.path.isfile(os.path.join(a, x, 'trials.jsonl')) and os.path.isfile(os.path.join(b, x, 'trials.jsonl'))):
        A, B = load(os.path.join(a, s)), load(os.path.join(b, s))
        k = sorted(set(A) & set(B))
        off, on = sum(A[i]['success'] for i in k), sum(B[i]['success'] for i in k)
        cured, lost = [i for i in k if B[i]['success'] and not A[i]['success']], [i for i in k if A[i]['success'] and not B[i]['success']]
        t = [sum(X[i].get('sim_time_s') or 0 for i in k) / max(1, len(k)) for X in (A, B)]
        n = len(k)
        for j, v in enumerate((n, off, on, len(cured), len(lost), sum(busy(B[i]) for i in k))):
            tot[j] += v
        print(f'| {s} | {n} | {off} | {on} | {len(cured)} | {len(lost)}{" " + str(lost) if lost else ""} | {(on - off) / max(1, n - off):.0%} | {sum(busy(B[i]) for i in k)} | {t[0]:.1f} / {t[1]:.1f} |')
    n, off, on, c, l, w = tot
    print(f'| **all** | {n} | {off} | {on} | {c} | {l} | {(on - off) / max(1, n - off):.0%} | {w} | |')
    print(f'\nlost of the scenes solved with the option off: {l} of {off} = {l / max(1, off):.1%}')
