"""Amendment 2 table: python3 compare_smooth.py results/smooth1"""
import json, statistics as st, sys
D = sys.argv[1]
T = ('mug', 'tower', 'lid', 'slot', 'pour', 'drawer', 'sorter')
load = lambda r, t: {x['seed']: x for x in map(json.loads, open(f'{D}/{r}_{t}/trials.jsonl'))}
med = lambda R, k: st.median(x['motion'][k] for x in R)
print('| task | success before | after | time s before | after | change | still s before | after | stops before | after | peak rad/s before | after | peak rad/s2 before | after |')
print('|' + '---|' * 14)
ta, sa, ka, kb = [], [], 0, 0
for t in [*T, 'rack', 'rack_changedlib']:
    a, b = load('ur5e', t), load('ur5e_smooth', t)
    k = [s for s in a if s in b and a[s].get('motion') and b[s].get('motion')]
    A, B = [a[s] for s in k], [b[s] for s in k]
    dt = [y['motion']['motion_s'] / x['motion']['motion_s'] - 1 for x, y in zip(A, B)]
    ds = [y['motion']['still_s'] / x['motion']['still_s'] - 1 for x, y in zip(A, B)]
    na, nb = sum(x['success'] for x in a.values()), sum(x['success'] for x in b.values())
    if t in T: ta += dt; sa += ds; ka += na; kb += nb
    pk = lambda R, q: max(x['motion'][q] for x in R)
    print(f"| {t} | {na}/{len(a)} | {nb}/{len(b)} | {med(A,'motion_s'):.1f} | {med(B,'motion_s'):.1f} | {100*st.median(dt):+.0f} % | {med(A,'still_s'):.1f} | {med(B,'still_s'):.1f} | {med(A,'stops'):.0f} | {med(B,'stops'):.0f} | {pk(A,'peak_dq'):.1f} | {pk(B,'peak_dq'):.1f} | {pk(A,'peak_ddq'):.0f} | {pk(B,'peak_ddq'):.0f} |")
    for n, R in (('before', a), ('after', b)):
        f = [f"{s}:{x['failure']}" for s, x in R.items() if not x['success']]
        if f and t in T: print(f'   <!-- {t} {n}: {f} -->')
print(f'\nSeven portable tasks, paired scenes: time {100*st.median(ta):+.1f} % (median), standing still {100*st.median(sa):+.1f} % (median), success {ka} -> {kb} of {20*len(T)}')
