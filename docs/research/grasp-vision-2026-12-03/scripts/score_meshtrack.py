"""Score step 3 (step3_prereg.md): path error per (arm, episode, object) against mocap, and the verdicts H-mt1, H-mt2.
Runs on the agent's CPU after the box; reads mocap and the public scans (diagnostic side only).
- Path error = ADD-S of 300 public-scan points after one world alignment W and one body offset X per object
  (pressure_map.align_WX, as traj_decomp.py "ADD-S W+X"); tracked = <= 20 mm.
- Fit-to-video score: video_fit.json from the box (no ground truth).
Usage: python score_meshtrack.py RESULTS_DIR (…/results/meshtrack) GT_ROOT SCAN_ROOT OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pressure_map import align_WX  # noqa: E402
from score_c1_mano import T_of  # noqa: E402

V5 = ['beige_cup', 'blue_cup', 'mini_dust_pan', 'mini_sweeper', 'plastic_dish_rack', 'water_pitcher']
ARMS = ['v2', 'v5mix', 'obb']


def main():
    res, gt_root, scan_root, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    pts = {}
    rows_all = []
    eps = sorted({int(p.name[2:]) for a in ARMS for p in (res / a).glob('ep*') if (p / 'poses.npz').exists()})
    for ep in eps:
        rows = pq.read_table(gt_root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                             columns=['observation.objects']).column('observation.objects').to_pylist()
        for a in ARMS:
            D = res / a / f'ep{ep}'
            if not (D / 'poses.npz').exists():
                continue
            P = np.load(D / 'poses.npz')
            vf = json.load(open(D / 'video_fit.json'))['objects'] if (D / 'video_fit.json').exists() else {}
            Tg = min(len(P['world_T_cam']), len(rows))
            for n in [k[6:] for k in P.files if k.startswith('cam_T_')]:
                if n not in pts:
                    sp = scan_root / n / f'{n}.glb'
                    sp = sp if sp.exists() else scan_root / n / f'{n}_visual.glb'
                    pts[n] = np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 300, seed=0)[0])
                PW = np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tg)])
                GT = np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:Tg]])
                e = 1000 * align_WX(PW, GT, pts[n])[2]
                rows_all.append({'episode': ep, 'object': n, 'arm': a, 'path_mm': round(e, 2), 'tracked': bool(e <= 20),
                                 'video_fit': (vf.get(n) or {}).get('score')})
            print(ep, a, flush=True)
    by = {}
    for r in rows_all:
        by.setdefault((r['episode'], r['object']), {})[r['arm']] = r
    s = {'pairs': len(by)}
    for a in ARMS:
        R = [r for r in rows_all if r['arm'] == a]
        tr = [r['path_mm'] for r in R if r['tracked']]
        vfs = [r['video_fit'] for r in R if r['video_fit'] is not None]
        s[a] = {'tracks': len(R), 'untracked': sum(not r['tracked'] for r in R),
                'path_median_tracked_mm': round(float(np.median(tr)), 2) if tr else None,
                'path_p90_tracked_mm': round(float(np.percentile(tr, 90)), 2) if tr else None,
                'video_fit_median': round(float(np.median(vfs)), 3) if vfs else None}
    # H-mt1: the six v5 objects, pairs tracked in both v2 and v5mix
    p5 = [v for (ep, o), v in by.items() if o in V5 and 'v2' in v and 'v5mix' in v]
    both = [v for v in p5 if v['v2']['tracked'] and v['v5mix']['tracked']]
    m1 = {'pairs_v5_objects': len(p5), 'pairs_tracked_both': len(both),
          'untracked_v2': sum(not v['v2']['tracked'] for v in p5), 'untracked_v5mix': sum(not v['v5mix']['tracked'] for v in p5)}
    if both:
        m1['median_v2_mm'] = round(float(np.median([v['v2']['path_mm'] for v in both])), 2)
        m1['median_v5mix_mm'] = round(float(np.median([v['v5mix']['path_mm'] for v in both])), 2)
        m1['diff_of_medians_mm'] = round(m1['median_v5mix_mm'] - m1['median_v2_mm'], 2)
        m1['median_of_diffs_mm'] = round(float(np.median([v['v5mix']['path_mm'] - v['v2']['path_mm'] for v in both])), 2)
    po = [v for (ep, o), v in by.items() if 'v2' in v and 'obb' in v and v['v2']['tracked'] and v['obb']['tracked']]
    m1['obb_check'] = {'pairs_tracked_both': len(po),
                       'untracked_v2_all': sum(not v['v2']['tracked'] for v in by.values() if 'v2' in v and 'obb' in v),
                       'untracked_obb_all': sum(not v['obb']['tracked'] for v in by.values() if 'v2' in v and 'obb' in v)}
    if po:
        m1['obb_check']['diff_of_medians_mm'] = round(float(np.median([v['obb']['path_mm'] for v in po])
                                                            - np.median([v['v2']['path_mm'] for v in po])), 2)
    s['H-mt1'] = m1

    # H-mt2: does the highest fit-to-video arm have (near-)best path?
    def mt2(arms):
        hits, n, detail = 0, 0, []
        for (ep, o), v in sorted(by.items()):
            # note 2026-12-04 ~23:30 (step3_prereg.md): an arm whose mesh for o is byte-identical to v2's (v5mix on the
            # non-v5 objects) is not a separate candidate
            vv = {a: v[a] for a in arms if a in v and not (a == 'v5mix' and o not in V5)}
            if sum(x['tracked'] for x in vv.values()) < 2 or any(x['video_fit'] is None for x in vv.values()):
                continue
            n += 1
            pick = max(vv, key=lambda a: vv[a]['video_fit'])
            best = min(x['path_mm'] for x in vv.values() if x['tracked'])
            hit = vv[pick]['tracked'] and vv[pick]['path_mm'] <= best + max(1.0, 0.2 * best)
            hits += hit
            detail.append({'episode': ep, 'object': o, 'pick': pick, 'hit': bool(hit),
                           'path': {a: vv[a]['path_mm'] for a in vv}, 'video_fit': {a: vv[a]['video_fit'] for a in vv}})
        return {'pairs': n, 'hit_rate': round(hits / n, 3) if n else None, 'detail': detail}
    s['H-mt2'] = mt2(ARMS)
    s['H-mt2_v2_v5mix'] = mt2(['v2', 'v5mix'])

    v = {}
    if m1['pairs_tracked_both'] < 10:
        v['H-mt1'] = 'INVALID: fewer than 10 pairs'
    else:
        ok = abs(m1['diff_of_medians_mm']) <= 1.0 and m1['untracked_v5mix'] <= m1['untracked_v2']
        v['H-mt1'] = 'not falsified' if ok else 'falsified'
        oc = m1['obb_check']
        if ok and oc.get('diff_of_medians_mm') is not None and abs(oc['diff_of_medians_mm']) <= 1.0 \
                and oc['untracked_obb_all'] <= oc['untracked_v2_all']:
            v['H-mt1'] += ' (but obb is also within 1 mm with no more failures: the path is insensitive even to a box)'
    v['H-mt2'] = ('INVALID: fewer than 10 pairs' if s['H-mt2']['pairs'] < 10 else
                  'not falsified' if s['H-mt2']['hit_rate'] >= 0.8 else 'falsified: hit rate < 0.80')
    out_d = {'definitions': __doc__.split('Usage:')[0], 'summary': s, 'verdict': v, 'tracks': rows_all}
    json.dump(out_d, open(out, 'w'), indent=1)
    print(json.dumps({'verdict': v, **{k: s[k] for k in ARMS}, 'H-mt1': m1,
                      'H-mt2': {k: s['H-mt2'][k] for k in ('pairs', 'hit_rate')},
                      'H-mt2_v2_v5mix': {k: s['H-mt2_v2_v5mix'][k] for k in ('pairs', 'hit_rate')}}, indent=1))


if __name__ == '__main__':
    main()
