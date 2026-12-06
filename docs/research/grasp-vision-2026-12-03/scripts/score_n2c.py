"""Verdicts of stepN2c_prereg.md (occluder-arrival anchor, CPU). Written 2026-12-06 before any anchor output on real
tracks; adapted from score_n2b_B.py (same base, same criteria, H-C1 / H-C2 = H-B1 / H-B2).
INFERENCE first: anchor_occluded.py on each base track (with our hands), into ARM_DIR. Then DIAGNOSTIC: mocap and scans.
Usage: python score_n2c.py INPUTS_NOW.json N1F_RUN_DIR STEP3_TREE GT_ROOT SCAN_ROOT LIB ARM_DIR OUT.json
(base N1F_RUN_DIR/results/n1f/ep<N>/poses.npz, ep 18 STEP3_TREE/ep18/poses.npz; hands from INPUTS_NOW.json)"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_handguard import score  # noqa: E402
import anchor_occluded  # noqa: E402

EPS = [11, 0, 2, 12, 13, 18, 21, 22, 23, 24, 26, 27, 31]
DROP_MM, MEAN_MM = 1.0, 0.2
SEGS = {'0-59': (0, 60), '60-104': (60, 105), '105-136': (105, 137)}


def seg(c, a, b):
    x = np.asarray(c[a:b])
    return {'centre_median_mm': round(float(np.median(x)), 2), 'centre_over_20mm': int((x > 20).sum()), 'frames': len(x)}


def main():
    I = json.load(open(sys.argv[1]))
    n1f, s3, gt, sc, lib, arm, out = (Path(a) for a in sys.argv[2:9])
    arm.mkdir(parents=True, exist_ok=True)
    res, missing = {'definitions': __doc__, 'episodes': {}}, []
    for ep in EPS:
        a = arm / f'ep{ep}_poses.npz'
        b = s3 / 'ep18' / 'poses.npz' if ep == 18 else n1f / 'results' / 'n1f' / f'ep{ep}' / 'poses.npz'
        if not (b.exists() and Path(I[str(ep)]['hands']).exists()):
            missing.append(ep); continue
        sys.argv = ['anchor_occluded.py', str(b), I[str(ep)]['hands'], str(lib), str(a), str(arm / f'ep{ep}_log.json')]
        anchor_occluded.main()                                          # inference, before any ground truth is read
        A, B = score(a, ep, gt, sc), score(b, ep, gt, sc)
        mo = {x['object']: x for x in json.load(open(arm / f'ep{ep}_log.json'))['anchors'] if x['frames'] > 0}
        e = {}
        for n in A:
            e[n] = {'arm': {k: v for k, v in A[n].items() if k != '_centre'}, 'base': {k: v for k, v in B[n].items() if k != '_centre'},
                    'anchor_log': [x for x in json.load(open(arm / f'ep{ep}_log.json'))['anchors'] if x['object'] == n and x['frames'] > 0]}
            if ep == 11:
                e[n]['segments_arm'] = {k: seg(A[n]['_centre'], *v) for k, v in SEGS.items()}
                e[n]['segments_base'] = {k: seg(B[n]['_centre'], *v) for k, v in SEGS.items()}
        res['episodes'][ep] = e
    E = res['episodes']
    e11 = E.get(11)
    h1 = None if not e11 else (e11['blue_cup']['arm']['tracked'] and e11['beige_cup']['arm']['tracked'] and
                                e11['beige_cup']['arm']['adds_median_mm'] <= e11['beige_cup']['base']['adds_median_mm'] + DROP_MM)
    others = [(ep, n, o) for ep, d in E.items() if ep != 11 for n, o in d.items()]
    lost = [(ep, n) for ep, n, o in others if o['base']['tracked'] and not o['arm']['tracked']]
    worse = [(ep, n, o['base']['adds_median_mm'], o['arm']['adds_median_mm']) for ep, n, o in others
             if o['arm']['adds_median_mm'] > o['base']['adds_median_mm'] + DROP_MM]
    dmean = float(np.mean([o['arm']['adds_median_mm'] - o['base']['adds_median_mm'] for _, _, o in others])) if others else None
    inc = 'INCOMPLETE ' if missing else ''
    res['verdicts'] = {
        'H-C1': {'blue_cup': e11 and {k: e11['blue_cup'][k] for k in ('arm', 'base')}, 'beige_cup': e11 and {k: e11['beige_cup'][k] for k in ('arm', 'base')},
                 'verdict': 'MISSING' if h1 is None else 'not falsified' if h1 else 'falsified'},
        'H-C2': {'objects': len(others), 'tracked_to_untracked': lost, 'worse_than_1mm': worse,
                 'mean_adds_change_mm': None if dmean is None else round(dmean, 3), 'missing_episodes': missing,
                 'verdict': inc + ('not falsified' if not lost and not worse and dmean is not None and dmean <= MEAN_MM else 'falsified')}}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res['verdicts'], indent=1, default=float))
    if e11:
        for n in e11:
            print(n, 'arm', e11[n]['segments_arm'], 'base', e11[n]['segments_base'])


if __name__ == '__main__':
    main()
