"""G2 (stepG_prereg.md, frozen 2026-12-07 09:38 UTC): grasp type from the fitted hand's pressure map, checked against
Hands23 (image only). Both are inference-side; no ground truth is read here.

Our class per hold (hand h, object o): frames = the hold's lifted frames on o with a feasible pressure-map record A;
palm share = median over frames of share[h_palm] / sum(share[h_*]); power if >= 0.15 else not-power. Descriptive: thumb
share, digits with share >= 0.05, F_min per kg.
Hands23 class: colour frame j = parquet frame k + 1 (A_OFFSET); per sampled frame the highest-scoring detection of the
hold's side, counted only when contact_state == object_contact; power if Pow-* > Pre-*, precision if Pre-* > Pow-*.
H-G2a: AUROC(palm share; Hands23 power vs precision) >= 0.65 (INVALID if a class has < 3 holds). H-G2b: Cohen's kappa.
Outputs scalars only.
Usage: g2_type.py OUT.json H23_RESULT.json --holds PM_FILE ... (each with its tracked filter: data B files use the
E2E centroid label via --b_breakdown; data A dev files use step 1's tracked flag)"""
import argparse
import json
import re
from pathlib import Path

import numpy as np

A_OFFSET = 1
DIGITS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def auroc(lab, sc):
    lab, sc = np.asarray(lab, bool), np.asarray(sc, float)
    P, N = sc[lab], sc[~lab]
    return None if len(P) == 0 or len(N) == 0 else float(np.mean([(p > n) + 0.5 * (p == n) for p in P for n in N]))


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); cats = sorted(set(a) | set(b))
    po = float(np.mean(a == b)); pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return None if pe == 1 else (po - pe) / (1 - pe)


def load_h23(path):
    out = {}
    for im in json.load(open(path))['images']:
        m = re.match(r'ep(\d+)_a_f(\d+)\.jpg', Path(im['file_name']).name)
        if m:
            out[int(m[1]), int(m[2])] = im['predictions']
    return out


def h23_class(h23, ep, side, a, b):
    cnt = {}
    for k in range(a, b + 1):
        preds = h23.get((ep, k + A_OFFSET))
        if preds is None:
            continue
        s = 'left_hand' if side == 'l' else 'right_hand'
        P = [p for p in preds if p['hand_side'] == s]
        if not P:
            continue
        p = max(P, key=lambda x: float(x['hand_pred_score']))
        if p['contact_state'] != 'object_contact':
            continue
        cnt[p['grasp']] = cnt.get(p['grasp'], 0) + 1
    pw = sum(v for k, v in cnt.items() if k.startswith('Pow')); pr = sum(v for k, v in cnt.items() if k.startswith('Pre'))
    return ('power' if pw > pr else 'precision' if pr > pw else None), cnt


def main():
    p = argparse.ArgumentParser(); p.add_argument('out'); p.add_argument('h23')
    p.add_argument('--b', nargs='+', default=[]); p.add_argument('--b_breakdown')
    p.add_argument('--a_dev', nargs='+', default=[])
    a = p.parse_args()
    h23 = load_h23(a.h23)
    unt = set()
    if a.b_breakdown:
        unt = {(int(e), o, s, int(n)) for e, o, s, n in json.load(open(a.b_breakdown))['centroid_label']['untracked_holds']}
    rows = []
    for src, files in (('B', a.b), ('A_dev', a.a_dev)):
        for f in files:
            d = json.load(open(f)); fr = {}
            for r in d['per_frame']:
                fr.setdefault(r['object'], {})[int(r['k'])] = r
            for h in d['holds']:
                s0, s1 = h['frames']; ep = int(h['episode']); side = h['hand']
                tracked = (h.get('tracked') if src == 'A_dev' else (ep, h['object'], side, s1 - s0) not in unt)
                R = [fr.get(h['object'], {}).get(k) for k in range(s0, s1 + 1)]
                R = [r for r in R if r is not None and r.get('lifted') and 'A' in r and r['A']['feasible']]
                ps, ts, nd = [], [], []
                for r in R:
                    sh = {k: v for k, v in r['A']['share'].items() if k.startswith(side + '_')}
                    tot = sum(sh.values())
                    if tot <= 0:
                        continue
                    ps.append(sh.get(f'{side}_palm', 0.0) / tot); ts.append(sh.get(f'{side}_thumb', 0.0) / tot)
                    nd.append(sum(sh.get(f'{side}_{dg}', 0.0) / tot >= 0.05 for dg in DIGITS))
                fm = [r['A']['Fmin_mu1'] for r in R]
                hc, cnt = h23_class(h23, ep, side, s0, s1)
                pal = float(np.median(ps)) if ps else None
                rows.append(dict(src=src, ep=ep, hand=side, object=h['object'], frames=[s0, s1], tracked=bool(tracked),
                                 n=len(ps), palm=None if pal is None else round(pal, 3),
                                 thumb=round(float(np.median(ts)), 3) if ts else None,
                                 digits=float(np.median(nd)) if nd else None,
                                 Fmin_med=round(float(np.median(fm)), 1) if fm else None,
                                 ours=None if pal is None else ('power' if pal >= 0.15 else 'not-power'),
                                 h23=hc, h23_counts=cnt))
    use = [r for r in rows if r['tracked'] and r['palm'] is not None and r['h23'] is not None]
    lab = [r['h23'] == 'power' for r in use]; sc = [r['palm'] for r in use]
    npow, npre = sum(lab), len(lab) - sum(lab)
    au = auroc(lab, sc)
    V = 'INVALID: < 3 holds in a class' if min(npow, npre) < 3 else ('not falsified' if au >= 0.65 else 'falsified')
    k = kappa(['power' if r['ours'] == 'power' else 'other' for r in use], ['power' if r['h23'] == 'power' else 'other' for r in use])
    by = {}
    for c in ('power', 'not-power'):
        R = [r for r in rows if r['tracked'] and r['ours'] == c]
        by[c] = dict(holds=len(R), Fmin_med_median=round(float(np.median([r['Fmin_med'] for r in R if r['Fmin_med']])), 1) if R else None,
                     thumb_median=round(float(np.median([r['thumb'] for r in R if r['thumb'] is not None])), 3) if R else None)
    S = dict(holds=len(rows), tracked_with_palm=sum(r['tracked'] and r['palm'] is not None for r in rows),
             with_h23_class=len(use), h23_power=npow, h23_precision=npre,
             H_G2a=dict(auroc=None if au is None else round(au, 3), verdict=V),
             H_G2b_kappa=None if k is None else round(k, 3),
             agreement=round(float(np.mean([(r['ours'] == 'power') == (r['h23'] == 'power') for r in use])), 3) if use else None,
             ours_power=sum(r['ours'] == 'power' for r in use), by_our_class=by)
    print(json.dumps(S, indent=1))
    for r in rows:
        print(f"{r['src']:<5} ep{r['ep']:<3} {r['hand']} {r['object']:<16} {str(r['frames']):<11} trk {int(r['tracked'])} n {r['n']:>3} "
              f"palm {r['palm']} thumb {r['thumb']} dig {r['digits']} Fmed {r['Fmin_med']} ours {r['ours']} h23 {r['h23']} {r['h23_counts']}")
    json.dump(dict(summary=S, holds=rows), open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
