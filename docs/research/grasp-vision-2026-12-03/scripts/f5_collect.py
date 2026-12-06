"""F5 verdicts and tables (stepF5_prereg.md). GT-free: every score compares against OUR reference.
Usage: f5_collect.py F3_DIR F4_DIR F3_RESULTS_DIR F4_RESULTS_DIR OUT.json
  F3_DIR / F4_DIR: prep dirs with holds.json and runs4/ (GS10_R0, GS10_R70, GS2_R0, GS2_R70, H5, H6 runs);
  F3_RESULTS_DIR: results/f3-20261206 (scores_dt2.json: plain 2 ms R0 / R70 on F3's holds);
  F4_RESULTS_DIR: results/f4-20261206 (scores_f3holds.json: H3_* = G1 / G2 / G3 at 2 ms; scores_fresh.json: F_* likewise)."""
import json, os, sys
import numpy as np

F3, F4, R3, R4, OUT = sys.argv[1:6]
TUN = [(22, 0, 'blue_cup', 'R70'), (41, 0, 'white_pot', 'R70'), (0, 1, 'white_pot_lid', 'R0'), (0, 0, 'white_pot', 'R0')]
POTS = [(0, 0, 'f3'), (26, 0, 'f3'), (41, 0, 'f3'), (42, 0, 'f3'), (43, 0, 'f3'), (45, 0, 'f3'), (2, 0, 'f4'), (27, 0, 'f4'), (44, 0, 'f3')]
LID_ON = [(0, 0, 'f3'), (2, 0, 'f4')]
HANDLE = [(0, 0, 'f3'), (26, 0, 'f3'), (42, 0, 'f3'), (43, 0, 'f3'), (2, 0, 'f4'), (27, 0, 'f4')]
DIRS = {'f3': F3, 'f4': F4}


def load(d):
    f = f'{d}/scores.json'
    return json.load(open(f)) if os.path.exists(f) else None


def onp(S, arm, o):
    r = (S or {}).get('arms', {}).get(arm)
    return None if (r is None or 'missing' in r) else r[o]['on_path']


def sel(S, arm):
    return (S or {}).get('holds', [{}])[0].get('arms', {}).get(arm)


def exact_contact(d, S, h, arm='G1'):
    t = np.load(f'{d}/trace_{arm}.npz'); g = h['g']; f = min(g + 3, len(t['NC']) - 1)
    w = sel(S, arm)['width_mm']; nc = int(t['NC'][f, 0].sum()); jaw = 2000 * float(t['JQ'][f, 0].mean())
    return dict(width_mm=w, contacts_g3=nc, jaw_mm_g3=round(jaw, 1), pen_mm_g3=round(w - jaw, 1) if nc > 0 else None)


S2 = json.load(open(f'{R3}/scores_dt2.json')); S4a = json.load(open(f'{R4}/scores_f3holds.json')); S4f = json.load(open(f'{R4}/scores_fresh.json'))
HH = {k: json.load(open(f'{DIRS[k]}/holds.json')) for k in DIRS}
inc = {k: [(int(e), h) for e in sorted(HH[k], key=int) for h in HH[k][e] if h['included']] for k in DIRS}
hold = lambda k, e, ph: [h for x, h in inc[k] if x == e and h['phase'] == ph][0]
run = lambda k, tag, e, ph: f'{DIRS[k]}/runs4/{tag}_ep{e}_h{ph}'


def plain2(k, e, ph, arm, o):
    """F3 / F4 plain 2 ms on-path: F3 holds R0 / R70 from F3's dt2 runs; G1 / G2 / G3 from F4's H3 (F3 holds) or F (fresh)."""
    if arm in ('R0', 'R70'): return onp(S2.get(f'dt2_{arm}_ep{e}_h{ph}'), 'G1', o) if k == 'f3' else onp(S4f.get(f'F_ep{e}_h{ph}'), 'G1', o)
    return onp(S4a.get(f'H3_ep{e}_h{ph}') if k == 'f3' else S4f.get(f'F_ep{e}_h{ph}'), arm, o)


def plain_sel(k, e, ph, arm):
    return sel(S4a.get(f'H3_ep{e}_h{ph}') if k == 'f3' else S4f.get(f'F_ep{e}_h{ph}'), arm)


