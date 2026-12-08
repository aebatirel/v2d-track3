"""F4 verdicts and tables (stepF4_prereg.md). GT-free: everything is scored against OUR reference.
Usage: f4_collect.py F3_DIR F4_DIR F3_RESULTS_DIR OUT.json
  F3_DIR: F3 prep dir (holds.json, runs4/ with H2_R0_*, H2_R70_*, H3_*); F4_DIR: fresh-episode prep dir (holds.json, runs4/
  with F_* (2 ms, G1/G2/G3) and FC_* (10 ms, --close_speed)); F3_RESULTS_DIR: results/f3-20261206 (scores_dt2.json)."""
import json, os, sys
import numpy as np

F3, F4, R3, OUT = sys.argv[1:5]
TUN = [(22, 0, 'blue_cup', 'R70'), (41, 0, 'white_pot', 'R70'), (0, 1, 'white_pot_lid', 'R0'), (0, 0, 'white_pot', 'R0')]
POTS = [(0, 0), (42, 0), (43, 0)]


def load(d):
    f = f'{d}/scores.json'
    return json.load(open(f)) if os.path.exists(f) else None


def onp(S, arm, o):
    r = (S or {}).get('arms', {}).get(arm)
    return 0 if (r is None or 'missing' in r) else r[o]['on_path']


def floor_drift(log, o):
    for l in open(log):
        if l.startswith('FLOOR '): return json.loads(l.split(' ', 1)[1].rsplit(' ', 1)[0])['max_drift_cm'][o]


