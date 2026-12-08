"""GC2 scoring (stepGC2_prereg.md, frozen before the runs). Reads, per refit arm, the frozen classifier's output
(gc_classify.py) and the frozen GC scorer's output (gc_score.py), the arm's pressure-map files (fit quality, LP) and
hand dumps (contact shares); plus Gemini's two label passes, GL's labels (consensus; scoring only) and Hands23's class
(g2_type.json). No ground truth.
  H-GC3: arm F0, GL-consensus precision holds: median over holds of mean(index_prox, middle_prox contact share)
         < 0.80 -> not falsified, else falsified (contact: >= 3 vertices of the part within 10 mm in a frame).
  H-GC4: gc_score H-GC1 kappa (coarse4 vs consensus) >= 0.40 under FR (primary) and F0 (secondary).
  No-harm vs B (same holds): median px_med <= 1.2 x B, median j3d_mm_med <= 1.2 x B, median deep2mm_share <= B + 0.02.
  H-GC6: Gemini pass 1 coarse4 vs consensus kappa >= 0.40 (41 holds).
  Descriptive: per arm power kappa, coarse and cell counts, part contact shares by class, LP feasibility at mu = 1
  over lifted frames, palm load share on consensus-power holds; Gemini reliability, vs Hands23, Feix cells; FC spec.
Usage: gc2_score.py ARMS_DIR GL_SCORE.json IDMAP.json G2_TYPE.json MANO_AUX.npz FEIX_CSV GEM1.json GEM2.json OUT.json
  ARMS_DIR/<arm>/{gc_out.json, gc_score.json, pm_*.json, hand_b/, hand_d/} for arm in B F0 FR FC."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from gc_classify import FING, vertex_parts  # noqa: E402

AD, GLS, IDM, G2, AUX, CSV, GM1, GM2, OUT = sys.argv[1:10]
AD = Path(AD); gl = json.load(open(GLS))['holds']; idm = json.load(open(IDM))
P = vertex_parts(np.load(AUX)); CL = ('power', 'intermediate', 'precision'); CL4 = CL + ('other',)
cell17 = {int(r['feix_id']): int(r['merged17_id']) for r in csv.DictReader(open(CSV))}
h23 = {(h['ep'], h['hand'], h['object'], tuple(h['frames'])): h.get('h23') for h in json.load(open(G2))['holds']}
ARMS = ('B', 'F0', 'FR', 'FC'); CM = 0.010


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if len(a) == 0:
        return None
    cats = sorted(set(a) | set(b)); po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def coarse(l):
    if not l or l.get('view') == 'not_visible' or l.get('contact') != 'prehensile':
        return 'other'
    return l.get('power_class') if l.get('power_class') in CL else 'other'


def pw(x):
    return 'power' if x == 'power' else 'not'


def med(x):
    x = [v for v in x if v is not None]
    return round(float(np.median(x)), 4) if x else None


cons = {h: gl[h]['consensus'] for h in gl if gl[h]['consensus'] in CL4}
R = {'arms': {}}
for arm in ARMS:
    d = AD / arm
    if not (d / 'gc_score.json').exists():
        R['arms'][arm] = 'missing'; continue
    sc = json.load(open(d / 'gc_score.json')); go = json.load(open(d / 'gc_out.json'))['holds']
    pm = {}
    for f in sorted(d.glob('pm_*.json')):
        J = json.load(open(f)); src = 'B' if f.name.startswith('pm_b') else 'A_dev'
        for h in J['holds']:
            pm[(src, h['episode'], h['hand'], h['object'], h['frames'][0])] = (h, J['per_frame'])
    touch, fq, feas, palm = {}, {}, [], {}
    for hid, h in idm.items():
        z = np.load(d / ('hand_b' if h['src'] == 'B' else 'hand_d') / f"hand_ep{h['ep']}_{h['object']}_{h['hand']}_{h['frames'][0]}.npz")
        S = z['sd']; touch[hid] = {k: float(np.mean([(np.abs(s[P[k]]) <= CM).sum() >= 3 for s in S]))
                                   for k in ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING)}
        hh, frames = pm[(h['src'], h['ep'], h['hand'], h['object'], h['frames'][0])]
        fq[hid] = hh.get('fit_quality_A', {})
        Rf = [r for r in frames if r['object'] == h['object'] and h['frames'][0] <= r['k'] <= h['frames'][1] and r.get('lifted')
              and 'A' in r and any(k.startswith(h['hand'] + '_') for k in r['A'].get('share', {}) or {})]
        feas += [bool(r['A']['feasible']) for r in Rf]
        sh = [r['A']['share'].get(f"{h['hand']}_palm", 0.0) for r in Rf if r['A']['feasible']]
        palm[hid] = float(np.mean(sh)) if sh else None
    byc = {c: {k: med([touch[h][k] for h in cons if cons[h] == c]) for k in touch[next(iter(touch))]} for c in CL4}
    prec = [h for h in cons if cons[h] == 'precision']
    R['arms'][arm] = dict(
        kappa4=sc['H-GC1']['kappa'], kappa4_ci=sc['H-GC1']['ci95'], kappa_power=sc['H-GC2']['kappa'],
        classifier=sc['classifier_distribution'], confusion=sc['confusion_classifier_vs_consensus'],
        cell_vs_agreed=sc['cell17']['vs_agreed_cell'], sensitivity=sc.get('sensitivity'),
        prox_precision_stat=med([(touch[h]['index_prox'] + touch[h]['middle_prox']) / 2 for h in prec]),
        touch_by_class=byc,
        fit_quality=dict(px_med=med([fq[h].get('px_med') for h in idm]), j3d_mm_med=med([fq[h].get('j3d_mm_med') for h in idm]),
                         deep2mm_share=med([fq[h].get('deep2mm_share') for h in idm]), sd_p5_mm=med([fq[h].get('sd_p5_mm') for h in idm])),
        lp_feasible_share=round(float(np.mean(feas)), 3) if feas else None, lp_frames=len(feas),
        palm_load_power_holds=med([palm[h] for h in cons if cons[h] == 'power']),
        palm_load_power_holds_nonzero=sum((palm[h] or 0) > 0 for h in cons if cons[h] == 'power'),
        per_hold={h: dict(coarse=go[h].get('coarse'), cell=go[h].get('cell'), touch={k: round(v, 3) for k, v in touch[h].items()},
                          palm_load=None if palm[h] is None else round(palm[h], 3), fit=fq[h]) for h in idm})
A = R['arms']
V = {}
if isinstance(A.get('F0'), dict):
    s = A['F0']['prox_precision_stat']; V['H-GC3'] = dict(stat=s, B=(A['B'] or {}).get('prox_precision_stat') if isinstance(A.get('B'), dict) else None,
                                                          verdict='not falsified' if s is not None and s < 0.80 else 'falsified')
for arm in ('FR', 'F0'):
    if isinstance(A.get(arm), dict):
        k = A[arm]['kappa4']; V[f'H-GC4 {arm}'] = dict(kappa4=k, verdict='not falsified' if k is not None and k >= 0.40 else 'falsified')
        if isinstance(A.get('B'), dict):
            b, x = A['B']['fit_quality'], A[arm]['fit_quality']
            if any(v is None for v in list(b.values()) + list(x.values())):
                V[f'no-harm {arm}'] = dict(arm=x, B=b, verdict='n/a (missing fit report)')
            else:
                ok = (x['px_med'] <= 1.2 * b['px_med'] and x['j3d_mm_med'] <= 1.2 * b['j3d_mm_med']
                      and x['deep2mm_share'] <= b['deep2mm_share'] + 0.02)
                V[f'no-harm {arm}'] = dict(arm=x, B=b, verdict='pass' if ok else 'fail')
g1, g2 = json.load(open(GM1)), json.load(open(GM2)); L1, L2 = g1['labels'], g2['labels']
c1 = {h: coarse(L1.get(h)) for h in gl}; c2 = {h: coarse(L2.get(h)) for h in gl}
k6 = kappa([c1[h] for h in cons], [cons[h] for h in cons])
V['H-GC6'] = dict(kappa4=k6, n=len(cons), verdict='not falsified' if k6 is not None and k6 >= 0.40 else 'falsified')
hk = {h: h23.get((gl[h]['ep'], gl[h]['hand'], gl[h]['object'], tuple(gl[h]['frames']))) for h in gl}


def c17(l):
    f = (l or {}).get('feix')
    return cell17.get(int(f)) if f not in (None, '') else None


both_gl = [h for h in gl if c17(gl[h]['pass1']) is not None and c17(gl[h]['pass1']) == c17(gl[h]['pass2'])]
R['gemini'] = dict(
    meta={k: v for k, v in g1['meta'].items() if k != 'per_call'}, meta2={k: v for k, v in g2['meta'].items() if k != 'per_call'},
    kappa_power_vs_consensus=kappa([pw(c1[h]) for h in cons], [pw(cons[h]) for h in cons]),
    kappa4_pass1_vs_pass2=kappa([c1[h] for h in gl], [c2[h] for h in gl]),
    kappa4_pass2_vs_consensus=kappa([c2[h] for h in cons], [cons[h] for h in cons]),
    kappa_power_vs_h23=kappa([pw(c1[h]) for h in gl if hk[h]], [pw(hk[h]) for h in gl if hk[h]]),
    kappa_power_h23_vs_consensus=kappa([pw(hk[h]) for h in cons if hk[h]], [pw(cons[h]) for h in cons if hk[h]]),
    confusion={f'{x}|{y}': n for (x, y), n in sorted(Counter((c1[h], cons[h]) for h in cons).items())},
    coarse_pass1=dict(Counter(c1.values())), coarse_pass2=dict(Counter(c2.values())),
    feix_pass1=dict(Counter(str((L1.get(h) or {}).get('feix')) for h in gl)),
    cell_vs_gl_agreed=dict(n=len(both_gl), agree=sum(c17(L1.get(h)) == c17(gl[h]['pass1']) for h in both_gl)))
if isinstance(A.get('FC'), dict):
    R['spec_v2'] = {h: dict(object=gl[h]['object'], hand=gl[h]['hand'], type_gemini=c1[h], feix_gemini=(L1.get(h) or {}).get('feix'),
                            type_h23=hk[h], fc_region=('obman' if hk[h] == 'power' else 'tips'),
                            touch=A['FC']['per_hold'][h]['touch'], palm_load=A['FC']['per_hold'][h]['palm_load']) for h in sorted(gl)}
R['verdicts'] = V
json.dump(R, open(OUT, 'w'), indent=1)
short = {a: ({k: v for k, v in x.items() if k not in ('per_hold', 'touch_by_class')} if isinstance(x, dict) else x) for a, x in A.items()}
print(json.dumps(dict(verdicts=V, arms=short, gemini=R['gemini']), indent=1, default=str))