V, D = {}, {}
# ---------------------------------------------------------------- H2'
a = []
for e, ph, o, arm in TUN:
    h = hold('f3', e, ph); d = run('f3', f'GS10_{arm}', e, ph); S = load(d)
    c = exact_contact(d, S, h); c.update(ep=e, object=o, arm=arm, on_path_10=onp(S, 'G1', o))
    c['bad'] = (c['pen_mm_g3'] is not None and c['pen_mm_g3'] > 3.0) or (c['contacts_g3'] == 0 and c['jaw_mm_g3'] < 1.0); a.append(c)
V['H2pa'] = dict(holds=a, verdict='falsified' if any(c['bad'] for c in a) else 'not falsified')
rows, tot = [], {}
for arm in ('R0', 'R70'):
    s10 = s2 = sp = 0
    for e, h in inc['f3']:
        o = h['object']; x10 = onp(load(run('f3', f'GS10_{arm}', e, h['phase'])), 'G1', o) or 0
        x2 = onp(load(run('f3', f'GS2_{arm}', e, h['phase'])), 'G1', o) or 0; xp = plain2('f3', e, h['phase'], arm, o) or 0
        s10 += x10; s2 += x2; sp += xp
        rows.append(dict(set='f3', ep=e, phase=h['phase'], object=o, arm=arm, gs10=x10, gs2=x2, plain2=xp))
    tot[arm] = dict(gs10=s10, gs2=s2, plain2=sp)
V['H2pb'] = dict(totals=tot, verdict='not falsified' if all(abs(v['gs10'] - v['gs2']) <= 3 for v in tot.values()) else 'falsified')
for e, h in inc['f4']:
    o = h['object']
    rows.append(dict(set='f4', ep=e, phase=h['phase'], object=o, arm='R0', gs10=onp(load(run('f4', 'GS10_R0', e, h['phase'])), 'G1', o),
                     gs2=onp(load(run('f4', 'GS2_R0', e, h['phase'])), 'G1', o), plain2=plain2('f4', e, h['phase'], 'R0', o)))
D['H2p_rows'] = rows
fr = [r for r in rows if r['set'] == 'f4']
D['H2p_fresh'] = dict(gs10=sum(r['gs10'] or 0 for r in fr), gs2=sum(r['gs2'] or 0 for r in fr), plain2=sum(r['plain2'] or 0 for r in fr),
                      diff_ge2=sum(abs((r['gs10'] or 0) - (r['gs2'] or 0)) >= 2 for r in fr),
                      flips=sum(((r['gs10'] or 0) >= 6) != ((r['gs2'] or 0) >= 6) for r in fr))
allr = [r for r in rows]
D['H2p_flips_all'] = dict(diff_ge2=sum(abs((r['gs10'] or 0) - (r['gs2'] or 0)) >= 2 for r in allr),
                          flips=sum(((r['gs10'] or 0) >= 6) != ((r['gs2'] or 0) >= 6) for r in allr), n=len(allr),
                          law_flips_2ms=sum(((r['gs2'] or 0) >= 6) != ((r['plain2'] or 0) >= 6) for r in allr))

# ---------------------------------------------------------------- H5
r5 = []
for k in DIRS:
    for e, h in inc[k]:
        o = h['object']; S = load(run(k, 'H5', e, h['phase'])); s4 = sel(S, 'G4')
        r5.append(dict(set=k, ep=e, phase=h['phase'], object=o, G4=onp(S, 'G4', o), G1=plain2(k, e, h['phase'], 'G1', o),
                       G2=plain2(k, e, h['phase'], 'G2', o), G4_sel=s4, G2_sel=plain_sel(k, e, h['phase'], 'G2'),
                       G4_is_G2=(s4 is not None and plain_sel(k, e, h['phase'], 'G2') is not None and
                                 all(s4[x] == plain_sel(k, e, h['phase'], 'G2')[x] for x in ('D_cm', 'Fmin_N', 'width_mm', 'approach_up')))))
