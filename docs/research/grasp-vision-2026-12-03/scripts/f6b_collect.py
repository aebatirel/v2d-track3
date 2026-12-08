"""F6b verdicts (stepF6b_prereg.md, frozen 13:48 UTC). Held-out eval episodes, GT-free: every score compares against OUR
reference; eval episodes have no ground truth we may read and none is read.
Usage: f6b_collect.py F6E_DIR OUT.json   (F6E_DIR: holds.json and runs4/E6_ep<N>_h<phase>)"""
import json, os, sys

W, OUT = sys.argv[1:3]
H = json.load(open(f'{W}/holds.json'))
rows = []
for ep in sorted(H, key=int):
    for h in H[ep]:
        if not h['included']: continue
        f = f'{W}/runs4/E6_ep{ep}_h{h["phase"]}/scores.json'; S = json.load(open(f)) if os.path.exists(f) else None
        o = h['object']; r = dict(ep=int(ep), phase=h['phase'], object=o, g=h['g'], ref_rise_cm=h['ref_rise_cm'], ran=S is not None)
        if S:
            hs = S['holds'][0]; r['cand'] = {k: hs['cand_stats'].get(k) for k in ('kept', 'load_feasible', 'thin_kept')}
            for arm in ('G2', 'G4', 'G5'):
                a = S['arms'].get(arm, {}); s = hs['arms'].get(arm)
                r[arm] = None if (not a or 'missing' in a) else a[o]['on_path']
                r[arm + '_lift'] = None if (not a or 'missing' in a) else a[o]['lift']
                r[arm + '_sel'] = None if s is None else {k: s.get(k) for k in ('Fmin_N', 'F_N', 'width_mm', 'approach_up', 'pen_other_mm', 'thin')}
        rows.append(r)
pots = [r for r in rows if r['object'] == 'white_pot']
thin = lambda r, a: (r.get(a + '_sel') or {}).get('thin')
body = [r for r in pots if r.get('G5_sel') and thin(r, 'G5') is False]
ok = [r for r in body if (r['G5'] or 0) >= 6]
V = {}
V['E1'] = dict(body_G5_holds=[(r['ep'], r['G5']) for r in body], successes=len(ok),
               verdict='untestable' if not body else ('not falsified' if 2 * len(ok) >= len(body) else 'falsified'))
pairs = [(r['ep'], a, r['G5'], r[a]) for r in body for a in ('G2', 'G4') if r.get(a + '_sel') and thin(r, a) is True]
win = [p for p in pairs if (p[2] or 0) - (p[3] or 0) >= 3]
V['E2'] = dict(pairs=pairs, wins=len(win), verdict='untestable' if not pairs else ('not falsified' if 2 * len(win) >= len(pairs) else 'falsified'))
fb = [r for r in pots if r.get('G5_sel') and thin(r, 'G5') is True]
V['E3'] = dict(thin_G5_holds=[(r['ep'], r['G5']) for r in fb],
               verdict='untestable' if not fb else ('falsified' if any((r['G5'] or 0) >= 6 for r in fb) else 'not falsified'))
V['pots_without_G5'] = [r['ep'] for r in pots if not r.get('G5_sel')]
tot = {a: sum(r.get(a) or 0 for r in pots) for a in ('G2', 'G4', 'G5')}
tot_all = {a: sum(r.get(a) or 0 for r in rows) for a in ('G2', 'G4', 'G5')}
print(json.dumps(V, indent=1)); print('pot totals', tot, '| all holds', tot_all)
for r in rows:
    print(f"ep{r['ep']:>2} h{r['phase']} {r['object']:<14} g {r['g']:>3} | G2 {r.get('G2')} G4 {r.get('G4')} G5 {r.get('G5')} | lift {r.get('G2_lift')}/{r.get('G4_lift')}/{r.get('G5_lift')} "
          f"| thin {thin(r, 'G2')}/{thin(r, 'G4')}/{thin(r, 'G5')} | Fmin {[(r.get(a + '_sel') or {}).get('Fmin_N') for a in ('G2', 'G4', 'G5')]} "
          f"| other {[(r.get(a + '_sel') or {}).get('pen_other_mm') for a in ('G2', 'G4', 'G5')]} | cand {r.get('cand')}")
json.dump(dict(verdicts=V, pot_totals=tot, all_totals=tot_all, rows=rows), open(OUT, 'w'), indent=1)
