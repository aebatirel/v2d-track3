"""GC10 scoring (stepGC10_prereg.md, written before any GC10 arm output existed). Arms under ARMS_DIR/<arm>/
{pm_*.json, hand_b/, hand_d/, start_b/, start_d/}: B (GC2's frozen fit), T (placement on fingertip HACO vertices),
TT (T + contact pull on fingertips), TTP (TT + GC8's type prior). Holds: the 47 GL holds; classes: GL consensus.
  contact     a part touches in a frame if >= 3 of its vertices are within 10 mm (|signed distance|); per hold the
              share of frames; 'prox' = mean of index_prox and middle_prox (H-GC3's statistic)
  H-GC10a1    arm T's start dumps, HACO mask (key 'haco'): per hold, the share of frames whose mask has >= 3 vertices on
              index_prox (and on middle_prox), mean of the two; median over precision holds. >= 0.80 supported,
              < 0.50 falsified, else partial
  H-GC10a2    placement B before any translation (key 'sdB'): prox on precision holds < 0.80 -> supported (the
              translation makes the contact); >= 0.80 -> falsified (B is already in contact)
  H-GC10b/c/d arm TT / T / TTP fitted hands: prox on precision holds < 0.80 AND no-harm vs B over the 47 holds (median
              px <= 1.2 x B, median 3-D <= 1.2 x B, median deep2mm share <= B + 0.02; fit_quality_A) AND LP feasible
              share at mu 1 >= B's - 0.05 -> not falsified
  Descriptive per arm: prox and palm by class; curl; start-hand prox; palm and proximal distance to the object (as
  gc8_posthoc_place.py, HOGraspNet reference read from REF_JSON); frames with no fingertip vertex in the mask (no
  translation); translation length; LP feasibility; palm load on power holds; by Gemini type.
Usage: gc10_score.py ARMS_DIR MANO_AUX IDMAP GL_SCORE GEM1 REF_JSON OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from gc_classify import FING, vertex_parts  # noqa: E402
from gc9_features import contact_feats, PARTS as FPARTS  # noqa: E402
from hand_fit import bend_angles_np  # noqa: E402

AD, AUX, IDM, GLS, GM1, REF, OUT = sys.argv[1:8]
AD = Path(AD); P = vertex_parts(np.load(AUX)); idm = json.load(open(IDM)); gl = json.load(open(GLS))['holds']
L1 = json.load(open(GM1))['labels']; CL = ('power', 'intermediate', 'precision'); CM = 0.010
PARTS = ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING)
ix = {p: i for i, p in enumerate(FPARTS)}


def coarse(l):
    if not l or l.get('view') == 'not_visible' or l.get('contact') != 'prehensile':
        return 'other'
    return l.get('power_class') if l.get('power_class') in CL else 'other'


def med(x):
    x = [v for v in x if v is not None]
    return round(float(np.median(x)), 4) if x else None


def curl(J):
    a = bend_angles_np(J)
    return np.degrees(a[:, [0, 1]].sum(1) + a[:, [3, 4]].sum(1)) / 2


def touch(sd):
    return {k: float(np.mean([(np.abs(s[P[k]]) <= CM).sum() >= 3 for s in sd])) for k in PARTS}


def dist(sd):
    c = contact_feats(sd, P); m = c[:, 10:] * 10
    return dict(palm_mm=float(np.median(m[:, ix['palm']])),
                prox_mm=float(np.median((m[:, ix['index_prox']] + m[:, ix['middle_prox']]) / 2)))


cons = {h: gl[h]['consensus'] for h in gl if gl[h]['consensus'] in CL + ('other',)}
gem = {h: coarse(L1.get(h)) for h in gl}
prec = [h for h in cons if cons[h] == 'precision']; powr = [h for h in cons if cons[h] == 'power']
fn = {h: f"hand_ep{v['ep']}_{v['object']}_{v['hand']}_{v['frames'][0]}.npz" for h, v in idm.items()}
sub = {h: ('_b' if v['src'] == 'B' else '_d') for h, v in idm.items()}


def arm(name):
    d = AD / name; pm = {}
    for f in sorted(d.glob('pm_*.json')):
        J = json.load(open(f)); src = 'B' if f.name.startswith('pm_b') else 'A_dev'
        for h in J['holds']:
            pm[(src, h['episode'], h['hand'], h['object'], h['frames'][0])] = (h, J['per_frame'])
    T, C, Q, D, feas, palm, st, ntip, dl = {}, {}, {}, {}, [], {}, {}, {}, {}
    for hid, h in idm.items():
        z = np.load(d / ('hand' + sub[hid]) / fn[hid])
        T[hid] = touch(z['sd']); C[hid] = float(np.median(curl(z['J']))); D[hid] = dist(z['sd'].astype(float))
        sp = d / ('start' + sub[hid]) / fn[hid]
        if sp.exists():
            s = np.load(sp); st[hid] = touch(s['sd'])
            if 'placed' in s.files:
                ntip[hid] = float(np.mean(s['placed'].sum(1) == 0)); dl[hid] = float(np.median(np.linalg.norm(s['delta'], axis=1)) * 1000)
        hh, frames = pm[(h['src'], h['ep'], h['hand'], h['object'], h['frames'][0])]
        Q[hid] = hh.get('fit_quality_A', {})
        Rf = [r for r in frames if r['object'] == h['object'] and h['frames'][0] <= r['k'] <= h['frames'][1] and r.get('lifted')
              and 'A' in r and any(k.startswith(h['hand'] + '_') for k in r['A'].get('share', {}) or {})]
        feas += [bool(r['A']['feasible']) for r in Rf]
        sh = [r['A']['share'].get(f"{h['hand']}_palm", 0.0) for r in Rf if r['A']['feasible']]
        palm[hid] = float(np.mean(sh)) if sh else None
    prox = {h: (T[h]['index_prox'] + T[h]['middle_prox']) / 2 for h in idm}
    sprox = {h: (st[h]['index_prox'] + st[h]['middle_prox']) / 2 for h in st}
    return dict(prox=prox, C=C, T=T, out=dict(
        prox_precision=med([prox[h] for h in prec]), prox_power=med([prox[h] for h in powr]),
        start_prox_precision=med([sprox.get(h) for h in prec]), start_prox_power=med([sprox.get(h) for h in powr]),
        touch_by_class={c: {p: med([T[h][p] for h in cons if cons[h] == c]) for p in PARTS} for c in ('power', 'precision')},
        curl_precision=med([C[h] for h in prec]), curl_power=med([C[h] for h in powr]),
        place_precision={k: med([D[h][k] for h in prec]) for k in ('palm_mm', 'prox_mm')},
        place_power={k: med([D[h][k] for h in powr]) for k in ('palm_mm', 'prox_mm')},
        no_tip_frame_share=med(list(ntip.values())) if ntip else None,
        no_tip_frame_share_mean=round(float(np.mean(list(ntip.values()))), 4) if ntip else None,
        translation_mm=med(list(dl.values())) if dl else None,
        fit_quality={k: med([Q[h].get(k) for h in idm]) for k in ('px_med', 'j3d_mm_med', 'deep2mm_share', 'sd_p5_mm')},
        lp_feasible_share=round(float(np.mean(feas)), 4) if feas else None, lp_frames=len(feas),
        palm_load_power_holds=med([palm[h] for h in powr]),
        by_gemini={c: dict(n=sum(gem[h] == c for h in idm), prox=med([prox[h] for h in idm if gem[h] == c]),
                           palm=med([T[h]['palm'] for h in idm if gem[h] == c]), curl=med([C[h] for h in idm if gem[h] == c]))
                   for c in ('power', 'precision', 'intermediate')}))


A = {n: arm(n) for n in ('B', 'T', 'TT', 'TTP')}
b = A['B']['out']


def verdict(n):
    x = A[n]['out']; q, qb = x['fit_quality'], b['fit_quality']
    harm = dict(px=q['px_med'] <= 1.2 * qb['px_med'], j3d=q['j3d_mm_med'] <= 1.2 * qb['j3d_mm_med'],
                deep=q['deep2mm_share'] <= qb['deep2mm_share'] + 0.02, lp=x['lp_feasible_share'] >= b['lp_feasible_share'] - 0.05)
    ok = x['prox_precision'] is not None and x['prox_precision'] < 0.80
    return dict(stat=x['prox_precision'], B=b['prox_precision'], n=len(prec), contact_ok=bool(ok), no_harm={k: bool(v) for k, v in harm.items()},
                fit_quality=q, lp=x['lp_feasible_share'], verdict='not falsified' if ok and all(harm.values()) else 'falsified')


# H-GC10a: HACO mask and placement B, from arm T's start dumps
mk, bp, share = {}, {}, {k: [] for k in PARTS}
for hid in idm:
    s = np.load(AD / 'T' / ('start' + sub[hid]) / fn[hid]); hm = s['haco']
    mk[hid] = (np.mean(hm[:, P['index_prox']].sum(1) >= 3) + np.mean(hm[:, P['middle_prox']].sum(1) >= 3)) / 2
    tb = touch(s['sdB']); bp[hid] = (tb['index_prox'] + tb['middle_prox']) / 2
    if cons.get(hid) == 'precision':
        n = hm.sum(1).clip(min=1)
        for k in PARTS:
            share[k].append(float(np.mean(hm[:, P[k]].sum(1) / n)))
a1 = med([mk[h] for h in prec]); a2 = med([bp[h] for h in prec])
V = {'H-GC10a1': dict(stat=a1, n=len(prec), verdict='supported' if a1 >= 0.80 else ('falsified' if a1 < 0.50 else 'partial')),
     'H-GC10a2': dict(stat=a2, n=len(prec), verdict='supported' if a2 < 0.80 else 'falsified'),
     'H-GC10b (TT)': verdict('TT'), 'H-GC10c (T)': verdict('T'), 'H-GC10d (TTP)': verdict('TTP')}
Dsc = dict(arms={n: A[n]['out'] for n in A}, reference_hog=json.load(open(REF)),
           haco_mask_share_by_part_precision={k: med(v) for k, v in share.items()},
           haco_mask_prox_power=med([mk[h] for h in powr]), placementB_prox_power=med([bp[h] for h in powr]),
           prox_change_vs_B={n: med([A[n]['prox'][h] - A['B']['prox'][h] for h in prec]) for n in ('T', 'TT', 'TTP')},
           per_hold={h: dict(cons=cons.get(h), gemini=gem.get(h), haco_prox=round(mk[h], 3), B_place_prox=round(bp[h], 3),
                             **{f'prox_{n}': round(A[n]['prox'][h], 3) for n in A}, **{f'curl_{n}': round(A[n]['C'][h], 1) for n in A})
                     for h in sorted(idm)})
json.dump(dict(verdicts=V, descriptive=Dsc), open(OUT, 'w'), indent=1)
print(json.dumps(dict(verdicts=V, descriptive={k: v for k, v in Dsc.items() if k != 'per_hold'}), indent=1))