def exact_contact(d, S, h):
    """penetration estimate at g+3 (planned width - jaw), contacts and jaw at g+3, for the exact copy of G1."""
    t = np.load(f'{d}/trace_G1.npz'); g = h['g']; f = min(g + 3, len(t['NC']) - 1)
    w = S['holds'][0]['arms']['G1']['width_mm']; nc = int(t['NC'][f, 0].sum()); jaw = 2000 * float(t['JQ'][f, 0].mean())
    mid = min((h['hold'][0] + h['hold'][1]) // 2, len(t['NC']) - 1)
    return dict(width_mm=w, contacts_g3=nc, jaw_mm_g3=round(jaw, 1), pen_mm_g3=round(w - jaw, 1) if nc > 0 else None,
                contacts_mid=int(t['NC'][mid, 0].sum()), jaw_mm_mid=round(2000 * float(t['JQ'][mid, 0].mean()), 1))


H3h = json.load(open(f'{F3}/holds.json')); V, D = {}, {}
inc3 = [(int(ep), h) for ep in sorted(H3h, key=int) for h in H3h[ep] if h['included']]

# ---------------- H2
S2 = json.load(open(f'{R3}/scores_dt2.json'))
rows2, a = [], []
for ep, ph, o, arm in TUN:
    h = [x for e, x in inc3 if e == ep and x['phase'] == ph][0]; d = f'{F3}/runs4/H2_{arm}_ep{ep}_h{ph}'; S = load(d)
    c = exact_contact(d, S, h); c.update(ep=ep, object=o, arm=arm, on_path=onp(S, 'G1', o)); a.append(c)
    c['bad'] = (c['pen_mm_g3'] is not None and c['pen_mm_g3'] > 3.0) or (c['contacts_g3'] == 0 and c['jaw_mm_g3'] < 1.0)
V['H2a'] = dict(holds=a, verdict='falsified' if any(c['bad'] for c in a) else 'not falsified')
tot = {}
for arm in ('R0', 'R70'):
    s10 = s2 = 0
    for ep, h in inc3:
        o = h['object']; S = load(f'{F3}/runs4/H2_{arm}_ep{ep}_h{h["phase"]}'); x10 = onp(S, 'G1', o)
        x2 = onp(S2.get(f'dt2_{arm}_ep{ep}_h{h["phase"]}'), 'G1', o); s10 += x10; s2 += x2
        rows2.append(dict(ep=ep, object=o, arm=arm, on_path_10ms_cap=x10, on_path_2ms_F3=x2))
    tot[arm] = dict(cap_10ms=s10, f3_2ms=s2)
V['H2b'] = dict(totals=tot, verdict='not falsified' if all(abs(v['cap_10ms'] - v['f3_2ms']) <= 3 for v in tot.values()) else 'falsified')
D['H2_rows'] = rows2

# ---------------- H3 (F3 holds, 2 ms)
rows3 = []
for ep, h in inc3:
    o = h['object']; S = load(f'{F3}/runs4/H3_ep{ep}_h{h["phase"]}')
    sel = (S or {}).get('holds', [{}])[0].get('arms', {}) if S else {}
    rows3.append(dict(ep=ep, phase=h['phase'], object=o, **{k: onp(S, k, o) for k in ('G1', 'G2', 'G3')},
                      has={k: k in sel for k in ('G1', 'G2', 'G3')},
                      sel={k: dict(D_cm=v['D_cm'], Fmin_N=v['Fmin_N'], F_N=v['F_N'], width_mm=v['width_mm']) for k, v in sel.items() if k != 'G0'}))
pots = [r for r in rows3 if (r['ep'], r['phase']) in POTS]
V['H3a'] = dict(pots=[(r['ep'], r['G1'], r['G2'], r['G3']) for r in pots],
                verdict='not falsified' if any(max(r['G2'], r['G3']) >= 6 for r in pots) else 'falsified')
withg1 = [r for r in rows3 if r['has']['G1']]
s1, s3 = sum(r['G1'] for r in withg1), sum(r['G3'] for r in withg1)
harm = [(r['ep'], r['object'], r['G1'], r['G3']) for r in withg1 if r['G1'] - r['G3'] >= 3]
V['H3b'] = dict(G1=s1, G3=s3, G2=sum(r['G2'] for r in withg1), holds=len(withg1), harmed=harm,
                verdict='not falsified' if (s3 >= s1 - 3 and not harm) else 'falsified')
D['H3_rows'] = rows3

# ---------------- fresh holds (H1, H3c)
H4 = json.load(open(f'{F4}/holds.json')); rowsF = []
for ep in sorted(H4, key=int):
    for h in H4[ep]:
        if not h['included']:
            rowsF.append(dict(ep=int(ep), phase=h['phase'], object=h['object'], included=False, why=h['why'])); continue
        d = f'{F4}/runs4/F_ep{ep}_h{h["phase"]}'; S = load(d); o = h['object']
        if S is None:
            rowsF.append(dict(ep=int(ep), phase=h['phase'], object=o, included=True, run=False)); continue
        sel = S['holds'][0]['arms']; drift = floor_drift(d + '.log', o)
        SC = load(f'{F4}/runs4/FC_ep{ep}_h{h["phase"]}')
        r = dict(ep=int(ep), phase=h['phase'], object=o, hand=h['hand'], rise_cm=h['ref_rise_cm'], g=h['g'], included=True, run=True,
                 floor_drift_cm=drift, flag_unstable=bool(drift > 5.0), flag_g8=bool(h['g'] < 8), has_G1='G1' in sel,
                 G1=onp(S, 'G1', o), G2=onp(S, 'G2', o), G3=onp(S, 'G3', o), has_G3='G3' in sel,
                 G1_10ms_cap=(onp(SC, 'G1', o) if SC else None), G3_10ms_cap=(onp(SC, 'G3', o) if SC else None),
                 sel={k: dict(D_cm=v['D_cm'], Fmin_N=v['Fmin_N'], F_N=v['F_N'], width_mm=v['width_mm']) for k, v in sel.items() if k != 'G0'},
                 cand=S['holds'][0]['cand_stats'])
        r['flagged'] = r['flag_unstable'] or r['flag_g8']; r['success'] = r['G1'] >= 6
        rowsF.append(r)
run = [r for r in rowsF if r.get('run')]
fl = [r for r in run if r['flagged'] and r['has_G1']]; uf = [r for r in run if not r['flagged'] and r['has_G1']]
rate = lambda rs: (sum(r['success'] for r in rs) / len(rs)) if rs else None
if not fl:
    V['H1'] = dict(flagged=0, unflagged=len(uf), verdict='untested (no flagged fresh hold with a G1)')
else:
    bad = any(r['success'] for r in fl) or (uf and rate(fl) >= rate(uf))
    V['H1'] = dict(flagged=[(r['ep'], r['object'], r['G1']) for r in fl], rate_flagged=rate(fl), rate_unflagged=rate(uf),
                   verdict='falsified' if bad else 'not falsified')
V['H1']['flagged_without_G1'] = [(r['ep'], r['object']) for r in run if r['flagged'] and not r['has_G1']]
c3 = [r for r in run if r['has_G1'] or r['has_G3']]
V['H3c'] = dict(G1=sum(r['G1'] for r in c3), G3=sum(r['G3'] for r in c3), G2=sum(r['G2'] for r in c3), holds=len(c3),
                verdict='not falsified' if sum(r['G3'] for r in c3) >= sum(r['G1'] for r in c3) else 'falsified')
D['fresh_rows'] = rowsF
print(json.dumps(V, indent=1))
for r in rowsF:
    if not r.get('run'): print('FRESH', r); continue
    print(f"FRESH ep{r['ep']:>2} h{r['phase']} {r['object']:<15} rise {r['rise_cm']:>5.1f} g {r['g']:>3} drift {r['floor_drift_cm']:>5.1f} "
          f"flag {int(r['flagged'])} | G1 {r['G1']}/8 G2 {r['G2']}/8 G3 {r['G3']}/8 | 10ms cap G1 {r['G1_10ms_cap']} G3 {r['G3_10ms_cap']} | "
          + ' '.join(f"{k}: D {v['D_cm']} Fmin {v['Fmin_N']} F {v['F_N']}" for k, v in r['sel'].items()))
json.dump(dict(verdicts=V, descriptive=D), open(OUT, 'w'), indent=1)
