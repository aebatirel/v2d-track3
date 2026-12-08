"""F6a verdicts and tables (stepF6_prereg.md, amendment 1). GT-free: every score compares against OUR reference; the
approach diagnostics use the simulated trace of the exact copy only.
Usage: f6_collect.py F3_DIR F4_DIR F4_RESULTS_DIR OUT.json
  F3_DIR / F4_DIR: prep dirs with holds.json and runs4/ (P7, R7, B8, B8P, B8R runs);
  F4_RESULTS_DIR: results/f4-20261206 (scores_f3holds.json: H3_* = plain G1 / G2 / G3 at 2 ms; scores_fresh.json: F_*)."""
import json, os, sys
import numpy as np
from scipy.spatial.transform import Rotation as Rot

F3, F4, R4, OUT = sys.argv[1:5]
DIRS = {'f3': F3, 'f4': F4}
PUSHED = [('f4', 2, 0), ('f4', 27, 0), ('f3', 42, 0)]
OK6 = [('f3', 0, 1), ('f3', 22, 0), ('f3', 22, 1), ('f3', 41, 0), ('f3', 45, 0), ('f4', 21, 0)]
LIDOFF = [('f3', 26, 0), ('f3', 41, 0), ('f3', 42, 0), ('f3', 43, 0), ('f3', 45, 0), ('f4', 27, 0), ('f3', 44, 0)]
S4a = json.load(open(f'{R4}/scores_f3holds.json')); S4f = json.load(open(f'{R4}/scores_fresh.json'))
HH = {k: json.load(open(f'{DIRS[k]}/holds.json')) for k in DIRS}
inc = [(k, int(e), h['phase'], h['object'], h['g']) for k in DIRS for e in sorted(HH[k], key=int) for h in HH[k][e] if h['included']]
inc.append(('f3', 44, 0, 'white_pot', 75))
obj = {(k, e, ph): o for k, e, ph, o, g in inc}; gfr = {(k, e, ph): g for k, e, ph, o, g in inc}


def load(k, tag, e, ph):
    f = f'{DIRS[k]}/runs4/{tag}_ep{e}_h{ph}/scores.json'
    return json.load(open(f)) if os.path.exists(f) else None


def onp(S, arm, o):
    r = (S or {}).get('arms', {}).get(arm)
    return None if (r is None or 'missing' in r) else r[o]['on_path']


def sel(S, arm):
    return (S or {}).get('holds', [{}])[0].get('arms', {}).get(arm)


def plain(k, e, ph, arm='G1'):
    S = S4a.get(f'H3_ep{e}_h{ph}') if k == 'f3' else S4f.get(f'F_ep{e}_h{ph}')
    return S


def approach(k, tag, e, ph, arm='G1'):
    """Exact copy: jaw-object contacts on frames a0 .. g-9 (jaws open), object motion between a0 and g-8 (sim to sim)."""
    d = f'{DIRS[k]}/runs4/{tag}_ep{e}_h{ph}'; S = json.load(open(f'{d}/scores.json')); h = S['holds'][0]
    j = S['objects'].index(h['object']); g = h['g']; a0 = max(0, g - 28); t = np.load(f'{d}/trace_{arm}.npz')
    nc = int(t['NC'][a0:g - 8, 0].sum()); first = next((f - g for f in range(a0, g - 8) if t['NC'][f, 0].sum() > 0), None)
    mv = 100 * float(np.linalg.norm(t['SP'][g - 8, j] - t['SP'][a0, j]))
    ang = float(np.degrees((Rot.from_quat(t['SQ'][g - 8, j][[1, 2, 3, 0]]) * Rot.from_quat(t['SQ'][a0, j][[1, 2, 3, 0]]).inv()).magnitude()))
    return dict(contacts_before_close=nc, first_contact_rel_g=first, moved_cm=round(mv, 2), turned_deg=round(ang, 1),
                ok=bool(nc == 0 and mv <= 0.5 and ang <= 3.0))


