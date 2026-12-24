"""Milestone 6: old robot against smooth robot on the same scenes. m6_compare.py <old suffix> <smooth suffix>
Prints a table per task and the H15-H17 numbers (PLAN.md, milestone 6); --json for the numbers."""
import json
import os
import statistics as st
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
TASKS = ('tower', 'drawer', 'sorter', 'rack', 'mug', 'lid', 'slot', 'pour')


def load(t, kind, suf):
    p = f'{HERE}/results/m6/{t}_{kind}_{suf}/trials.jsonl'
    return {r['seed']: r for r in map(json.loads, open(p))} if os.path.exists(p) else {}


out, med = {}, lambda R, k: round(st.median(r['motion'][k] for r in R if r.get('motion')), 2)
for t in TASKS:
    a, b = load(t, 'kit', sys.argv[1]), load(t, 'smooth', sys.argv[2])
    both = [s for s in a if s in b and a[s].get('motion') and b[s].get('motion')]
    row = dict(n=(len(a), len(b)), ok=(sum(r['success'] for r in a.values()), sum(r['success'] for r in b.values())))
    if both:
        for k in ('motion_s', 'still_s', 'stops', 'homes', 'peak_dq', 'peak_ddq'):
            row[k] = (med([a[s] for s in both], k), med([b[s] for s in both], k))
        row['max_dq'] = tuple(max(x[s]['motion']['peak_dq'] for s in both) for x in (a, b))
        row['time_change'] = round(100 * (st.median(b[s]['motion']['motion_s'] / a[s]['motion']['motion_s'] for s in both) - 1), 1)
        row['still_change'] = round(100 * (st.median(b[s]['motion']['still_s'] / a[s]['motion']['still_s'] for s in both) - 1), 1)
    elif b:
        row['smooth_only'] = {k: med(b.values(), k) for k in ('motion_s', 'still_s', 'stops')}
    row['failures'] = tuple([f"{r['seed']}:{r['failure']}" for r in x.values() if not r['success']] for x in (a, b))
    out[t] = row
if '--json' in sys.argv:
    print(json.dumps(out, indent=1))
else:
    for t, r in out.items():
        print(t, {k: v for k, v in r.items()})
