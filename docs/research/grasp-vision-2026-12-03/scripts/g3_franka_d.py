"""G3 / H12-F (stepG_prereg.md, frozen 2026-12-07 09:38 UTC): the human's "where" as a soft prior for the Franka.
On F8a's census holds, among the candidates tied at G5's minimum F_min, the D rule picks the one nearest the human's
opposition pair (D_cm from the F8a D8 selection dumps, run with the pair). Outcomes = the census on-path counts (no new
rollouts; every score is against OUR reference).
Alignment per hold: candidate i's Fmin (1e-6 N) and width (0.1 mm) in the D8 dump must equal the census plan's (width) and
the plan's tie F_min; otherwise the hold is excluded. Holds without a pair (D_cm None) are excluded.
Falsified if D's on-path total <= the tie-set mean (random) on the included holds.
Usage: g3_franka_d.py G PLAN.json F8A_COLLECT.json OUT.json"""
import json
import sys

G, PLAN, COL, OUT = sys.argv[1:5]
P = json.load(open(PLAN)); C = {r['hold']: r for r in json.load(open(COL))['rows']}
rows, excl = [], []
for k, v in P.items():
    if k not in C:
        excl.append((k, 'no census row')); continue
    f = f'{G}/{v["W"]}/runs4/D8_{k}/cands_h0.json'
    try:
        D = {c['i']: c for c in json.load(open(f))}
    except FileNotFoundError:
        excl.append((k, 'no D8 dump')); continue
    tie = v['tie']; bad = []
    for t in tie:
        c = D.get(t['i'])
        if c is None or abs(c['Fmin'] - v['Fmin']) > 1e-6 or abs(c['width_mm'] - t['width_mm']) > 0.1:
            bad.append(t['i'])
    if bad:
        excl.append((k, f'misaligned {bad[:5]}')); continue
    if any(D[t['i']].get('D_cm') is None for t in tie):
        excl.append((k, 'no human pair')); continue
    on = {int(i): n for i, n in C[k]['on_path'].items()}
    dpick = min(tie, key=lambda t: (round(D[t['i']]['D_cm'], 6), t['i']))['i']
    srt = sorted(on.values(), reverse=True)
    rows.append(dict(hold=k, object=C[k]['object'], n_tie=len(tie), D=on[dpick], D_rank=1 + srt.index(on[dpick]),
                     D_pick=dpick, D_cm=round(D[dpick]['D_cm'], 1), com=C[k]['com'], order=C[k]['order'],
                     random=C[k]['random'], best=srt[0]))
tot = {r: round(sum(x[r] for x in rows), 3) for r in ('D', 'com', 'order', 'random', 'best')}
succ = {r: sum(x[r] >= 6 for x in rows) for r in ('D', 'com', 'order')}
V = ('INVALID: no holds' if not rows else 'not falsified' if tot['D'] > tot['random'] else 'falsified')
S = dict(included=len(rows), excluded=excl, totals=tot, successes=succ, H12_F=V)
print(json.dumps(S, indent=1))
for r in rows:
    print(f"{r['hold']:<8} {r['object']:<15} tie {r['n_tie']:>2} | D {r['D']} (#{r['D_rank']}, {r['D_cm']} cm) com {r['com']} "
          f"order {r['order']} random {r['random']} best {r['best']}")
json.dump(dict(summary=S, rows=rows), open(OUT, 'w'), indent=1)
