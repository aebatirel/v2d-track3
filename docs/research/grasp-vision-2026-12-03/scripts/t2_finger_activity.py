"""Track 2 tier 1 (SOMA-X multiview capture): are the fingers really articulated, and do they move with the grasps?

Data-only check (pyarrow + numpy; no body-model code is run). Per episode and hand:
  - flexion proxy per finger = sum of the rotation-vector norms of its joints 1-3 (radians; pose entries are
    joint-local rotations relative to the T-pose orient, so 0 = straight T-pose finger);
  - its 5-95 % spread over the episode (a frozen or default hand gives ~0);
  - the share of frames where the fingers are flexed more than 0.5 rad above their episode minimum;
  - the correlation of the hand's total flexion with object speed (fingers close while the object moves?).
Object: visibility share, path length, speed percentiles, moving share (> 5 cm/s).
Usage: python -I t2_finger_activity.py INFO.json OUT.json EP.parquet [EP.parquet ...]
INFO.json is the dataset's meta/info.json (joint order of observation.human.pose)."""
import json
import sys

import numpy as np
import pyarrow.parquet as pq

FINGERS = ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky')
FPS = 30.0


def joint_names(info):
    names = json.load(open(info))['features']['observation.human.pose']['names']
    return [n.rsplit('.', 1)[0] for n in names[::3]]


def episode(path, jn):
    t = pq.read_table(path)
    meta = t.schema.metadata or {}
    P = np.stack(t.column('observation.human.pose').to_numpy(zero_copy_only=False)).astype(float)
    T = len(P)
    P = P.reshape(T, 77, 3)
    O = np.stack(t.column('observation.object.pose').to_numpy(zero_copy_only=False)).astype(float)
    vis = np.asarray(t.column('observation.object.visible').to_numpy(zero_copy_only=False), bool)
    x = O[:, :3].copy()
    x[~vis] = np.nan
    step = np.linalg.norm(np.diff(x, axis=0), axis=1)
    sp = np.concatenate([[np.nan], step * FPS])
    ep = {'frames': T, 'object': meta.get(b'objects', b'').decode()[:80],
          'object_visible_share': round(float(vis.mean()), 3),
          'object_path_m': round(float(np.nansum(step)), 3),
          'object_speed_p50_p95_mps': [round(float(np.nanpercentile(sp, q)), 3) for q in (50, 95)],
          'object_moving_share': round(float(np.nanmean(sp > 0.05)), 3)}
    ang = np.linalg.norm(P, axis=2)  # (T, 77) rotation angle per joint
    for side in ('Left', 'Right'):
        hand = {}
        tot = np.zeros(T)
        for f in FINGERS:
            idx = [jn.index(f'{side}Hand{f}{k}') for k in (1, 2, 3)]
            flex = ang[:, idx].sum(1)
            tot += flex
            lo, hi = np.percentile(flex, [5, 95])
            hand[f] = {'p5': round(float(lo), 3), 'p95': round(float(hi), 3), 'spread': round(float(hi - lo), 3),
                       'flexed_share': round(float(np.mean(flex > flex.min() + 0.5)), 3)}
        ok = np.isfinite(sp)
        c = np.corrcoef(tot[ok], sp[ok])[0, 1] if ok.sum() > 10 and np.std(tot[ok]) > 0 else float('nan')
        hand['total_spread_rad'] = round(float(np.subtract(*np.percentile(tot, [95, 5]))), 3)
        hand['corr_total_flex_vs_object_speed'] = round(float(c), 3)
        ep[side] = hand
    return ep


def main(info, out, paths):
    jn = joint_names(info)
    res = {p.rsplit('/', 1)[-1]: episode(p, jn) for p in paths}
    json.dump(res, open(out, 'w'), indent=1)
    for k, v in res.items():
        print(k, v['object'], 'vis', v['object_visible_share'], 'path', v['object_path_m'], 'moving', v['object_moving_share'])
        for side in ('Left', 'Right'):
            h = v[side]
            print('  ', side, 'spread', {f: h[f]['spread'] for f in FINGERS}, 'corr', h['corr_total_flex_vs_object_speed'])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
