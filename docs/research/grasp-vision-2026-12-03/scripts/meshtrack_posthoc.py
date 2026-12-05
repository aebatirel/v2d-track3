"""Step 3, post-hoc and descriptive (NOT pre-registered; written 2026-12-05 after the verdicts): how much of H-mt2's hit
rate needed the fit-to-video score at all, whether the score rejects the box, and rank correlations of fit and path.
Usage: python meshtrack_posthoc.py score.json (from score_meshtrack.py) OUT.json"""
import json, sys
from scipy.stats import spearmanr
d = json.load(open(sys.argv[1]))
out = {}
for key in ['H-mt2', 'H-mt2_v2_v5mix']:
    det = d['summary'][key]['detail']
    triv, matter = [], []
    for x in det:
        tracked = {a: p for a, p in x['path'].items() if p <= 20}
        best = min(tracked.values())
        tol = best + max(1.0, 0.2 * best)
        # trivial = every candidate arm is a hit, so any pick is a hit
        (triv if all(p <= tol for p in x['path'].values()) else matter).append(x)
    out[key] = {'pairs': len(det), 'any_pick_hits': len(triv), 'choice_matters': len(matter),
                'hits_where_choice_matters': sum(x['hit'] for x in matter),
                'matter_detail': [(x['episode'], x['object'], x['pick'], x['path'], {a: round(v, 3) for a, v in x['video_fit'].items()}) for x in matter]}
by = {}
for r in d['tracks']:
    by.setdefault((r['episode'], r['object']), {})[r['arm']] = r
V5 = ['beige_cup', 'blue_cup', 'mini_dust_pan', 'mini_sweeper', 'plastic_dish_rack', 'water_pitcher']
p = [(v['v5mix']['video_fit'] - v['v2']['video_fit'], v['v5mix']['path_mm'] - v['v2']['path_mm'])
     for (e, o), v in by.items() if o in V5 and 'v5mix' in v]
rho = spearmanr([a for a, b in p], [b for a, b in p])
out['v5mix_minus_v2'] = {'pairs': len(p), 'spearman_dvf_dpath': round(float(rho.statistic), 3), 'p': round(float(rho.pvalue), 3),
                         'v5mix_higher_fit': sum(a > 0 for a, b in p), 'v5mix_lower_path': sum(b < 0 for a, b in p)}
ob = [(e, o, v) for (e, o), v in by.items() if 'obb' in v]
out['obb_rejected_by_fit'] = {'pairs': len(ob), 'obb_fit_lowest': sum(v['obb']['video_fit'] < min(v[a]['video_fit'] for a in v if a != 'obb') for e, o, v in ob),
                              'exceptions': [(e, o, {a: round(v[a]['video_fit'], 3) for a in v}, {a: v[a]['path_mm'] for a in v}) for e, o, v in ob
                                             if v['obb']['video_fit'] >= min(v[a]['video_fit'] for a in v if a != 'obb')]}
allr = [r for r in d['tracks']]
rho2 = spearmanr([r['video_fit'] for r in allr], [r['path_mm'] for r in allr])
out['all_tracks_spearman_fit_vs_path'] = {'n': len(allr), 'rho': round(float(rho2.statistic), 3)}
tr = [r for r in allr if r['tracked'] and r['arm'] != 'obb']
rho3 = spearmanr([r['video_fit'] for r in tr], [r['path_mm'] for r in tr])
out['tracked_v2_v5mix_spearman_fit_vs_path'] = {'n': len(tr), 'rho': round(float(rho3.statistic), 3), 'p': round(float(rho3.pvalue), 3)}
print(json.dumps(out, indent=1))
json.dump(out, open(sys.argv[2], 'w'), indent=1)
