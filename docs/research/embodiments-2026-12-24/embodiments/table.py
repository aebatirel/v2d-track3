"""Summary of a gate folder: python3 table.py results/gate1  (writes summary.json, prints a markdown table)"""
import glob, json, os, sys
D = sys.argv[1]
S = {os.path.basename(os.path.dirname(p)): json.load(open(p)) for p in sorted(glob.glob(f'{D}/*/summary.json'))}
c = lambda s: '-' if s is None else f"{s['successes']}/{s['n']} [{s['wilson95'][0]:.2f}, {s['wilson95'][1]:.2f}]"
f = lambda s: '' if s is None else ', '.join(f'{k} {v}' for k, v in s['failures'].items() if v)
T = ('mug', 'tower', 'lid', 'slot', 'pour', 'rack', 'drawer', 'sorter')
print('| task | UR5e | failures | sim time (s) | SO-101 control | failures | sim time (s) |\n|---|---|---|---|---|---|---|')
for t in [*T, 'rack_changedlib']:
    u, s = S.get('ur5e_' + t), S.get('so101_' + t)
    if u or s: print(f"| {t} | {c(u)} | {f(u)} | {u and u['sim_time_s_median']} | {c(s)} | {f(s)} | {s and s['sim_time_s_median']} |")
rows = lambda n: {r['seed']: r for r in map(json.loads, open(f'{D}/{n}/trials.jsonl'))}
same = tot = 0
for t in T:
    if not (os.path.exists(f'{D}/stock_{t}/summary.json') and os.path.exists(f'{D}/so101_{t}/summary.json')): continue
    a, b = rows('stock_' + t), rows('so101_' + t)
    for k, r in a.items():
        x, y = ({i: v for i, v in q.items() if i != 'wall_s'} for q in (r, b[k])); tot += 1
        same += json.dumps(x, sort_keys=True) == json.dumps(y, sort_keys=True)
print(f'\nIdentity check (whole trial record incl. event log, stock runner vs this runner, SO-101): {same}/{tot} identical')
json.dump(S, open(f'{D}/summary.json', 'w'), indent=1)
