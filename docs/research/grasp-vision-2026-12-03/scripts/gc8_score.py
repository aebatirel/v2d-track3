"""GC8 scoring (stepGC8_prereg.md; written before any arm P output existed). Arms B (GC2's frozen fit) and P (frozen
fit + grasp-type finger prior from the image type), each ARMS_DIR/<arm>/{pm_*.json, hand_b/, hand_d/, gc_score.json}.
  H-GC8   P, GL-consensus precision holds: median over holds of mean(index_prox, middle_prox) contact share (>= 3 part
          vertices within 10 mm, share of frames) < 0.80, AND no-harm vs B over the 47 holds: median px_med <= 1.2 x B,
          median j3d_mm_med <= 1.2 x B, median deep2mm_share <= B + 0.02 (fit_quality_A, as GC2) -> not falsified.
  Descriptive: the statistic on power holds; contact shares by class; curl (gc7_score.curl) change P - B; frozen rules'
  kappa (gc_score.json); LP feasibility at mu = 1 and palm load on consensus-power holds (as gc2_score); by Gemini type;
  holds that got a prior and their cells.
Usage: gc8_score.py ARMS_DIR MANO_AUX IDMAP GL_SCORE GEM1 OUT.json"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from gc_classify import FING, vertex_parts  # noqa: E402
from hand_fit import bend_angles_np  # noqa: E402

AD, AUX, IDM, GLS, GM1, OUT = sys.argv[1:7]
AD = Path(AD); P = vertex_parts(np.load(AUX)); idm = json.load(open(IDM)); gl = json.load(open(GLS))['holds']
L1 = json.load(open(GM1))['labels']; CL = ('power', 'intermediate', 'precision'); CM = 0.010
PARTS = ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING)


def coarse(l):
    if not l or l.get('view') == 'not_visible' or l.get('contact') != 'prehensile':
        return 'other'
    return l.get('power_class') if l.get('power_class') in CL else 'other'


def med(x):
    x = [v for v in x if v is not None]
    return round(float(np.median(x)), 4) if x else None


def curl(J):
    a = bend_angles_np(J)   # index MCP, PIP = 0, 1; middle MCP, PIP = 3, 4 (same angles as gc7_score.curl)
    return np.degrees(a[:, [0, 1]].sum(1) + a[:, [3, 4]].sum(1)) / 2


cons = {h: gl[h]['consensus'] for h in gl if gl[h]['consensus'] in CL + ('other',)}
gem = {h: coarse(L1.get(h)) for h in gl}
prec = [h for h in cons if cons[h] == 'precision']; powr = [h for h in cons if cons[h] == 'power']


def arm(name):
    d = AD / name; pm = {}
    for f in sorted(d.glob('pm_*.json')):
        J = json.load(open(f)); src = 'B' if f.name.startswith('pm_b') else 'A_dev'
        for h in J['holds']:
            pm[(src, h['episode'], h['hand'], h['object'], h['frames'][0])] = (h, J['per_frame'])
    T, Q, C, feas, palm, cell = {}, {}, {}, [], {}, {}
    for hid, h in idm.items():
        z = np.load(d / ('hand_b' if h['src'] == 'B' else 'hand_d') / f"hand_ep{h['ep']}_{h['object']}_{h['hand']}_{h['frames'][0]}.npz")
        T[hid] = {k: float(np.mean([(np.abs(s[P[k]]) <= CM).sum() >= 3 for s in z['sd']])) for k in PARTS}
        C[hid] = float(np.median(curl(z['J'])))
        hh, frames = pm[(h['src'], h['ep'], h['hand'], h['object'], h['frames'][0])]
        Q[hid] = hh.get('fit_quality_A', {}); cell[hid] = hh.get('type_prior_cell')
        Rf = [r for r in frames if r['object'] == h['object'] and h['frames'][0] <= r['k'] <= h['frames'][1] and r.get('lifted')
              and 'A' in r and any(k.startswith(h['hand'] + '_') for k in r['A'].get('share', {}) or {})]
        feas += [bool(r['A']['feasible']) for r in Rf]
        sh = [r['A']['share'].get(f"{h['hand']}_palm", 0.0) for r in Rf if r['A']['feasible']]
        palm[hid] = float(np.mean(sh)) if sh else None
    prox = {h: (T[h]['index_prox'] + T[h]['middle_prox']) / 2 for h in idm}
    sc = json.load(open(d / 'gc_score.json')) if (d / 'gc_score.json').exists() else None
    return dict(T=T, C=C, prox=prox, cell=cell, out=dict(
        prox_precision=med([prox[h] for h in prec]), prox_power=med([prox[h] for h in powr]),
        touch_by_class={c: {p: med([T[h][p] for h in cons if cons[h] == c]) for p in PARTS} for c in ('power', 'precision')},
        curl_precision=med([C[h] for h in prec]), curl_power=med([C[h] for h in powr]),
        fit_quality={k: med([Q[h].get(k) for h in idm]) for k in ('px_med', 'j3d_mm_med', 'deep2mm_share', 'sd_p5_mm')},
        lp_feasible_share=round(float(np.mean(feas)), 3) if feas else None, lp_frames=len(feas),
        palm_load_power_holds=med([palm[h] for h in powr]),
        rules_kappa4=sc['H-GC1']['kappa'] if sc else None, rules_kappa_power=sc['H-GC2']['kappa'] if sc else None,
        by_gemini={c: dict(n=sum(gem[h] == c for h in idm), prox=med([prox[h] for h in idm if gem[h] == c]),
                           palm=med([T[h]['palm'] for h in idm if gem[h] == c]), curl=med([C[h] for h in idm if gem[h] == c]))
                   for c in ('power', 'precision', 'intermediate')},
        prior_cells=dict(Counter(str(v) for v in cell.values()))))


B, Pa = arm('B'), arm('P')
b, x = B['out']['fit_quality'], Pa['out']['fit_quality']
harm_ok = (x['px_med'] <= 1.2 * b['px_med'] and x['j3d_mm_med'] <= 1.2 * b['j3d_mm_med'] and x['deep2mm_share'] <= b['deep2mm_share'] + 0.02)
s = Pa['out']['prox_precision']
V = {'H-GC8': dict(stat=s, B=B['out']['prox_precision'], n=len(prec), contact_ok=bool(s is not None and s < 0.80), no_harm=dict(P=x, B=b, ok=bool(harm_ok)),
                   verdict='not falsified' if (s is not None and s < 0.80 and harm_ok) else 'falsified')}
D = dict(B=B['out'], P=Pa['out'], curl_change_P_minus_B=med([Pa['C'][h] - B['C'][h] for h in idm]),
         prox_change_P_minus_B=med([Pa['prox'][h] - B['prox'][h] for h in idm]),
         per_hold={h: dict(cons=cons.get(h), gemini=gem.get(h), cell=Pa['cell'][h], prox_B=round(B['prox'][h], 3), prox_P=round(Pa['prox'][h], 3),
                           palm_B=round(B['T'][h]['palm'], 3), palm_P=round(Pa['T'][h]['palm'], 3), curl_B=round(B['C'][h], 1),
                           curl_P=round(Pa['C'][h], 1)) for h in sorted(idm)})
json.dump(dict(verdicts=V, descriptive=D), open(OUT, 'w'), indent=1)
print(json.dumps(dict(verdicts=V, descriptive={k: v for k, v in D.items() if k != 'per_hold'}), indent=1))
