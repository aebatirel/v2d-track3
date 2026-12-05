"""Step C scoring (stepC_prereg.md): verdicts H-mask1, H-mask2 and H-mask3, plus the descriptive numbers. Agent's CPU,
after masked_fit.py and mask_check.py.
Inputs: masked.json (masked_fit.py on the 45 step-3 tracks), score.json (score_meshtrack.py, step 3), paths.json
(rescore_paths.py, step A labels) and check.json (mask_check.py).
Usage: python score_masked.py masked.json score.json paths.json check.json OUT.json"""
import json
import sys

import numpy as np
from scipy.stats import spearmanr

V5 = ['beige_cup', 'blue_cup', 'mini_dust_pan', 'mini_sweeper', 'plastic_dish_rack', 'water_pitcher']


def auroc(pos, neg):
    return round(float(np.mean([(p > n) + 0.5 * (p == n) for p in pos for n in neg])), 3) if pos and neg else None


def main():
    mk, sc, pa, ck, out = [json.load(open(f)) for f in sys.argv[1:5]] + [sys.argv[5]]
    mi = {(r['arm'], r['episode'], r['object']): r['masked_iou'] for r in mk['tracks']}
    lab_c = {(t['set'].replace('meshtrack_', ''), t['episode'], t['object']): t['tracked']
             for t in pa['tracks'] if t['set'].startswith('meshtrack')}
    valid = {(r['episode'], r['object']): r['valid'] for r in ck['objects']}
    by = {}
    for r in sc['tracks']:
        r = dict(r)
        a, e, o = r['arm'], r['episode'], r['object']
        # v5mix reuse copies (episodes without a v5 object) carry v2's track, so v2's masked score
        r['masked'] = mi.get((a, e, o), mi.get(('v2', e, o)) if a == 'v5mix' else None)
        r['tracked_c'] = lab_c.get((a, e, o), lab_c.get(('v2', e, o)) if a == 'v5mix' else None)
        by.setdefault((e, o), {})[a] = r
    res = {'mask_validity': {'objects': len(valid), 'valid': sum(valid.values()),
                             'invalid': sorted([list(k) for k, v in valid.items() if not v])}}

    # H-mask1
    h1 = {}
    for e in (13, 22):
        v = by[(e, 'blue_cup')]
        h1[str(e)] = {'v2': v['v2']['masked'], 'v5mix': v['v5mix']['masked'], 'valid_mask': valid.get((e, 'blue_cup'))}
    ok1 = all(x['v2'] is not None and x['v5mix'] is not None and x['v2'] > x['v5mix'] for x in h1.values())
    inval1 = any(not x['valid_mask'] for x in h1.values())
    res['H-mask1'] = h1

    # H-mask2: H-mt2's rule with a chosen score
    def mt2(arms, score, tkey):
        hits = n = mat = mat_hits = excl = 0
        det = []
        for (e, o), v in sorted(by.items()):
            vv = {a: v[a] for a in arms if a in v and not (a == 'v5mix' and o not in V5)}
            if sum(bool(x[tkey]) for x in vv.values()) < 2 or any(score(x) is None for x in vv.values()):
                continue
            if not valid.get((e, o), False):
                excl += 1
                continue
            n += 1
            pick = max(vv, key=lambda a: score(vv[a]))
            best = min(x['path_mm'] for x in vv.values() if x[tkey])
            tol = best + max(1.0, 0.2 * best)
            hit = bool(vv[pick][tkey] and vv[pick]['path_mm'] <= tol)
            matters = not all(x[tkey] and x['path_mm'] <= tol for x in vv.values())
            hits += hit; mat += matters; mat_hits += hit and matters
            det.append({'episode': e, 'object': o, 'pick': pick, 'hit': hit, 'matters': matters,
                        'path': {a: vv[a]['path_mm'] for a in vv}, 'score': {a: round(score(vv[a]), 4) for a in vv}})
        return {'pairs': n, 'excluded_invalid_mask': excl, 'hit_rate': round(hits / n, 3) if n else None,
                'choice_matters': mat, 'hits_where_matters': mat_hits, 'detail': det}
    masked = lambda x: x['masked']  # noqa: E731
    vfit = lambda x: x['video_fit']  # noqa: E731
    comb = lambda x: None if x['masked'] is None or x['video_fit'] is None else x['masked'] * x['video_fit']  # noqa: E731
    A3 = ['v2', 'v5mix', 'obb']
    res['H-mask2'] = mt2(A3, masked, 'tracked')
    res['H-mask2_video_fit_same_pairs'] = mt2(A3, vfit, 'tracked')
    res['H-mask2_v2_v5mix'] = mt2(['v2', 'v5mix'], masked, 'tracked')
    res['H-mask2_centroid_labels'] = mt2(A3, masked, 'tracked_c')
    res['combined_rule'] = mt2(A3, comb, 'tracked')
    m2 = res['H-mask2']
    total = m2['pairs'] + m2['excluded_invalid_mask']
    inval2 = m2['pairs'] < 10 or (total and m2['excluded_invalid_mask'] / total > 0.25)

    # H-mask3
    T = [x for v in by.values() for x in v.values() if x['masked'] is not None]
    res['H-mask3'] = {'tracks': len(T), 'untracked_c': sum(not x['tracked_c'] for x in T),
                      'auroc_masked': auroc([1 - x['masked'] for x in T if not x['tracked_c']],
                                            [1 - x['masked'] for x in T if x['tracked_c']]),
                      'auroc_video_fit_same_tracks': auroc([1 - x['video_fit'] for x in T if not x['tracked_c']],
                                                           [1 - x['video_fit'] for x in T if x['tracked_c']])}
    # descriptive
    p = [(v['v5mix']['masked'] - v['v2']['masked'], v['v5mix']['path_mm'] - v['v2']['path_mm'])
         for (e, o), v in by.items() if o in V5 and 'v5mix' in v and v['v2']['masked'] is not None and v['v5mix']['masked'] is not None]
    rho = spearmanr([a for a, b in p], [b for a, b in p])
    rho2 = spearmanr([x['masked'] for x in T], [x['path_mm'] for x in T])
    res['descriptive'] = {'spearman_dmasked_dpath_v5_pairs': {'n': len(p), 'rho': round(float(rho.statistic), 3), 'p': round(float(rho.pvalue), 3)},
                          'spearman_masked_path_all': {'n': len(T), 'rho': round(float(rho2.statistic), 3)},
                          'masked_median_by_arm': {a: round(float(np.median([x['masked'] for x in T if x['arm'] == a])), 3) for a in A3}}
    v = {'H-mask1': 'INVALID: invalid mask' if inval1 else ('not falsified' if ok1 else 'falsified'),
         'H-mask2': 'INVALID' if inval2 else ('not falsified' if m2['hit_rate'] >= 0.8 and m2['hits_where_matters'] >= 7 else 'falsified'),
         'H-mask3': 'not falsified' if (res['H-mask3']['auroc_masked'] or 0) >= 0.9 else 'falsified'}
    res['verdict'] = v
    json.dump(res, open(out, 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('verdict', 'mask_validity', 'H-mask1', 'H-mask3', 'descriptive')}, indent=1))
    for k in ('H-mask2', 'H-mask2_video_fit_same_pairs', 'H-mask2_v2_v5mix', 'H-mask2_centroid_labels', 'combined_rule'):
        print(k, {x: res[k][x] for x in ('pairs', 'excluded_invalid_mask', 'hit_rate', 'choice_matters', 'hits_where_matters')})


if __name__ == '__main__':
    main()
