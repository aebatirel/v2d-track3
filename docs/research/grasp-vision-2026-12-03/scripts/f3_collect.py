"""F3 table and verdicts (stepF3_prereg.md). Reads the hold list (f3_holds.py) and the runs <TAG>_ep<EP>_h<PHASE>/scores.json.
Per included hold and arm (R0, R70, RS): G1's D, F_min (settled F_min for RS), the squeeze used, on path / lift out of 8,
the 8-copy mean ADD AUC and the held object's own AUC; candidate counts when G1 is missing.
Usage: f3_collect.py HOLDS.json RUNS_DIR DT_TAG OUT.json   (DT_TAG '' for the 10 ms runs, e.g. 'dt2_' for the 2 ms ones)"""
import json, os, sys
import numpy as np
from scipy.stats import binomtest

HOLDS, RUNS, DT, OUT = sys.argv[1:5]
H = json.load(open(HOLDS)); ARMS = ['R0', 'R70', 'RS']
rows, missing_runs = [], []
for ep in sorted(H, key=int):
    for h in H[ep]:
        if not h['included']: continue
        row = dict(ep=int(ep), phase=h['phase'], object=h['object'], hand=h['hand'], ref_rise_cm=h['ref_rise_cm'], g=h['g'])
        for arm in ARMS:
            f = f'{RUNS}/{DT}{arm}_ep{ep}_h{h["phase"]}/scores.json'
            if not os.path.exists(f): missing_runs.append(f); row[arm] = None; continue
            S = json.load(open(f)); sel = S['holds'][0]; g1 = sel['arms'].get('G1'); r = S.get('arms', {}).get('G1', {})
            if g1 is None or 'missing' in r:
                row[arm] = dict(G1=False, on_path=0, lift=0, cand=sel['cand_stats']); continue
            x = r[h['object']]
            row[arm] = dict(G1=True, D_cm=g1['D_cm'], Fmin_N=g1['Fmin_N'], Fmin_settled_N=g1.get('Fmin_settled_N'), F_N=g1['F_N'],
                            width_mm=g1['width_mm'], on_path=x['on_path'], lift=x['lift'], mean=x['mean'], worst2=x['worst2'],
                            own_auc=round(float(np.mean([c['per_object'][h['object']] for c in x['copies']])), 3),
                            jaw_mm_mid_median=float(np.median([c['jaw_mm_at_mid'] for c in x['copies']])))
        rows.append(row)


def s(arm, rs): return sum((r[arm] or {}).get('on_path', 0) for r in rs)


both = [r for r in rows if r['R0'] and r['R70'] and r['R0']['G1']]
anyrs = [r for r in rows if r['R0'] and r['RS'] and (r['R0']['G1'] or r['RS']['G1'])]
V = {}
V['H-F70a'] = dict(R0=s('R0', both), R70=s('R70', both), holds=len(both),
                   verdict='not falsified' if s('R70', both) > s('R0', both) else 'falsified')
harm = [(r['ep'], r['object'], r['R0']['on_path'], r['R70']['on_path']) for r in both if r['R0']['on_path'] - r['R70']['on_path'] >= 3]
V['H-F70b'] = dict(harmed=harm, verdict='falsified' if harm else 'not falsified')
V['H-RS'] = dict(R0=s('R0', anyrs), RS=s('RS', anyrs), holds=len(anyrs),
                 verdict='not falsified' if s('RS', anyrs) > s('R0', anyrs) else 'falsified')
up = sum(r['R70']['on_path'] > r['R0']['on_path'] for r in both); dn = sum(r['R70']['on_path'] < r['R0']['on_path'] for r in both)
D = dict(sign_R70_vs_R0=dict(better=up, worse=dn, ties=len(both) - up - dn,
                             p_two_sided=(round(binomtest(up, up + dn).pvalue, 4) if up + dn else None)),
         share_ge6={a: f'{sum((r[a] or {}).get("on_path", 0) >= 6 for r in rows)}/{len(rows)}' for a in ARMS},
         no_G1={a: [(r['ep'], r['object'], r[a]['cand']) for r in rows if r[a] and not r[a]['G1']] for a in ARMS},
         missing_runs=missing_runs)
print(f'{"ep":>3} {"ph":>2} {"object":<16} {"hand":<5} {"rise":>5} | ' + ' | '.join(f'{a}: D  Fmin  F  on/lift own' for a in ARMS))
for r in rows:
    cells = []
    for a in ARMS:
        x = r[a]
        if x is None: cells.append('(not run)')
        elif not x['G1']: cells.append('no G1')
        else:
            fm = x['Fmin_settled_N'] if a == 'RS' else x['Fmin_N']
            cells.append(f'{x["D_cm"]:.1f} {fm if fm is not None else float("nan"):.1f} {x["F_N"]:.0f} {x["on_path"]}/{x["lift"]} {x["own_auc"]:.2f}')
    print(f'{r["ep"]:>3} {r["phase"]:>2} {r["object"]:<16} {r["hand"]:<5} {r["ref_rise_cm"]:>5.1f} | ' + ' | '.join(cells))
print('VERDICTS', json.dumps(V)); print('DESCRIPTIVE', json.dumps(D))
json.dump(dict(rows=rows, verdicts=V, descriptive=D), open(OUT, 'w'), indent=1)
