"""Rise clamp for stacking false lifts (stepN2b_prereg.md, fix A, 2026-12-05). INFERENCE SIDE ONLY.

Inputs: our track (perc2 poses.npz), our MediaPipe hands in the same world (hands.npz), our library meshes, our
reference's table plane (table_frame.npz). Nothing here reads mocap or the episode parquet.

- Lift runs, owner hands, and the baseline / after frames b, a: R-rise of hand_check.py (frozen constants).
- Support test: for each owner hand, ratio = palm rise / rise of the grasped point (the mesh sample nearest the palm at
  b, carried by our track), both from b to a. Unsupported if there is an owner and every owner's ratio is < RATIO
  (and the grasped point rises); supported otherwise; no owner -> abstain.
- Pin: an unsupported run pins the object from its baseline frame b to the onset of the next supported run (or the
  episode end); abstaining runs do not end a pin. h_pin = median centroid height over frames [b - 5, b].
- Clamp: in every pinned frame with h > h_pin, the translation moves down the table normal by h - h_pin.
Usage: python rise_clamp.py POSES.npz HANDS.npz LIB_DIR TABLE.npz OUT_POSES.npz OUT_LOG.json"""
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, __file__.rsplit('/', 1)[0])
import hand_check as hc  # noqa: E402

RATIO = 0.3


def clamp(poses, hands, lib, table):
    names, T, O, S, J, M = hc.load(poses, hands, lib)
    t = np.load(table)
    n, d0 = t['plane_n'].astype(float), float(t['plane_d'])
    log = {'frames': T, 'ratio_bar': RATIO, 'objects': {}}
    new = {}
    for o in names:
        c = np.stack([hc.apply(O[o][k], S[o].mean(0, keepdims=True))[0] for k in range(T)])
        h = (c @ n + d0) * 100
        d = hc.distances(O[o], S[o], J, M, T)
        runs, _ = hc.r_rise(h, d, M, J, (n, d0))
        evs, pins, pin = [], [], None
        for ev in runs:
            ratios = {}
            for s, r in ev['rises'].items():
                b, a = r['b'], r['a']
                i = int(cKDTree(hc.apply(O[o][b], S[o])).query(J[s][b][hc.PALM].mean(0))[1])
                gp = lambda k: float(hc.apply(O[o][k], S[o][i:i + 1])[0] @ n + d0) * 100  # noqa: E731
                rise = gp(a) - gp(b)
                ratios[s] = {'b': b, 'a': a, 'hand_rise_cm': r['hand_rise_cm'], 'grasp_pt_rise_cm': round(rise, 2),
                             'ratio': round(r['hand_rise_cm'] / rise, 3) if rise > 0 else None}
            if not ratios:
                v = 'abstain'
            elif all(x['ratio'] is not None and x['ratio'] < RATIO for x in ratios.values()):
                v = 'unsupported'
            else:
                v = 'supported'
            evs.append({'k0': ev['k0'], 'end': ev['end'], 'verdict': v, 'owners': ratios})
            if v == 'unsupported' and pin is None:
                b = min(x['b'] for x in ratios.values())
                pin = {'from': b, 'h_pin_cm': round(float(np.median(h[max(0, b - 5):b + 1])), 2)}
            elif v == 'supported' and pin is not None:
                pin['to'] = ev['k0'] - 1
                pins.append(pin)
                pin = None
        if pin is not None:
            pin['to'] = T - 1
            pins.append(pin)
        X = O[o].copy()
        moved = 0
        for p in pins:
            for k in range(p['from'], p['to'] + 1):
                ex = h[k] - p['h_pin_cm']
                if ex > 0:
                    X[k][:3, 3] -= ex / 100 * n
                    moved += 1
            p['clamped_frames'] = int(sum(h[k] > p['h_pin_cm'] for k in range(p['from'], p['to'] + 1)))
            p['max_drop_cm'] = round(float(max([0] + [h[k] - p['h_pin_cm'] for k in range(p['from'], p['to'] + 1)])), 2)
        new[o] = X
        log['objects'][o] = {'runs': evs, 'pins': pins, 'clamped_frames': moved}
    return names, T, new, log


def main():
    poses, hands, lib, table, out, out_log = sys.argv[1:7]
    names, T, new, log = clamp(poses, hands, lib, table)
    P = dict(np.load(poses))
    W = P['world_T_cam'].astype(float)
    for o in names:
        A = P[f'cam_T_{o}'].copy()
        for k in range(T):
            A[k] = (np.linalg.inv(W[k]) @ new[o][k]).astype(A.dtype)
        P[f'cam_T_{o}'] = A
    np.savez(out, **P)
    json.dump(log, open(out_log, 'w'), indent=1)
    print(json.dumps({o: {'clamped_frames': v['clamped_frames'], 'pins': v['pins'],
                          'runs': [(r['k0'], r['end'], r['verdict']) for r in v['runs']]} for o, v in log['objects'].items()}))


if __name__ == '__main__':
    main()
