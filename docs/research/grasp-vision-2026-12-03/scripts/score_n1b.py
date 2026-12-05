"""Measures and verdicts of stepN1b_prereg.md (candidate dump + grip-consistent acceptance, ep 23). DIAGNOSTIC SIDE
(mocap). Written 2026-12-05 ~13:17 UTC while the N1b run was going (no output seen).
Alignment: W (mocap world <- our world) from physical board 1 of the N1 off arm (tracked, 3.5 mm); physical board 2's
body offset X2 from frames 0-99 of the N1 off arm's fixed track. Candidates (raw perc2 object, camera frame) are mapped
to physical board 2 by the identity fix's flip F, read numerically from the arm's as-tracked and fixed poses.
near = centroid error <= 20 mm.
- Q1: dumped frames with >= 1 near candidate; per-frame best error; near candidates' rank, table test, d, wrist.
- Q2: precision / recall over dumped candidates with a measured hand: R0 = plausible & d <= 3 cm; R1 = R0 & wrist <= 5 cm.
- H-g1: no accepted re-detection in grip/ep23 is > 50 mm off.
- H-g2: physical board 2 in grip/ep23 near in >= 20 % of frames 146-244.
- H-g3: physical board 2 tracked by path_metrics.
Usage: python score_n1b.py N1_RUN_DIR N1B_RUN_DIR DATA_ROOT OUT.json   (DATA_ROOT: t3/, t3mesh/)"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, str(Path(__file__).resolve().parent))
from path_metrics import path_errors, summary  # noqa: E402
from pressure_map import align_WX, apply  # noqa: E402
from score_c1_mano import T_of  # noqa: E402

B1, B2 = 'wooden_piece_1', 'wooden_piece_2'


def main():
    n1, n1b, data, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    rows = pq.read_table(data / 't3/track_3/public/data/chunk-000/episode_000023.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    sc = {n: np.asarray(trimesh.sample.sample_surface(trimesh.load(data / f't3mesh/track_3/public/mesh/{n}/{n}_visual.glb',
                                                                    force='mesh'), 300, seed=0)[0]) for n in (B1, B2)}
    arms = {'off': n1 / 'results/handguard/off/ep23', 'on': n1 / 'results/handguard/on/ep23',
            'grip': n1b / 'results/handguard/grip/ep23'}
    P = {a: np.load(d / 'poses.npz') for a, d in arms.items()}
    T = len(P['off']['world_T_cam'])
    GT = {n: np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]]) for n in (B1, B2)}
    PW = lambda a, n: np.stack([P[a]['world_T_cam'][k].astype(float) @ P[a][f'cam_T_{n}'][k].astype(float) for k in range(T)])  # noqa: E731
    W, _, _ = align_WX(PW('off', B1), GT[B1], sc[B1])
    Wi = np.linalg.inv(W)
    off2 = PW('off', B2)
    Xs = [np.linalg.inv(off2[k]) @ Wi @ GT[B2][k] for k in range(100)]
    X2 = np.eye(4)
    X2[:3, :3] = Rot.from_matrix(np.stack([x[:3, :3] for x in Xs])).mean().as_matrix()
    X2[:3, 3] = np.median([x[:3, 3] for x in Xs], 0)
    c2 = sc[B2].mean(0, keepdims=True)
    err = lambda Mw, k: float(np.linalg.norm(apply(W @ Mw @ X2, c2) - apply(GT[B2][k], c2)) * 1000)  # noqa: E731
    res = {'definitions': __doc__, 'arms': {}}
    E = {}
    for a in arms:
        M = PW(a, B2)
        E[a] = np.array([err(M[k], k) for k in range(T)])
        w = E[a][146:245]
        _, _, ea, ec = path_errors(M, GT[B2], sc[B2])
        res['arms'][a] = {'window_146_244': {'near_share': round(float(np.mean(w <= 20)), 3), 'median_mm': round(float(np.median(w)), 1)},
                          'all_frames': {'near_share': round(float(np.mean(E[a] <= 20)), 3), 'median_mm': round(float(np.median(E[a])), 1)},
                          'path_metric': {k: v for k, v in summary(ea, ec).items() if k != 'bad_frames'}}
    # identity fix flip of the grip arm: raw object -> physical board 2
    d = arms['grip']
    raw = np.load(d / 'poses_as_tracked.npz') if (d / 'poses_as_tracked.npz').exists() else P['grip']
    fix = json.load(open(d / 'identity_fix.json')) if (d / 'identity_fix.json').exists() else {}
    src = B1 if (fix.get('best') or [None, 'as tracked'])[1] == 'swapped' else B2
    F = np.linalg.inv(raw[f'cam_T_{src}'][0].astype(float)) @ P['grip'][f'cam_T_{B2}'][0].astype(float)
    res['identity'] = {'raw_source_of_physical_board_2': src, 'flip_F': np.round(F, 3).tolist()}
    # guard events of the grip arm
    g = json.load(open(d / 'track_guard.json'))
    ev = g.get('hand_guard', [])
    res['grip_events'] = [e for e in ev if e['event'] != 'candidate']
    W_C = P['grip']['world_T_cam'].astype(float)
    acc = [e for e in ev if e['event'] == 'candidate' and e['accepted']]
    acc_err = [{'frame': e['frame'], 'err_mm': round(float(E['grip'][e['frame']]), 1), 'd_cm': e['d_cm'], 'wrist_cm': e['grip_cm']} for e in acc]
    cand = [e for e in ev if e['event'] == 'candidate']
    res['grip_candidates_tested'] = len(cand)
    # dump (Q1, Q2)
    Dp = d / 'guard_dump.npz'
    if Dp.exists():
        D = np.load(Dp)
        names = [str(x) for x in D['names']]
        sel = np.flatnonzero(D['object'] == names.index(src))
        e = np.array([err(W_C[int(D['frame'][j])] @ D['pose'][j].astype(float) @ F, int(D['frame'][j])) for j in sel])
        fr = D['frame'][sel]
        per = {int(f): round(float(e[fr == f].min()), 1) for f in np.unique(fr)}
        near = e <= 20
        meas = ~np.isnan(D['d'][sel])
        R0 = (D['plausible'][sel] == 1) & (D['d'][sel] <= 0.03)
        R1 = R0 & (D['grip'][sel] <= 0.05)
        pr = lambda r: {'accepted': int((r & meas).sum()), 'precision': round(float(near[r & meas].mean()), 3) if (r & meas).any() else None,  # noqa: E731
                        'recall': round(float(r[near & meas].mean()), 3) if (near & meas).any() else None}
        res['Q1'] = {'dumped_frames': int(len(per)), 'candidates': int(len(sel)),
                     'frames_with_near_candidate': int(sum(v <= 20 for v in per.values())),
                     'best_err_mm_per_frame': per,
                     'near_candidates': [{'frame': int(fr[j]), 'rank': int(D['rank'][sel][j]), 'assigned': int(D['assigned'][sel][j]),
                                          'score': round(float(D['score'][sel][j]), 3), 'plausible': int(D['plausible'][sel][j]),
                                          'd_cm': None if np.isnan(D['d'][sel][j]) else round(100 * float(D['d'][sel][j]), 1),
                                          'wrist_cm': None if np.isnan(D['grip'][sel][j]) else round(100 * float(D['grip'][sel][j]), 1),
                                          'err_mm': round(float(e[j]), 1)} for j in np.flatnonzero(near)]}
        res['Q2'] = {'candidates_with_measured_hand': int(meas.sum()), 'near_with_measured_hand': int((near & meas).sum()),
                     'R0': pr(R0), 'R1': pr(R1)}
    w = res['arms']['grip']['window_146_244']['near_share']
    res['verdicts'] = {
        'H-g1': {'accepted': acc_err, 'verdict': 'not falsified' if all(x['err_mm'] <= 50 for x in acc_err) else 'falsified',
                 'note': 'vacuous (nothing accepted)' if not acc_err else ''},
        'H-g2': {'near_share_146_244': w, 'verdict': 'not falsified' if w >= 0.20 else 'falsified'},
        'H-g3': {'tracked': res['arms']['grip']['path_metric']['tracked'],
                 'verdict': 'not falsified' if res['arms']['grip']['path_metric']['tracked'] else 'falsified'}}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps({k: res[k] for k in ('verdicts', 'arms', 'Q2') if k in res}, indent=1, default=float))
    if 'Q1' in res:
        print(json.dumps({k: v for k, v in res['Q1'].items() if k != 'near_candidates'}, default=float))
        print('near candidates:', len(res['Q1']['near_candidates']))


if __name__ == '__main__':
    main()