S44 = load(run('f3', 'H5', 44, 0))
r44 = dict(set='f3', ep=44, phase=0, object='white_pot', G4=onp(S44, 'G4', 'white_pot'), G2=onp(S44, 'G2', 'white_pot'), G1=None,
           G4_sel=sel(S44, 'G4'), G2_sel=sel(S44, 'G2'), floor_drift_cm=(S44 or {}).get('floor', {}).get('max_drift_cm', {}).get('white_pot'))
r5.append(r44)
find = lambda e, ph: [r for r in r5 if r['ep'] == e and r['phase'] == ph][0]
pots = [find(e, ph) for e, ph, _ in POTS]
V['H5a'] = dict(pots=[(r['ep'], r['G4']) for r in pots], successes=sum((r['G4'] or 0) >= 6 for r in pots),
                verdict='not falsified' if sum((r['G4'] or 0) >= 6 for r in pots) >= 5 else 'falsified')
lid = [find(e, ph) for e, ph, _ in LID_ON]
V['H5b'] = dict(pots=[(r['ep'], r['G4']) for r in lid], verdict='not falsified' if any((r['G4'] or 0) >= 6 for r in lid) else 'falsified')
okg1 = [r for r in r5 if r['G1'] is not None and r['G1'] >= 6]
harm = [(r['ep'], r['object'], r['G1'], r['G4']) for r in okg1 if r['G1'] - (r['G4'] or 0) >= 3]
V['H5c'] = dict(holds=[(r['ep'], r['object'], r['G1'], r['G4']) for r in okg1], harmed=harm, verdict='falsified' if harm else 'not falsified')
V['ep44'] = dict(G2=r44['G2'], G4=r44['G4'], floor_drift_cm=r44['floor_drift_cm'])
D['H5_rows'] = r5

# ---------------------------------------------------------------- H6
r6 = []
for k in DIRS:
    for e, h in inc[k]:
        o = h['object']; S = load(run(k, 'H6', e, h['phase'])); s1 = sel(S, 'G1'); p1 = plain_sel(k, e, h['phase'], 'G1')
        r6.append(dict(set=k, ep=e, phase=h['phase'], object=o, G1_torsion=onp(S, 'G1', o), G1_plain=plain2(k, e, h['phase'], 'G1', o),
                       same_selection=(s1 is None and p1 is None) or (s1 is not None and p1 is not None and
                                                                     all(s1[x] == p1[x] for x in ('D_cm', 'Fmin_N', 'width_mm')))))
fh = lambda e, ph: [r for r in r6 if r['ep'] == e and r['phase'] == ph][0]
hd = [fh(e, ph) for e, ph, _ in HANDLE]
V['H6'] = dict(pots=[(r['ep'], r['G1_plain'], r['G1_torsion']) for r in hd],
               verdict='not falsified' if any((r['G1_torsion'] or 0) >= 6 for r in hd) else 'falsified')
D['H6_rows'] = r6
D['H6_totals'] = dict(torsion=sum(r['G1_torsion'] or 0 for r in r6), plain=sum(r['G1_plain'] or 0 for r in r6),
                      selection_changed=[(r['ep'], r['object']) for r in r6 if not r['same_selection']])

print(json.dumps(V, indent=1))
print('H2p fresh', D['H2p_fresh'], 'all', D['H2p_flips_all'])
for r in rows: print(f"H2p {r['set']} ep{r['ep']:>2} h{r['phase']} {r['object']:<15} {r['arm']:<3} gated 10ms {r['gs10']} gated 2ms {r['gs2']} plain 2ms {r['plain2']}")
for r in r5:
    s = r['G4_sel'] or {}
    print(f"H5 {r['set']} ep{r['ep']:>2} h{r['phase']} {r['object']:<15} G1 {r['G1']} G2 {r['G2']} G4 {r['G4']} | G4 D {s.get('D_cm')} Fmin {s.get('Fmin_N')} "
          f"w {s.get('width_mm')} up {s.get('approach_up')} other {s.get('pen_other_mm')} | G4=G2 {r.get('G4_is_G2')}")
for r in r6: print(f"H6 {r['set']} ep{r['ep']:>2} h{r['phase']} {r['object']:<15} G1 plain {r['G1_plain']} torsion {r['G1_torsion']} same_sel {r['same_selection']}")
print('H6 totals', D['H6_totals'])
json.dump(dict(verdicts=V, descriptive=D), open(OUT, 'w'), indent=1)
