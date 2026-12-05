"""Verdicts of stepN1g_prereg.md (held-out GT-free check of hand-triggered recovery on the 20 eval episodes). Written
2026-12-05 ~18:45 UTC before any N1g output existed. GT-FREE: reads perc2 outputs, logs and video_fit only.
- VO precondition: an episode whose world_T_cam differs from the 24 Oct eval run's by > 1e-4 is excluded (its hands are
  in another frame).
- H-gen1: the separation trigger fires on <= 2 of the valid episodes.
- H-gen2: for every event that accepted a frame, the recovered object's video_fit median over the frames recovery
  changed (frames whose pose differs from the base run's by > 1e-6) >= the base run's median over the same frames,
  and its whole-episode median is not lower than the base's by more than 0.02. Untested if no event accepted a frame.
Usage: python score_n1g.py N1G_RUN_DIR OUT.json     (N1G_RUN_DIR/results/n1g/{ep<N>,base/ep<N>}/)"""
import json
import sys
from pathlib import Path

import numpy as np

EPS = [1, 3, 5, 6, 8, 10, 14, 15, 16, 19, 20, 25, 28, 30, 32, 33, 35, 36, 37, 38]
VO_TOL = 1e-4


def vf_frames(path, n):
    j = json.load(open(path))['objects'].get(n) or {}
    return {int(k): v for k, v in j.get('per_frame', [])}, j.get('score')


def main():
    O, out = Path(sys.argv[1]) / 'results' / 'n1g', sys.argv[2]
    res = {'definitions': __doc__, 'episodes': {}}
    valid, fired, missing, excluded, events = [], [], [], [], []
    for ep in EPS:
        d = O / f'ep{ep}'
        if not (d / 'n1g_summary.json').exists():
            missing.append(ep); res['episodes'][ep] = {'missing': True}; continue
        s = json.load(open(d / 'n1g_summary.json'))
        e = {'vo_max_diff_vs_oct24': s['vo_max_diff_vs_oct24'], 'separations': s['separations'], 'recover': s['recover']}
        if s['vo_max_diff_vs_oct24'] is None or s['vo_max_diff_vs_oct24'] > VO_TOL:
            excluded.append(ep); e['excluded'] = 'VO differs from the 24 Oct run (or no old poses)'
        else:
            valid.append(ep)
            if s['separations']:
                fired.append(ep)
        b = O / 'base' / f'ep{ep}'
        for ev in s['recover']:
            if not ev.get('accepted'):
                continue
            n = ev['object']; r = {'episode': ep, 'object': n, 'summary': ev, 'valid_episode': ep in valid}
            if not ((d / 'video_fit.json').exists() and (b / 'video_fit.json').exists() and (b / 'poses.npz').exists()):
                r['verdict'] = 'MISSING base or video_fit'; events.append(r); continue
            A, B = np.load(d / 'poses.npz')[f'cam_T_{n}'], np.load(b / 'poses.npz')[f'cam_T_{n}']
            m = min(len(A), len(B))
            changed = [k for k in range(m) if np.abs(A[k] - B[k]).max() > 1e-6]
            fa, sa = vf_frames(d / 'video_fit.json', n); fb, sb = vf_frames(b / 'video_fit.json', n)
            ks = [k for k in changed if fa.get(k) is not None and fb.get(k) is not None]
            ma = float(np.median([fa[k] for k in ks])) if ks else None
            mb = float(np.median([fb[k] for k in ks])) if ks else None
            r.update({'changed_frames': [changed[0], changed[-1], len(changed)] if changed else None, 'scored_changed_frames': len(ks),
                      'vf_changed_rec': ma, 'vf_changed_base': mb, 'vf_episode_rec': sa, 'vf_episode_base': sb})
            ok = ma is not None and ma >= mb and sa is not None and sb is not None and sa >= sb - 0.02
            r['verdict'] = 'pass' if ok else 'fail'
            events.append(r)
    res['events'] = events
    acted = [r for r in events if r.get('valid_episode')]
    res['verdicts'] = {
        'VO': {'valid': valid, 'excluded': excluded, 'missing': missing},
        'H-gen1': {'fired': fired, 'valid_episodes': len(valid),
                   'verdict': ('INCOMPLETE ' if missing else '') + ('not falsified' if len(fired) <= 2 else 'falsified')},
        'H-gen2': {'events_acted': len(acted), 'failed': [(r['episode'], r['object']) for r in acted if r['verdict'] != 'pass'],
                   'verdict': 'untested (no event accepted a frame)' if not acted else
                   'not falsified' if all(r['verdict'] == 'pass' for r in acted) else 'falsified'}}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res['verdicts'], indent=1, default=float))
    for r in events:
        print({k: r.get(k) for k in ('episode', 'object', 'changed_frames', 'scored_changed_frames', 'vf_changed_rec', 'vf_changed_base', 'vf_episode_rec', 'vf_episode_base', 'verdict')})


if __name__ == '__main__':
    main()
