"""Tables of milestone 7. python3 m7_report.py gates <suffix> [<suffix> ...]   |   python3 m7_report.py swap"""
import collections
import glob
import json
import sys
import numpy as np


def rows(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            r = json.loads(l)
            assert r['seed'] not in out, (f, r['seed'])
            out[r['seed']] = r
    return out


def wilson(k, n, z=1.96):
    p = k / n
    c, h = (p + z * z / (2 * n)) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f'{100 * (c - h):.0f}-{100 * (c + h):.0f}'


def fails(R):
    c = collections.Counter(r['failure'] for r in R if not r['success'])
    return ', '.join(f'{v} {k}' for k, v in c.most_common()) or '-'


def gates(suffixes):
    print('| task | ' + ' | '.join(f'{s}: success | time, s | failures (scene)' for s in suffixes) + ' |')
    for t in 'toybox bridge stove corner tower drawer sorter rack mug lid slot pour'.split():
        cells = []
        for s in suffixes:
            R = rows(f'results/m7/{t}_{s}/trials.jsonl')
            if not R:
                cells.append('- | - | -')
                continue
            T = [r['sim_time_s'] if 'sim_time_s' in r else r.get('motion', {}).get('motion_s', np.nan) for r in R.values() if r['success']]
            bad = ', '.join(f"{r['failure']} ({k})" for k, r in sorted(R.items()) if not r['success']) or '-'
            cells.append(f"{sum(r['success'] for r in R.values())}/{len(R)} | {np.median(T):.1f} | {bad}")
        print(f'| {t} | ' + ' | '.join(cells) + ' |')


def swap():
    res = {}
    print('| program | v5 | v6 | v6 - v5 | only v6 / only v5 | failures on v5 | failures on v6 |')
    for d in sorted(glob.glob('results/m7/swap/*_lib6')):
        name = d.split('/')[-1][:-5]
        a, b = rows(f'{d[:-1]}5/block*/trials.jsonl'), rows(f'{d}/block*/trials.jsonl')
        both = sorted(set(a) & set(b))
        ka, kb = sum(r['success'] for r in a.values()), sum(r['success'] for r in b.values())
        res[name] = (ka, len(a), kb, len(b))
        up = sum(b[s]['success'] and not a[s]['success'] for s in both)
        dn = sum(a[s]['success'] and not b[s]['success'] for s in both)
        print(f"| {name} | {ka}/{len(a)} | {kb}/{len(b)} ({wilson(kb, len(b))}) | {kb - ka if a else '-'} | {up} / {dn} | {fails(a.values()) if a else '-'} | {fails(b.values())} |")
    six = [v for k, v in res.items() if k.split('_')[0] in ('toybox', 'bridge')]
    if six:
        print('mean of the toybox and bridge programs, % : v5', np.mean([100 * a / max(n, 1) for a, n, _, _ in six]).round(1), 'v6', np.mean([100 * b / max(m, 1) for _, _, b, m in six]).round(1))


if __name__ == '__main__':
    gates(sys.argv[2:]) if sys.argv[1] == 'gates' else swap()
