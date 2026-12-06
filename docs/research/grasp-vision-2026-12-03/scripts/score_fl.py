"""Step B scoring (stepB_prereg.md): the ground-truth-free false-motion detector from per-frame masked IoU.
- r_k = IoU_k / median IoU of the track; flag if r_k < tau.
- tau from episode 11 (development) only: grid 0.50..0.95, maximise TPR - FPR, ties to the smaller tau.
- Test: every other episode; frames of v2 tracks tracked by the ADD-S label, with a valid mask (mask_check.py).
  Bad frame = ADD-S or centroid error > 20 mm (path_metrics.py).
Optional --pm: apply the gate to pressure-map outputs (drop flagged lifted frames), with per-frame IoUs of the tracks
those outputs used, and report pressure_map.summarise before and after.
Usage: python score_fl.py MASKED_V2.json PATHS.json CHECK.json OUT.json [--pm NAME MASKED.json PATHS_SET ep.json ...]"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pressure_map as pm  # noqa: E402

DEV = 11
GRID = [round(0.5 + 0.05 * i, 2) for i in range(10)]


def ratios(masked):
    out = {}
    for r in masked['tracks']:
        k = r['per_frame']['k']; f = np.array([np.nan if x is None else x for x in r['per_frame']['iou']], float)
        med = np.nanmedian(f) if np.isfinite(f).any() else np.nan
        out[(r['episode'], r['object'])] = {kk: (x / med if med > 0 else np.nan) for kk, x in zip(k, f) if np.isfinite(x)}
    return out


def auroc(pos, neg):
    if not pos or not neg:
        return None
    pos, neg = np.array(pos), np.array(neg)
    order = np.argsort(np.r_[pos, neg], kind='mergesort')
    ranks = np.empty(len(order)); ranks[order] = np.arange(1, len(order) + 1)
    allv = np.r_[pos, neg]
    for v in np.unique(allv):   # average ranks of ties
        m = allv == v
        ranks[m] = ranks[m].mean()
    return round(float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))), 3)


def main():
    a = sys.argv
    masked, paths, check, out = json.load(open(a[1])), json.load(open(a[2])), json.load(open(a[3])), a[4]
    R = ratios(masked)
    valid = {(r['episode'], r['object']): r['valid'] for r in check['objects']}
    P = {(t['episode'], t['object']): t for t in paths['tracks'] if t['set'] == 'meshtrack_v2'}
    rows = []
    for key, rk in R.items():
        t = P.get(key)
        if t is None or not t['tracked_adds']:
            continue
        bad = set(t['bad_frames'])
        for k, r in rk.items():
            rows.append({'ep': key[0], 'object': key[1], 'k': k, 'r': r, 'bad': k in bad, 'valid': valid.get(key, False)})
    dev = [x for x in rows if x['ep'] == DEV]
    test_all = [x for x in rows if x['ep'] != DEV]
    test = [x for x in test_all if x['valid']]

    def rates(X, tau):
        P_ = [x for x in X if x['bad']]; N_ = [x for x in X if not x['bad']]
        tpr = np.mean([x['r'] < tau for x in P_]) if P_ else np.nan
        fpr = np.mean([x['r'] < tau for x in N_]) if N_ else np.nan
        return float(tpr), float(fpr)
    grid = {t: rates(dev, t) for t in GRID}
    tau = max(GRID, key=lambda t: (round(grid[t][0] - grid[t][1], 9), -t))
    res = {'dev': {'episode': DEV, 'frames': len(dev), 'bad': sum(x['bad'] for x in dev), 'grid': {str(t): [round(v, 3) for v in grid[t]] for t in GRID},
                   'tau': tau, 'tpr': round(grid[tau][0], 3), 'fpr': round(grid[tau][1], 3),
                   'auroc': auroc([1 - x['r'] for x in dev if x['bad']], [1 - x['r'] for x in dev if not x['bad']])}}
    bad_all = sum(x['bad'] for x in test_all); bad_v = sum(x['bad'] for x in test)
    tpr, fpr = rates(test, tau)
    res['test'] = {'frames': len(test), 'bad': bad_v, 'bad_dropped_invalid_mask': bad_all - bad_v,
                   'auroc': auroc([1 - x['r'] for x in test if x['bad']], [1 - x['r'] for x in test if not x['bad']]),
                   'recall_at_tau': round(tpr, 3), 'false_flag_rate_at_tau': round(fpr, 3),
                   'bad_by_track': {f"{e}:{o}": sum(x['bad'] for x in test if (x['ep'], x['object']) == (e, o))
                                    for e, o in sorted({(x['ep'], x['object']) for x in test if x['bad']})}}
    invalid = bad_v < 20 or (bad_all and (bad_all - bad_v) / bad_all > 0.25)
    res['verdict'] = {'H-fl1': 'INVALID' if invalid else ('not falsified' if (res['test']['auroc'] or 0) >= 0.8 else 'falsified'),
                      'H-fl2': 'INVALID' if invalid else ('not falsified' if tpr >= 0.5 and fpr <= 0.1 else 'falsified')}
    # optional pressure-map gate (descriptive)
    i = 5
    while i < len(a):
        assert a[i] == '--pm'
        name, mk, pset = a[i + 1], json.load(open(a[i + 2])), a[i + 3]
        j = i + 4; files = []
        while j < len(a) and not a[j].startswith('--'):
            files.append(a[j]); j += 1
        Rm = ratios(mk)
        Hs, Rs = [], []
        for f in files:
            d = json.load(open(f)); Hs += d['holds']; Rs += d['per_frame']
        flag = lambda r: (Rm.get((r['ep'], r['object']), {}).get(r['k'], np.inf) < tau)  # noqa: E731
        lifted = [r for r in Rs if r.get('lifted')]
        R2 = [r for r in Rs if not (r.get('lifted') and flag(r))]
        bad = {(t['episode'], t['object']): set(t['bad_frames']) for t in paths['tracks'] if t['set'] == pset}
        lb = [r for r in lifted if r['k'] in bad.get((r['ep'], r['object']), set())]
        res['pm_' + name] = {'lifted_frames': len(lifted), 'lifted_flagged': sum(flag(r) for r in lifted),
                             'lifted_bad': len(lb), 'lifted_bad_flagged': sum(flag(r) for r in lb),
                             'lifted_good_flagged': sum(flag(r) for r in lifted if r not in lb),
                             'flagged_by_object': {f"{e}:{o}": sum(flag(r) for r in lifted if (r['ep'], r['object']) == (e, o))
                                                   for e, o in sorted({(r['ep'], r['object']) for r in lifted})},
                             'H-pm_before': pm.summarise(Hs, Rs).get('H-pm'), 'H-pm_after': pm.summarise(Hs, R2).get('H-pm')}
        i = j
    num = lambda o: o.item() if hasattr(o, 'item') else str(o)  # noqa: E731  numpy scalars
    json.dump(res, open(out, 'w'), indent=1, default=num)
    print(json.dumps(res, indent=1, default=num)[:6000])


if __name__ == '__main__':
    main()
