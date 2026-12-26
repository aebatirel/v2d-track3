"""Summary of a gate run in parts (<task>_<seed>): python3 table_halves.py results/panda_gate"""
import glob, json, os, sys
from collections import Counter, defaultdict
D, T = sys.argv[1], defaultdict(list)
for p in sorted(glob.glob(D + '/*/trials.jsonl')):
    n = os.path.basename(os.path.dirname(p)); n = n.rsplit('_', 1)[0] if n[-1].isdigit() else n
    T[n] += [json.loads(l) for l in open(p)]
tot = ok = good = 0
print('| task | success | failures | sim s | peak speed / limit | peak accel. / limit | s over accel. limit |\n|---|---|---|---|---|---|---|')
for n, R in sorted(T.items()):
    k, M = sum(r['success'] for r in R), [r['motion'] for r in R if r.get('motion')]
    tot += len(R); ok += k; good += k >= 0.9 * len(R)
    f = ', '.join(f"{a} {b}" for a, b in Counter(r['failure'] for r in R if not r['success']).most_common())
    med = lambda v: sorted(v)[len(v) // 2]
    g = lambda key: [m.get(key, 0) for m in M] or [0]
    print(f"| {n} | {k}/{len(R)} | {f} | {med([r['sim_time_s'] for r in R]):.1f} | {max(g('v_share'))} | {max(g('a_share'))} | {med(g('a_over_s'))} |")
print(f'\n{ok}/{tot}; {good} of {len(T)} tasks at 90 % or more')
