"""Verdicts of stepN3_prereg.md (contact-anchored depth for monocular hand frames) from paired pressure_map.py runs
without / with --anchor on the E2E inputs. Written 2026-12-05 ~12:10 UTC while the runs were still going; the only
output looked at before was ep 22's base run (the development case, already described in the pre-registration).
Frames: lifted frames of tracked holds with a contact record (as pressure_map.summarise). Monocular = the row's `mono`
flag (any contributing hand placed monocularly; the flag does not depend on --anchor, checked below).
- H-anc1: monocular lifted frames of the test episodes (all but 22): share with A_D feasible at mu = 1 rises by >= 0.10
  absolute. INVALID below 50 frames.
- H-anc2: pooled over the test episodes, feasibility agreement and Spearman rho(Fmin) each within 0.02 of the base run
  (two-sided, as written; the one-sided "no worse by more than 0.02" reading is reported next to it).
Scorer fix (13:05 UTC, after a KeyError and before any verdict was printed): A_D exists only on frames that are also
lifted in truth (lifted_D), as in summarise's H-pm. H-anc1 and the A_D shares count those frames; A shares count all.
Usage: python score_anchor.py OUT.json DEV_EP BASE_1.json ANCHOR_1.json [BASE_2.json ANCHOR_2.json ...]"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pressure_map as pm  # noqa: E402


def frames(d):
    tracked = {(h['episode'], h['object']) for h in d['holds'] if h['tracked']}
    return {(r['ep'], r['object'], r['k']): r for r in d['per_frame']
            if r.get('lifted') and (r['ep'], r['object']) in tracked and 'A' in r}


def share(rows, key):
    rows = [r for r in rows if key in r]
    return round(float(np.mean([r[key]['feasible'] for r in rows])), 3) if rows else None


def w10(rows):
    w = [r['within10_true'] for r in rows if r.get('within10_true') is not None]
    return round(float(np.median(w)), 3) if w else None


def main():
    out, dev = sys.argv[1], int(sys.argv[2])
    pairs = [(json.load(open(a)), json.load(open(b))) for a, b in zip(sys.argv[3::2], sys.argv[4::2])]
    res = {'definitions': __doc__, 'episodes': {}}
    Hb, Rb, Ha, Ra = [], [], [], []
    mono_b, mono_a, mono_flag_mismatch = [], [], 0
    for b, a in pairs:
        ep = b['holds'][0]['episode'] if b['holds'] else None
        fb, fa = frames(b), frames(a)
        keys = sorted(set(fb) & set(fa))
        mono_flag_mismatch += sum(fb[k]['mono'] != fa[k]['mono'] for k in keys)
        mk = [k for k in keys if fb[k]['mono']]
        mkD = [k for k in mk if 'A_D' in fb[k] and 'A_D' in fa[k]]
        anch = [z for h in a['holds'] for _, z in h.get('anchored', [])]
        e = {'lifted_tracked_frames': len(keys), 'mono_frames': len(mk), 'mono_frames_with_A_D': len(mkD),
             'anchored_frames': len(anch), 'anchored_no_contact_depth': sum(z is None for z in anch),
             'anchored_depth_m': {'median': float(np.median([z for z in anch if z is not None])),
                                  'min': float(min(z for z in anch if z is not None)),
                                  'max': float(max(z for z in anch if z is not None))} if any(z is not None for z in anch) else None,
             'mono_with_contacts': {'base': sum(fb[k]['A']['n'] > 0 for k in mk), 'anchor': sum(fa[k]['A']['n'] > 0 for k in mk)},
             'mono_feasible_D': {'base': share([fb[k] for k in mk], 'A_D'), 'anchor': share([fa[k] for k in mk], 'A_D')},
             'mono_feasible_A': {'base': share([fb[k] for k in mk], 'A'), 'anchor': share([fa[k] for k in mk], 'A')},
             'mono_within10_true': {'base': w10([fb[k] for k in mk]), 'anchor': w10([fa[k] for k in mk])},
             'H-pm': {'base': pm.summarise(b['holds'], b['per_frame']).get('H-pm'),
                      'anchor': pm.summarise(a['holds'], a['per_frame']).get('H-pm')}}
        if ep == dev:   # development case: the pitcher, descriptive only
            pk = [k for k in keys if k[1] == 'water_pitcher']
            e['pitcher'] = {arm: {'lifted': len(pk), 'with_contacts': sum(f[k]['A']['n'] > 0 for k in pk),
                                  'feasible_A': share([f[k] for k in pk], 'A'), 'feasible_D': share([f[k] for k in pk], 'A_D'),
                                  'agreement': round(float(np.mean([f[k]['A']['feasible'] == f[k]['A_D']['feasible'] for k in pk])), 3) if pk else None}
                            for arm, f in (('base', fb), ('anchor', fa))}
        res['episodes'][ep] = e
        if ep == dev:
            continue
        Hb += b['holds']; Rb += b['per_frame']; Ha += a['holds']; Ra += a['per_frame']
        mono_b += [fb[k] for k in mkD]; mono_a += [fa[k] for k in mkD]
    sb, sa = pm.summarise(Hb, Rb).get('H-pm') or {}, pm.summarise(Ha, Ra).get('H-pm') or {}
    n = len(mono_b)
    d1 = (share(mono_a, 'A_D') - share(mono_b, 'A_D')) if n else None
    dag = (sa.get('feasibility_agreement') or 0) - (sb.get('feasibility_agreement') or 0)
    drho = ((sa.get('spearman_Fmin_mu1') or 0) - (sb.get('spearman_Fmin_mu1') or 0)
            if sa.get('spearman_Fmin_mu1') is not None and sb.get('spearman_Fmin_mu1') is not None else None)
    res['test'] = {
        'mono_flag_mismatch_between_arms': mono_flag_mismatch,
        'H-anc1': {'mono_lifted_frames': n, 'feasible_D_base': share(mono_b, 'A_D'), 'feasible_D_anchor': share(mono_a, 'A_D'),
                   'delta': round(d1, 3) if d1 is not None else None,
                   'with_contacts': {'base': sum(r['A']['n'] > 0 for r in mono_b), 'anchor': sum(r['A']['n'] > 0 for r in mono_a)},
                   'within10_true': {'base': w10(mono_b), 'anchor': w10(mono_a)},
                   'verdict': 'INVALID (< 50 monocular lifted frames)' if n < 50 else
                   'not falsified' if d1 >= 0.10 else 'falsified'},
        'H-anc2': {'base': sb, 'anchor': sa, 'delta_agreement': round(dag, 3),
                   'delta_rho': round(drho, 3) if drho is not None else None,
                   'verdict': 'not falsified' if drho is not None and abs(dag) <= 0.02 and abs(drho) <= 0.02 else 'falsified',
                   'one_sided_no_worse_than_0.02': bool(drho is not None and dag >= -0.02 and drho >= -0.02)}}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res['test'], indent=1, default=float))


if __name__ == '__main__':
    main()
