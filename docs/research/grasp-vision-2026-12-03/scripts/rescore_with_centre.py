"""Step A (2026-12-05), post-hoc and descriptive: recompute earlier summaries with the centroid-aware label of
path_metrics.py. The original verdicts stay as published; this reports what changes.
1. Step 1 pressure map: each hold's 'tracked' is replaced by the new label for (episode, object), and per-frame records
   of bad frames (ADD-S or centroid error > 20 mm) are dropped. Then pressure_map.summarise / verdict and merge_pm's
   per-object table run unchanged.
2. Step 3: H-mt1 and H-mt2 recomputed with the new label (same rules as score_meshtrack.py).
Usage: python rescore_with_centre.py PATHS.json (rescore_paths.py) OUT.json
       --pm SET_NAME PM_SET_LABEL ep0.json ep11.json ...   (repeatable; PM_SET_LABEL = the paths.json 'set' of its tracks)
       --mt SCORE.json (score_meshtrack.py output)"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pressure_map as pm  # noqa: E402

V5 = ['beige_cup', 'blue_cup', 'mini_dust_pan', 'mini_sweeper', 'plastic_dish_rack', 'water_pitcher']


def per_object(Hs, Rs):
    tracked = {(h['episode'], h['object']) for h in Hs if h['tracked']}
    R = [r for r in Rs if r.get('lifted') and (r['ep'], r['object']) in tracked and 'A' in r]
    out = {}
    for o in sorted({r['object'] for r in R}):
        Ro = [r for r in R if r['object'] == o]
        F = [r['A']['Fmin_mu1'] for r in Ro if r['A']['feasible']]
        share = defaultdict(float)
        nf = sum(r['A']['feasible'] for r in Ro)
        for r in Ro:
            if r['A']['feasible']:
                for L, x in r['A']['share'].items():
                    share[L] += x
        out[o] = {'lifted_frames': len(Ro), 'feasible_mu1': round(nf / len(Ro), 3),
                  'Fmin_mu1_N_per_kg_median': round(float(np.median(F)), 1) if F else None,
                  'load_share_top3': {L: round(x / nf, 3) for L, x in sorted(share.items(), key=lambda kv: -kv[1])[:3]} if nf else {}}
    return out


def rescore_pm(files, lab, bad):
    Hs, Rs = [], []
    for f in files:
        d = json.load(open(f))
        Hs += d['holds']
        Rs += d['per_frame']
    old = {'summary': pm.summarise(Hs, Rs), 'per_object': per_object(Hs, Rs)}
    old['verdict'] = pm.verdict(old['summary'])
    H2 = []
    for h in Hs:
        h2 = dict(h)
        key = (h['episode'], h['object'])
        if key in lab:
            h2['tracked'] = lab[key]
            if not lab[key] and h['tracked']:
                h2['misplaced'], h2['swapped'] = True, False   # newly untracked: counted as misplaced for H-hd-b
        H2.append(h2)
    R2 = [r for r in Rs if r['k'] not in bad.get((r['ep'], r['object']), set())]
    new = {'summary': pm.summarise(H2, R2), 'per_object': per_object(H2, R2),
           'relabelled_holds': [(h['episode'], h['object'], h['hand'], h['frames']) for h, h2 in zip(Hs, H2) if h['tracked'] != h2['tracked']],
           'frames_dropped': len(Rs) - len(R2)}
    new['verdict'] = pm.verdict(new['summary'])
    return {'old': old, 'new': new}


def rescore_mt(score, lab):
    by = {}
    for r in score['tracks']:
        r = dict(r)
        r['tracked'] = lab.get(('meshtrack_' + r['arm'], r['episode'], r['object']),
                               lab.get(('meshtrack_v2', r['episode'], r['object'])) if r['arm'] == 'v5mix' else None)
        by.setdefault((r['episode'], r['object']), {})[r['arm']] = r
    p5 = [v for (e, o), v in by.items() if o in V5 and 'v2' in v and 'v5mix' in v]
    both = [v for v in p5 if v['v2']['tracked'] and v['v5mix']['tracked']]
    m1 = {'pairs_v5_objects': len(p5), 'pairs_tracked_both': len(both),
          'untracked_v2': sum(not v['v2']['tracked'] for v in p5),
          'untracked_v5mix': sum(not v['v5mix']['tracked'] for v in p5),
          'untracked_pairs': [(e, o, a) for (e, o), v in sorted(by.items()) if o in V5 for a in ('v2', 'v5mix')
                              if a in v and not v[a]['tracked']]}
    if both:
        m1['diff_of_medians_mm'] = round(float(np.median([v['v5mix']['path_mm'] for v in both])
                                               - np.median([v['v2']['path_mm'] for v in both])), 2)
    ok = abs(m1.get('diff_of_medians_mm', 99)) <= 1.0 and m1['untracked_v5mix'] <= m1['untracked_v2']
    m1['rule_result'] = 'would not be falsified' if ok else 'would be falsified'

    def mt2(arms):
        hits, n = 0, 0
        for (e, o), v in sorted(by.items()):
            vv = {a: v[a] for a in arms if a in v and not (a == 'v5mix' and o not in V5)}
            if sum(x['tracked'] for x in vv.values()) < 2 or any(x['video_fit'] is None for x in vv.values()):
                continue
            n += 1
            pick = max(vv, key=lambda a: vv[a]['video_fit'])
            best = min(x['path_mm'] for x in vv.values() if x['tracked'])
            hits += bool(vv[pick]['tracked'] and vv[pick]['path_mm'] <= best + max(1.0, 0.2 * best))
        return {'pairs': n, 'hit_rate': round(hits / n, 3) if n else None}
    return {'H-mt1': m1, 'H-mt2': mt2(['v2', 'v5mix', 'obb']), 'H-mt2_v2_v5mix': mt2(['v2', 'v5mix'])}


def main():
    paths, out = json.load(open(sys.argv[1])), sys.argv[2]
    a = sys.argv[3:]
    lab_set, bad_set = {}, {}
    for t in paths['tracks']:
        lab_set[(t['set'], t['episode'], t['object'])] = t['tracked']
        bad_set[(t['set'], t['episode'], t['object'])] = set(t['bad_frames'])
    res = {'definitions': __doc__.split('Usage:')[0]}
    i = 0
    while i < len(a):
        if a[i] == '--pm':
            name, sl = a[i + 1], a[i + 2]
            j = i + 3
            files = []
            while j < len(a) and not a[j].startswith('--'):
                files.append(a[j])
                j += 1
            lab = {(e, o): v for (s, e, o), v in lab_set.items() if s == sl}
            bad = {(e, o): v for (s, e, o), v in bad_set.items() if s == sl}
            res['pm_' + name] = rescore_pm(files, lab, bad)
            i = j
        elif a[i] == '--mt':
            res['meshtrack'] = rescore_mt(json.load(open(a[i + 1])), lab_set)
            i += 2
        else:
            raise SystemExit('unknown argument ' + a[i])
    json.dump(res, open(out, 'w'), indent=1)
    print(json.dumps(res, indent=1)[:6000])


if __name__ == '__main__':
    main()
