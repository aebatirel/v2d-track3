"""Measures and verdicts of stepN1d_prereg.md (masked-depth registration, ep 23). Written 2026-12-05 ~14:08 UTC before the
run's output existed. DIAGNOSTIC SIDE (mocap) for the errors; the hand / other-object rules are GT-free.
Error: as score_n1b.py (W from board 1 of the N1 off arm, physical board 2's body offset from frames 0-99, the identity
fix's flip F read from the N1b grip arm); near = centroid error <= 20 mm. Carry = dumped frames 161-239 (27).
- H-md: arm C has >= 1 near candidate in >= 14 of the 27 carry frames.
- H-md-ctl: arm A vs the N1b dump pose of the same proposal: median translation difference <= 10 mm, and arm A near in
  <= 2 carry frames.
- Descriptive: near frames per arm in the carry, at 149-155 and at 242-248; GT-free rules on arm C candidates
  (R0' d <= 3 cm; R2 = R0' and centroid > 3 cm from the tracked other object; R3 = R2 and wrist <= 10 cm, the 10 cm
  post hoc from N1b), with d / wrist replayed by pipeline/hand_guard.py over the N1b grip arm's track and checked
  against the values the dump stored online.
Usage: python n1d_score.py N1_RUN N1B_RUN N1D_POSES.npz N1D_MASKS.npz HANDS.npz DATA_ROOT LIB_V2_DIR OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[3] / 'pipeline'))
import hand_guard  # noqa: E402
from pressure_map import align_WX, apply  # noqa: E402
from score_c1_mano import T_of  # noqa: E402

B1, B2 = 'wooden_piece_1', 'wooden_piece_2'
CARRY = range(161, 240)


def main():
    n1, n1b = Path(sys.argv[1]), Path(sys.argv[2])
    R, A = np.load(sys.argv[3]), np.load(sys.argv[4])
    hands, data, lib, out = sys.argv[5], Path(sys.argv[6]), Path(sys.argv[7]), sys.argv[8]
    rows = pq.read_table(data / 't3/track_3/public/data/chunk-000/episode_000023.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    sc = {n: np.asarray(trimesh.sample.sample_surface(trimesh.load(data / f't3mesh/track_3/public/mesh/{n}/{n}_visual.glb',
                                                                    force='mesh'), 300, seed=0)[0]) for n in (B1, B2)}
    P = np.load(n1 / 'results/handguard/off/ep23/poses.npz'); T = len(P['world_T_cam'])
    GT = {n: np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]]) for n in (B1, B2)}
    PW = lambda n: np.stack([P['world_T_cam'][k].astype(float) @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)])  # noqa: E731
    W = align_WX(PW(B1), GT[B1], sc[B1])[0]; Wi = np.linalg.inv(W)
    off2 = PW(B2); Xs = [np.linalg.inv(off2[k]) @ Wi @ GT[B2][k] for k in range(100)]
    X2 = np.eye(4); X2[:3, :3] = Rot.from_matrix(np.stack([x[:3, :3] for x in Xs])).mean().as_matrix(); X2[:3, 3] = np.median([x[:3, 3] for x in Xs], 0)
    c2 = sc[B2].mean(0, keepdims=True)
    d = n1b / 'results/handguard/grip/ep23'
    Pg, raw = np.load(d / 'poses.npz'), np.load(d / 'poses_as_tracked.npz')
    W_C = Pg['world_T_cam'].astype(float)
    F = np.linalg.inv(raw[f'cam_T_{B1}'][0].astype(float)) @ Pg[f'cam_T_{B2}'][0].astype(float)
    err = lambda pose, f: float(np.linalg.norm(apply(W @ W_C[f] @ pose @ F @ X2, c2) - apply(GT[B2][f], c2)) * 1000)  # noqa: E731
    # ---- GT-free hand replay (as perc2: tracking mesh sampled 600 points, seed 0) ----
    meshes = {n: trimesh.load(lib / f'{n}.glb', force='mesh') for n in (B1, B2)}
    pts = {n: np.asarray(trimesh.sample.sample_surface(meshes[n], 600, seed=0)[0]) for n in (B1, B2)}
    HG = hand_guard.HandGuard(hands, W_C, pts, grip=True)
    for i in range(149):
        HG.commit(B1, i, raw[f'cam_T_{B1}'][i].astype(float))
    ev = [e for e in json.load(open(d / 'track_guard.json'))['hand_guard'] if e['event'] == 'separated'][0]
    s, g = ev['hand'], ev['held_at']
    h = HG.hist[(B1, s)]; J = HG.jobj.get((B1, s), {})
    fr = [x[0] for x in h if g - hand_guard.HOLD_WIN <= x[0] <= g and x[1] <= hand_guard.HOLD_M and x[0] in J]
    HG.lost[B1] = {'side': s, 'since': 149, 'last_meas': 149, 'grip': np.median(np.stack([J[k] for k in fr]), 0)}
    Dd = np.load(d / 'guard_dump.npz'); names = [str(x) for x in Dd['names']]
    chk = []
    for j in np.flatnonzero(Dd['object'] == names.index(B1)):
        f = int(Dd['frame'][j]); dd = HG.dist(B1, f, Dd['pose'][j].astype(float), s); ge = HG.grip_err(B1, f, Dd['pose'][j].astype(float), s)
        if dd is not None and not np.isnan(Dd['d'][j]):
            chk.append((abs(dd - Dd['d'][j]), abs(ge - Dd['grip'][j])))
    chk = np.array(chk)
    cen = lambda n, M: apply(M, pts[n]).mean(0)  # noqa: E731
    # ---- per candidate ----
    recs = []
    for k in range(len(R['frame'])):
        f, pose = int(R['frame'][k]), R['pose'][k].astype(float)
        dd, ge = HG.dist(B1, f, pose, s), HG.grip_err(B1, f, pose, s)
        recs.append({'frame': f, 'rank': int(R['rank'][k]), 'arm': str(R['arm'][k]), 'err_mm': round(err(pose, f), 1),
                     'd_cm': None if dd is None else round(100 * dd, 2), 'wrist_cm': None if ge is None else round(100 * ge, 2),
                     'other_cm': round(100 * float(np.linalg.norm(cen(B1, pose) - cen(B2, raw[f'cam_T_{B2}'][f].astype(float)))), 2),
                     'valid_px': int(R['valid_px'][k]), 'sec': round(float(R['sec'][k]), 2)})
    res = {'definitions': __doc__, 'replay_check': {'n': int(len(chk)), 'max_d_diff_mm': round(1000 * float(chk[:, 0].max()), 3),
                                                     'max_wrist_diff_mm': round(1000 * float(chk[:, 1].max()), 3)}}
    near_frames = lambda arm, fr_: sorted({r['frame'] for r in recs if r['arm'] == arm and r['frame'] in fr_ and r['err_mm'] <= 20})  # noqa: E731
    res['near_frames'] = {arm: {'carry': len(near_frames(arm, CARRY)), 'carry_frames': near_frames(arm, CARRY),
                                '149_155': near_frames(arm, range(149, 156)), '242_248': near_frames(arm, range(242, 249))} for arm in 'ABCD'}
    res['best_err_mm_carry'] = {arm: {f: min(r['err_mm'] for r in recs if r['arm'] == arm and r['frame'] == f)
                                      for f in sorted({r['frame'] for r in recs if r['arm'] == arm and r['frame'] in CARRY})} for arm in 'ABCD'}
    # control: arm A vs the dump pose of the same proposal
    dp = {(int(f), int(r)): p.astype(float) for f, r, p in zip(A['frame'], A['rank'], A['dump_pose'])}
    tdiff = [1000 * float(np.linalg.norm(R['pose'][k][:3, 3] - dp[(int(R['frame'][k]), int(R['rank'][k]))][:3, 3]))
             for k in range(len(R['frame'])) if R['arm'][k] == 'A']
    # GT-free rules on arm C
    C = [r for r in recs if r['arm'] == 'C' and r['d_cm'] is not None]
    rule = {'R0p': lambda r: r['d_cm'] <= 3, 'R2': lambda r: r['d_cm'] <= 3 and r['other_cm'] > 3,
            'R3': lambda r: r['d_cm'] <= 3 and r['other_cm'] > 3 and r['wrist_cm'] is not None and r['wrist_cm'] <= 10}
    res['rules_arm_C'] = {}
    for nm, fn in rule.items():
        acc = [r for r in C if fn(r)]; nr = [r for r in C if r['err_mm'] <= 20]
        res['rules_arm_C'][nm] = {'accepted': len(acc), 'precision': round(np.mean([r['err_mm'] <= 20 for r in acc]), 3) if acc else None,
                                  'recall': round(np.mean([fn(r) for r in nr]), 3) if nr else None,
                                  'carry_frames_accepting_near': len({r['frame'] for r in acc if r['err_mm'] <= 20 and r['frame'] in CARRY}),
                                  'carry_frames_accepting_far': len({r['frame'] for r in acc if r['err_mm'] > 20 and r['frame'] in CARRY})}
    nc = res['near_frames']['C']['carry']; na = res['near_frames']['A']['carry']; mt = float(np.median(tdiff)) if tdiff else None
    res['verdicts'] = {
        'H-md': {'carry_frames_near_C': nc, 'bar': 14, 'verdict': 'not falsified' if nc >= 14 else 'falsified'},
        'H-md-ctl': {'median_tdiff_A_vs_dump_mm': None if mt is None else round(mt, 1), 'carry_frames_near_A': na,
                     'verdict': 'not falsified' if mt is not None and mt <= 10 and na <= 2 else 'falsified'}}
    res['candidates'] = recs
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps({k: res[k] for k in ('verdicts', 'replay_check', 'near_frames', 'rules_arm_C')}, indent=1, default=float))


if __name__ == '__main__':
    main()
