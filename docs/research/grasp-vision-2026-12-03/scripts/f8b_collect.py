"""F8b verdicts (stepF8b_prereg.md). Usage: f8b_collect.py G F7_SCORES.json OUT.json"""
import json, os, sys
G, F7S, OUT = sys.argv[1:4]; F7 = json.load(open(F7S)); OK = 6
H = [('f3', 0, 0), ('f3', 0, 1), ('f4', 2, 0), ('f4', 2, 1), ('f4', 12, 0), ('f3', 13, 0), ('f3', 26, 0), ('f4', 27, 0)]
B = [('f3', 23, 0), ('f3', 24, 0), ('f3', 24, 1)]
rows = []
for W, ep, h in H + B:
    f7 = F7.get(f'{W}_Q9_ep{ep}_h{h}'); f = f'{G}/{W}/runs4/SC8_ep{ep}_h{h}/scores.json'
    S = json.load(open(f)) if os.path.exists(f) else None; o = (S or f7)['holds'][0]['object']
    g5 = (S['arms'].get('G5') or {}).get(o, {}) if S else {}
    a7 = f7['holds'][0]['arms'].get('G5') if f7 else None; a8 = S['holds'][0]['arms'].get('G5') if S else None
    rows.append(dict(ep=ep, phase=h, object=o, board=(W, ep, h) in B, F7=(f7['arms'].get('G5') or {}).get(o, {}).get('on_path') if f7 else None,
                     F8b=g5.get('on_path'), F8b_lift=g5.get('lift'), kept=S['holds'][0]['cand_stats'].get('kept') if S else None,
                     same_grip=(a7 is not None and a8 is not None and (a7['width_mm'], a7['Fmin_N']) == (a8['width_mm'], a8['Fmin_N'])),
                     floor_F7=f7['floor']['max_drift_cm'].get(o) if f7 else None, floor_F8b=S['floor']['max_drift_cm'].get(o) if S else None))
R = [r for r in rows if not r['board']]
miss = [(r['ep'], r['phase']) for r in R if r['F8b'] is None]
t7 = sum(r['F7'] or 0 for r in R); t8 = sum(r['F8b'] or 0 for r in R)
big = [(r['ep'], r['phase'], r['F7'], r['F8b']) for r in R if (r['F7'] or 0) >= OK and (r['F7'] or 0) - (r['F8b'] or 0) >= 3]
V = dict(S2=dict(F7=t7, F8b=t8, verdict='not falsified' if t8 > t7 and not miss else 'falsified'),
         S3=dict(big_losses=big, verdict='not falsified' if not big and not miss else 'falsified'), missing=miss)
V['decision'] = 'adopt scene_consistency' if all(V[k]['verdict'] == 'not falsified' for k in ('S2', 'S3')) else 'do not adopt'
print(json.dumps(V, indent=1))
for r in rows: print(r)
json.dump(dict(verdicts=V, rows=rows), open(OUT, 'w'), indent=1)
