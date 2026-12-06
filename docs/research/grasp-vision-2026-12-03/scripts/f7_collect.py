"""F7 verdicts (stepF7_prereg.md): H9, the squeeze's load check with pad-normal contacts, on DEVELOPMENT holds only.
Baselines are F6a's runs (results/f6-20261206/collect_all.json: G5 = tag B8, G1 = G1_plain). GT-free: every score
compares against OUR reference.
Usage: f7_collect.py G F6A_COLLECT_ALL.json OUT.json   (G: scratch dir holding f3/ and f4/ with runs4/<TAG>_ep<N>_h<phase>)"""
import json, os, sys

G, F6A, OUT = sys.argv[1:4]
rows6 = json.load(open(F6A))['descriptive']['rows']
VAR = {'patch': ('Q9', 'QG'), 'soft': ('S9', 'SG')}          # (G5 tag, G1 tag) per squeeze model
G1_HOLDS = {(42, 0), (27, 0), (40, 0)}                        # the dev holds where G1 differs from G5 (F6a)


def run(st, tag, ep, ph, arm, obj):
    f = f'{G}/{st}/runs4/{tag}_ep{ep}_h{ph}/scores.json'
    if not os.path.exists(f): return None
    S = json.load(open(f)); a = S['arms'].get(arm, {}); s = S['holds'][0]['arms'].get(arm) if S['holds'] else None
    if not a or 'missing' in a: return dict(on=None, lift=None, sel=None)
    return dict(on=a[obj]['on_path'], lift=a[obj]['lift'],
                sel={k: s.get(k) for k in ('Fmin_N', 'Fmin_q_N', 'F_N', 'width_mm', 'thin')} if s else None)


rows = []
for r6 in rows6:
    st, ep, ph, o = r6['set'], r6['ep'], r6['phase'], r6['object']
    r = dict(set=st, ep=ep, phase=ph, object=o, G5_base=r6.get('B8'), G5_base_Fmin=(r6.get('B8_sel') or {}).get('Fmin_N'),
             G1_base=r6.get('G1_plain'))
    for v, (t5, t1) in VAR.items():
        r[v] = run(st, t5, ep, ph, 'G5', o)
        if (ep, ph) in G1_HOLDS: r[v + '_G1'] = run(st, t1, ep, ph, 'G1', o)
    rows.append(r)
main = [r for r in rows if r['ep'] != 44]                     # F6a's 21-hold total; ep 44 is the extra pot (H9c)
on = lambda x: (x or {}).get('on') or 0
V = {}
for v in VAR:
    zero = [r for r in rows if r['G5_base_Fmin'] == 0.0]
    hit = [r for r in zero if r[v] and r[v]['sel'] and (r[v]['sel']['Fmin_q_N'] is None or r[v]['sel']['Fmin_q_N'] >= 10)]
    V[f'H9a_{v}'] = dict(holds=[(r['ep'], (r[v] or {}).get('sel', {}) and r[v]['sel']['Fmin_q_N']) for r in zero], hits=len(hit),
                         verdict='untestable' if not zero else ('not falsified' if 4 * len(hit) >= 3 * len(zero) else 'falsified'))
    tot, base = sum(on(r[v]) for r in main), sum(r['G5_base'] or 0 for r in main)
    loss = [(r['ep'], r['phase'], r['G5_base'], on(r[v])) for r in main if (r['G5_base'] or 0) >= 6 and on(r[v]) <= r['G5_base'] - 3]
    ran = all(r[v] is not None for r in rows)
    V[f'H9b_{v}'] = dict(total=tot, base_total=base, big_losses=loss, all_ran=ran,
                         verdict='incomplete' if not ran else ('not falsified' if tot >= base - 3 and not loss else 'falsified'))
    r44 = [r for r in rows if r['ep'] == 44][0]
    V[f'H9c_{v}'] = dict(base=r44['G5_base'], new=on(r44[v]), verdict='not falsified' if on(r44[v]) - (r44['G5_base'] or 0) >= 3 else 'falsified')
ok = lambda v: V[f'H9b_{v}']['verdict'] == 'not falsified'
V['F6c_squeeze_model'] = 'patch' if ok('patch') else ('soft' if ok('soft') else 'contact (neither passed no-harm)')
print(json.dumps(V, indent=1))
for r in rows:
    f = lambda x: '-' if x is None else f"{x['on']} ({x['lift']}) Fq {(x['sel'] or {}).get('Fmin_q_N')} F {(x['sel'] or {}).get('F_N')}"
    g1 = f" | G1 base {r['G1_base']} patch {f(r.get('patch_G1'))} soft {f(r.get('soft_G1'))}" if 'patch_G1' in r else ''
    print(f"{r['set']} ep{r['ep']:>2} h{r['phase']} {r['object']:<15} G5 base {r['G5_base']} (Fmin {r['G5_base_Fmin']}) | patch {f(r['patch'])} | soft {f(r['soft'])}{g1}")
json.dump(dict(verdicts=V, rows=rows), open(OUT, 'w'), indent=1)
