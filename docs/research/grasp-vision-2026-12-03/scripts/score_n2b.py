"""Verdicts H-A1 and H-A2 of stepN2b_prereg.md (rise clamp) on the 20 public episodes. DIAGNOSTIC SIDE: runs the
clamp (inference only) on each "now" track first, then reads mocap and the public scans to score both versions.
Usage: python score_n2b.py INPUTS.json GT_ROOT SCAN_ROOT LIB OUT_DIR
INPUTS.json: {ep: {"poses": ..., "hands": ..., "table": ...}} (the "now" track set of results/accuracy-20261205/)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rise_clamp  # noqa: E402
from score_handguard import score  # noqa: E402

DROP_MM, FRAC_UP = 0.5, 0.02


def main():
    I, gt, sc, lib, out = json.load(open(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5])
    out.mkdir(parents=True, exist_ok=True)
    res, harm, missing = {}, [], []
    for ep, spec in sorted(I.items(), key=lambda x: int(x[0])):
        if not all(spec.get(k) and Path(spec[k]).exists() for k in ('poses', 'hands', 'table')):
            missing.append(int(ep)); continue
        sys.argv = ['rise_clamp.py', spec['poses'], spec['hands'], lib, spec['table'], str(out / f'ep{ep}_poses.npz'),
                    str(out / f'ep{ep}_log.json')]
        rise_clamp.main()
        log = json.load(open(out / f'ep{ep}_log.json'))
        a, b = score(Path(spec['poses']), int(ep), gt, sc), score(out / f'ep{ep}_poses.npz', int(ep), gt, sc)
        res[ep] = {}
        for n in a:
            x, y = a[n], b[n]
            r = {'clamped_frames': log['objects'][n]['clamped_frames'], 'pins': log['objects'][n]['pins'],
                 'before': {k: x[k] for k in ('adds_median_mm', 'centre_frac_over_20mm', 'tracked')},
                 'after': {k: y[k] for k in ('adds_median_mm', 'centre_frac_over_20mm', 'tracked')}}
            res[ep][n] = r
            if int(ep) != 11 and r['clamped_frames'] > 0:
                bad = (y['adds_median_mm'] > x['adds_median_mm'] + DROP_MM or
                       y['centre_frac_over_20mm'] > x['centre_frac_over_20mm'] + FRAC_UP or (x['tracked'] and not y['tracked']))
                if bad:
                    harm.append((int(ep), n))
            print(ep, n, r['clamped_frames'], r['before'], '->', r['after'])
    e11 = res.get('11', {})
    v = {'H-A1': {'blue_cup': e11.get('blue_cup'), 'beige_cup_clamped': (e11.get('beige_cup') or {}).get('clamped_frames'),
                  'verdict': 'not falsified' if e11 and e11['blue_cup']['after']['tracked'] and e11['beige_cup']['clamped_frames'] == 0
                  else 'falsified'},
         'H-A2': {'pinned_objects': [(int(e), n) for e, d in res.items() if int(e) != 11 for n, r in d.items() if r['clamped_frames'] > 0],
                  'harmed': harm, 'missing_episodes': missing,
                  'verdict': ('INCOMPLETE ' if missing else '') + ('not falsified' if not harm else 'falsified')}}
    json.dump({'definitions': __doc__, 'episodes': res, 'verdicts': v}, open(out / 'score_n2b.json', 'w'), indent=1, default=str)
    print(json.dumps(v, indent=1, default=str))


if __name__ == '__main__':
    main()
