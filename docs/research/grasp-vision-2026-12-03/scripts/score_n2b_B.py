"""Verdicts of stepN2b_B_prereg.md (MASK_OTHERS second pass). Written 2026-12-05 about 19:50 UTC, before any output.
DIAGNOSTIC SIDE: reads mocap and the public scans after the run.
Usage: python score_n2b_B.py N2B_RUN_DIR N1F_RUN_DIR STEP3_TREE GT_ROOT SCAN_ROOT OUT.json
(N2B_RUN_DIR/results/n2b/ep<N>/poses.npz; base N1F_RUN_DIR/results/n1f/ep<N>/poses.npz, ep 18 STEP3_TREE/ep18/poses.npz)"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_handguard import score  # noqa: E402

EPS = [11, 0, 2, 12, 13, 18, 21, 22, 23, 24, 26, 27, 31]
DROP_MM, MEAN_MM = 1.0, 0.2
SEGS = {'0-59': (0, 60), '60-104': (60, 105), '105-136': (105, 137)}


def seg(c, a, b):
    x = np.asarray(c[a:b])
    return {'centre_median_mm': round(float(np.median(x)), 2), 'centre_over_20mm': int((x > 20).sum()), 'frames': len(x)}


def main():
    run, n1f, s3, gt, sc, out = (Path(a) for a in sys.argv[1:7])
    res, missing = {'definitions': __doc__, 'episodes': {}}, []
    for ep in EPS:
        a = run / 'results' / 'n2b' / f'ep{ep}' / 'poses.npz'
        b = s3 / 'ep18' / 'poses.npz' if ep == 18 else n1f / 'results' / 'n1f' / f'ep{ep}' / 'poses.npz'
        if not (a.exists() and b.exists()):
            missing.append(ep); continue
        A, B = score(a, ep, gt, sc), score(b, ep, gt, sc)
        g = run / 'results' / 'n2b' / f'ep{ep}' / 'track_guard.json'
        mo = json.load(open(g)).get('mask_others') if g.exists() else None
        e = {}
        for n in A:
            e[n] = {'arm': {k: v for k, v in A[n].items() if k != '_centre'}, 'base': {k: v for k, v in B[n].items() if k != '_centre'},
                    'mask_log': (mo or {}).get(n)}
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
        'H-B1': {'blue_cup': e11 and {k: e11['blue_cup'][k] for k in ('arm', 'base')}, 'beige_cup': e11 and {k: e11['beige_cup'][k] for k in ('arm', 'base')},
                 'verdict': 'MISSING' if h1 is None else 'not falsified' if h1 else 'falsified'},
        'H-B2': {'objects': len(others), 'tracked_to_untracked': lost, 'worse_than_1mm': worse,
                 'mean_adds_change_mm': None if dmean is None else round(dmean, 3), 'missing_episodes': missing,
                 'verdict': inc + ('not falsified' if not lost and not worse and dmean is not None and dmean <= MEAN_MM else 'falsified')}}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res['verdicts'], indent=1, default=float))
    if e11:
        for n in e11:
            print(n, 'arm', e11[n]['segments_arm'], 'base', e11[n]['segments_base'])


if __name__ == '__main__':
    main()