V, D = {}, {}
rows = []
for k, e, ph, o, g in inc:
    p = plain(k, e, ph); r = dict(set=k, ep=e, phase=ph, object=o, G1_plain=onp(p, 'G1', o), G2_plain=onp(p, 'G2', o))
    for tag, arm in (('P7', 'G1'), ('R7', 'G1'), ('B8', 'G5'), ('B8P', 'G5'), ('B8R', 'G5')):
        S = load(k, tag, e, ph); r[tag] = onp(S, arm, o); s = sel(S, arm)
        r[tag + '_sel'] = None if s is None else {x: s.get(x) for x in ('D_cm', 'Fmin_N', 'width_mm', 'approach_up', 'pen_other_mm', 'thin')}
        if tag in ('P7', 'B8') and S: r[tag + '_cand'] = {x: S['holds'][0]['cand_stats'].get(x) for x in ('kept', 'path_rejected', 'thin_kept')}
    s1 = sel(p, 'G1'); s7 = sel(load(k, 'P7', e, ph), 'G1')
    r['P7_G1_changed'] = None if (s1 is None or s7 is None) else any(s1[x] != s7[x] for x in ('D_cm', 'Fmin_N', 'width_mm'))
    s5 = r['B8_sel']; r['G5_is_G1'] = None if (s1 is None or s5 is None) else all(s1[x] == s5[x] for x in ('D_cm', 'Fmin_N', 'width_mm'))
    rows.append(r)
D['rows'] = rows
row = lambda k, e, ph: [r for r in rows if (r['set'], r['ep'], r['phase']) == (k, e, ph)][0]

# H7a (path check) and H7'a (re-anchor): mechanism on the pushed pots
a7 = {f'ep{e}': approach(k, 'P7', e, ph) for k, e, ph in PUSHED}
V['H7a'] = dict(pots=a7, verdict='falsified (G1 unchanged; see amendment 1)')
ar = {}
for k, e, ph in PUSHED:
    try: ar[f'ep{e}'] = approach(k, 'R7', e, ph)
    except FileNotFoundError: ar[f'ep{e}'] = None
okn = sum(1 for v in ar.values() if v and v['ok'])
V["H7'a"] = dict(pots=ar, ok=okn, verdict='not falsified' if okn >= 2 else 'falsified')
for name, tag in (('H7b', 'P7'), ("H7'b", 'R7'), ('H8a', 'B8')):
    hs = [(e, obj[(k, e, ph)], row(k, e, ph)['G1_plain'], row(k, e, ph)[tag]) for k, e, ph in OK6]
    harm = [x for x in hs if x[3] is None or x[2] - x[3] >= 3]
    V[name] = dict(holds=hs, harmed=harm, verdict='falsified' if harm else 'not falsified')
b = [(e, row(k, e, ph)['B8']) for k, e, ph in LIDOFF]
V['H8b'] = dict(pots=b, successes=sum((x or 0) >= 6 for _, x in b), verdict='not falsified' if sum((x or 0) >= 6 for _, x in b) >= 5 else 'falsified')
tot = {t: sum(r[t] or 0 for r in rows if r['ep'] != 44) for t in ('G1_plain', 'P7', 'R7', 'B8', 'B8P', 'B8R')}
D['totals_21'] = tot
D['G1_on_thin'] = [(r['ep'], r['phase'], r['object']) for r in rows if r['G5_is_G1'] is False]
print(json.dumps(V, indent=1)); print('totals (21 holds, on-path copies)', tot); print('G5 != G1 on', D['G1_on_thin'])
for r in rows:
    print(f"ep{r['ep']:>2} h{r['phase']} {r['object']:<17} G1 {r['G1_plain']} P7 {r['P7']} R7 {r['R7']} | G5 {r['B8']} G5P {r['B8P']} G5R {r['B8R']} "
          f"| G5=G1 {r['G5_is_G1']} thin {(r['B8_sel'] or {}).get('thin')} cand {r.get('B8_cand')} P7 changed G1 {r['P7_G1_changed']}")
json.dump(dict(verdicts=V, descriptive=D), open(OUT, 'w'), indent=1)
