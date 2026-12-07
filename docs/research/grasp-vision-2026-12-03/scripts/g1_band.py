"""G1 / H13 (stepG_prereg.md, frozen 2026-12-07 09:38 UTC): a physics band check of the pressure map.

Inference side (no ground truth): per hold, over the hold's frames on its object that are lifted (ours) and carry a
pressure-map record 'A': out of band = A infeasible at mu = 1, or A.Fmin_mu1 > 3 g (29.4 N/kg). Score = out-of-band
fraction. Holds with < 3 such frames are excluded.
Diagnostic side [D], read only to score: data A label = step 1's `tracked` false; data B label = the E2E centroid label
(`e2e_breakdown.json` centroid_label.untracked_holds); force error = median |log(Fmin_mu1(A) / Fmin_mu1(A_D))| > log 1.5.
Outputs scalars only (no contact points).
Usage: g1_band.py OUT.json --a FILE ... --b FILE ... --b_breakdown E2E_BREAKDOWN.json"""
import argparse
import json

import numpy as np

BAND = 3 * 9.81


def auroc(lab, sc):
    lab, sc = np.asarray(lab, bool), np.asarray(sc, float)
    P, N = sc[lab], sc[~lab]
    if len(P) == 0 or len(N) == 0:
        return None
    return float(np.mean([(p > n) + 0.5 * (p == n) for p in P for n in N]))


def holds_of(files):
    out = []
    for f in files:
        d = json.load(open(f))
        rows = {}
        for r in d['per_frame']:
            rows.setdefault(r['object'], {})[int(r['k'])] = r
        for h in d['holds']:
            a, b = h['frames']
            R = [rows.get(h['object'], {}).get(k) for k in range(a, b + 1)]
            R = [r for r in R if r is not None and r.get('lifted') and 'A' in r]
            oob = [(not r['A']['feasible']) or (r['A'].get('Fmin_mu1') is not None and r['A']['Fmin_mu1'] > BAND) for r in R]
            fm = [r['A']['Fmin_mu1'] for r in R if r['A']['feasible'] and r['A'].get('Fmin_mu1') is not None]
            err = [abs(np.log(r['A']['Fmin_mu1'] / r['A_D']['Fmin_mu1'])) for r in R
                   if 'A_D' in r and r['A']['feasible'] and r['A_D']['feasible'] and r['A']['Fmin_mu1'] and r['A_D']['Fmin_mu1']]
            out.append(dict(ep=int(h['episode']), hand=h['hand'], object=h['object'], frames=[a, b], n=len(R),
                            score=round(float(np.mean(oob)), 3) if R else None,
                            infeasible=round(float(np.mean([not r['A']['feasible'] for r in R])), 3) if R else None,
                            Fmin_med=round(float(np.median(fm)), 1) if fm else None,
                            tracked=h.get('tracked'), swapped=h.get('swapped'), misplaced=h.get('misplaced'),
                            path_error_mm=h.get('path_error_mm'),
                            force_err=round(float(np.median(err)), 3) if err else None, force_err_n=len(err)))
    return out


def evaluate(H, label_key):
    inc = [h for h in H if h['n'] >= 3 and h[label_key] is not None]
    lab = [h[label_key] for h in inc]; sc = [h['score'] for h in inc]
    flag = [s > 0.5 for s in sc]
    tp = sum(f and l for f, l in zip(flag, lab)); fp = sum(f and not l for f, l in zip(flag, lab))
    fe = [h for h in inc if h['force_err'] is not None]
    return dict(holds=len(H), included=len(inc), excluded_lt3=len(H) - len(inc), positives=int(sum(lab)),
                auroc=None if auroc(lab, sc) is None else round(auroc(lab, sc), 3),
                flag_precision=round(tp / (tp + fp), 3) if tp + fp else None,
                flag_recall=round(tp / sum(lab), 3) if sum(lab) else None, flagged=tp + fp,
                force_err_label_n=len(fe), force_err_positives=int(sum(h['force_err'] > np.log(1.5) for h in fe)),
                auroc_force_err=(None if auroc([h['force_err'] > np.log(1.5) for h in fe], [h['score'] for h in fe]) is None
                                 else round(auroc([h['force_err'] > np.log(1.5) for h in fe], [h['score'] for h in fe]), 3)))


def main():
    p = argparse.ArgumentParser(); p.add_argument('out')
    p.add_argument('--a', nargs='+', required=True); p.add_argument('--b', nargs='+', required=True)
    p.add_argument('--b_breakdown', required=True)
    a = p.parse_args()
    A = holds_of(a.a)
    for h in A:
        h['bad'] = None if h['tracked'] is None else (not h['tracked'])
    B = holds_of(a.b)
    unt = json.load(open(a.b_breakdown))['centroid_label']['untracked_holds']
    U = {(int(e), o, s, int(n)) for e, o, s, n in unt}   # [ep, object, hand, hold length = end - start] (merge_pm)
    for h in B:
        h['bad'] = (h['ep'], h['object'], h['hand'], h['frames'][1] - h['frames'][0]) in U
    matched_b = sum(h['bad'] for h in B)
    rA, rB = evaluate(A, 'bad'), evaluate(B, 'bad')
    V = {'H13a': ('not falsified' if rA['auroc'] is not None and rA['auroc'] >= 0.65 else
                  'falsified' if rA['auroc'] is not None else 'INVALID'),
         'H13b': ('INVALID: < 2 positives' if rB['positives'] < 2 else
                  'not falsified' if rB['auroc'] >= 0.65 else 'falsified')}
    S = dict(band_N_per_kg=round(BAND, 2), data_A=rA, data_B=rB, data_B_untracked_listed=len(U),
             data_B_untracked_matched=int(matched_b), verdicts=V,
             hold_flag_rate_A=round(float(np.mean([h['score'] > 0.5 for h in A if h['n'] >= 3])), 3),
             hold_flag_rate_B=round(float(np.mean([h['score'] > 0.5 for h in B if h['n'] >= 3])), 3),
             Fmin_med_A=[h['Fmin_med'] for h in A], Fmin_med_B=[h['Fmin_med'] for h in B])
    print(json.dumps(S, indent=1))
    for nm, H in (('A', A), ('B', B)):
        for h in H:
            print(nm, f"ep{h['ep']:<3} {h['hand']} {h['object']:<16} {str(h['frames']):<11} n {h['n']:>3} score {h['score']} "
                  f"inf {h['infeasible']} Fmed {h['Fmin_med']} bad {h['bad']} ferr {h['force_err']}")
    json.dump(dict(summary=S, holds_A=A, holds_B=B), open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
