"""N1b post-hoc diagnosis (written 2026-12-05 ~13:45 UTC, after the pre-registered scoring in score_n1b.py).
DIAGNOSTIC SIDE: reads mocap, after inference. Not a pre-registered test.
Questions:
  1. Per arm, physical board 2's centroid error per frame around the loss and at the table recovery (~245).
  2. The wrist displacement of dumped candidates that pass R0 (plausible, d <= 3 cm), near vs not near.
  3. Which online candidates the grip arm tested (track_guard.json), against the dump at the same frame.
  4. For every dumped frame: is the true board 2 in the rectified image, its camera depth and board 1's; for each
     candidate mask the share of the TRUE board 2 / board 1 surface samples and of the TRACKED board 1 (inference
     output) that project into it, and the candidate's error to board 2 and to board 1.
Alignment as in score_n1b.py (W from board 1 of the N1 off arm; body offsets X from frames 0-99). Projection with
perc2's rectified KR (stereoRectify as in pipeline/perc2.py). Masks are stored at 1/4 resolution (250 x 400).
Usage: python n1b_posthoc.py N1_RUN_DIR N1B_RUN_DIR DATA_ROOT LIB_V2_DIR OUT.json"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pressure_map import align_WX, apply  # noqa: E402
from score_c1_mano import T_of  # noqa: E402

B1, B2 = 'wooden_piece_1', 'wooden_piece_2'


def rect_K(calib):
    C = json.load(open(calib)); cam = C['cameras']
    sp = [p for p in C['stereo_pairs'] if p['camera'] == 'ego'][0]
    K_ = lambda n: np.array(cam[n]['intrinsic_matrix'], float)  # noqa: E731
    D_ = lambda n: np.array(cam[n]['distortion_coefficients'], float)  # noqa: E731
    E = np.array(sp['left_to_right'], float)
    P1 = cv2.stereoRectify(K_('ego_cam_c'), D_('ego_cam_c'), K_('ego_cam_b'), D_('ego_cam_b'), (1280, 800), E[:3, :3].copy(),
                           E[:3, 3].reshape(3, 1).copy(), alpha=0, newImageSize=(1600, 1000), flags=cv2.CALIB_ZERO_DISPARITY)[3]
    return P1[:3, :3]


def main():
    n1, n1b, data, lib = (Path(a) for a in sys.argv[1:5])
    out = sys.argv[5]
    KR = rect_K(data / 't3/track_3/public/meta/camera_calibration.json')
    rows = pq.read_table(data / 't3/track_3/public/data/chunk-000/episode_000023.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    smp = lambda p: np.asarray(trimesh.sample.sample_surface(trimesh.load(p, force='mesh'), 300, seed=0)[0])  # noqa: E731
    sc = {n: smp(data / f't3mesh/track_3/public/mesh/{n}/{n}_visual.glb') for n in (B1, B2)}
    lib_b1 = smp(lib / 'wooden_piece_2.glb')          # tracking mesh of raw wp2 = physical board 1 (identity swapped)
    arms = {'off': n1 / 'results/handguard/off/ep23', 'on': n1 / 'results/handguard/on/ep23', 'grip': n1b / 'results/handguard/grip/ep23'}
    P = {a: np.load(d / 'poses.npz') for a, d in arms.items()}
    T = len(P['off']['world_T_cam'])
    GT = {n: np.stack([T_of(np.array([x for x in r if x['name'] == n][0]['pose'], float)) for r in rows[:T]]) for n in (B1, B2)}
    PW = lambda a, n: np.stack([P[a]['world_T_cam'][k].astype(float) @ P[a][f'cam_T_{n}'][k].astype(float) for k in range(T)])  # noqa: E731
    W = align_WX(PW('off', B1), GT[B1], sc[B1])[0]; Wi = np.linalg.inv(W)
    X = {}
    for n in (B1, B2):
        o = PW('off', n); Xs = [np.linalg.inv(o[k]) @ Wi @ GT[n][k] for k in range(100)]
        X[n] = np.eye(4); X[n][:3, :3] = Rot.from_matrix(np.stack([x[:3, :3] for x in Xs])).mean().as_matrix()
        X[n][:3, 3] = np.median([x[:3, 3] for x in Xs], 0)
    c = {n: sc[n].mean(0, keepdims=True) for n in (B1, B2)}
    d = arms['grip']; W_C = P['grip']['world_T_cam'].astype(float)
    raw = np.load(d / 'poses_as_tracked.npz')
    F = np.linalg.inv(raw[f'cam_T_{B1}'][0].astype(float)) @ P['grip'][f'cam_T_{B2}'][0].astype(float)  # raw wp1 -> physical b2
    err = lambda Mw, k, n: float(np.linalg.norm(apply(W @ Mw @ F @ X[B2], c[B2]) - apply(GT[n][k], c[n])) * 1000)  # noqa: E731
    res = {'definitions': __doc__}
    # 1. per-arm error around the loss
    fr = list(range(140, 162)) + [170, 200, 230, 244, 246, 250, 260, 280]
    res['arm_err_mm'] = {}
    for a in arms:
        M = PW(a, B2)
        res['arm_err_mm'][a] = {k: round(float(np.linalg.norm(apply(W @ M[k] @ X[B2], c[B2]) - apply(GT[B2][k], c[B2])) * 1000)) for k in fr}
    # 2. wrist displacement of R0 candidates
    D = np.load(d / 'guard_dump.npz'); names = [str(x) for x in D['names']]
    sel = np.flatnonzero(D['object'] == names.index(B1))
    r0 = [{'frame': int(D['frame'][j]), 'wrist_cm': round(100 * float(D['grip'][j]), 1),
           'err_mm': round(err(W_C[int(D['frame'][j])] @ D['pose'][j].astype(float), int(D['frame'][j]), B2))}
          for j in sel if D['plausible'][j] == 1 and D['d'][j] <= 0.03]
    near = [x['wrist_cm'] for x in r0 if x['err_mm'] <= 20]; far = [x['wrist_cm'] for x in r0 if x['err_mm'] > 20]
    res['R0_wrist'] = {'candidates': r0, 'near_wrist_cm_range': [min(near), max(near)] if near else None,
                       'far_wrist_cm_range': [min(far), max(far)] if far else None}
    # 3. online candidates of the grip arm
    ev = json.load(open(d / 'track_guard.json'))['hand_guard']
    cand = [e for e in ev if e['event'] == 'candidate']
    res['online'] = {'tested': len(cand), 'redetect_frames': sorted({e['frame'] for e in cand}),
                     'at_149': [e for e in cand if e['frame'] == 149],
                     'within_3cm': [(e['frame'], e['d_cm'], e['grip_cm'], e['plausible']) for e in cand if e['d_cm'] is not None and e['d_cm'] <= 3]}
    # 4. masks vs true boards
    def proj_share(p, m):
        z = p[:, 2]; uv = (p @ KR.T)[:, :2] / z[:, None]
        ok = (z > 0) & (uv[:, 0] >= 0) & (uv[:, 0] < 1600) & (uv[:, 1] >= 0) & (uv[:, 1] < 1000)
        q = np.clip((uv[ok] / 4).astype(int), 0, [399, 249])
        return round(float(m[q[:, 1], q[:, 0]].sum() / len(p)), 2), round(float(ok.mean()), 2)
    cam_true = lambda n, k: apply(np.linalg.inv(W_C[k]) @ Wi @ GT[n][k] @ np.linalg.inv(X[n]), sc[n])  # noqa: E731
    res['frames'] = []
    for f in sorted({int(x) for x in D['frame'][sel]}):
        p2, p1 = cam_true(B2, f), cam_true(B1, f)
        tr1 = apply(raw[f'cam_T_{B2}'][f].astype(float), lib_b1)
        cs = []
        for j in sel[D['frame'][sel] == f]:
            m = np.unpackbits(D['mask'][j])[:250 * 400].reshape(250, 400).astype(bool)
            Mw = W_C[f] @ D['pose'][j].astype(float)
            cs.append({'rank': int(D['rank'][j]), 'assigned': int(D['assigned'][j]), 'score': round(float(D['score'][j]), 2),
                       'plausible': int(D['plausible'][j]), 'mask_px_quarter': int(m.sum()),
                       'true_b2_in_mask': proj_share(p2, m)[0], 'true_b1_in_mask': proj_share(p1, m)[0],
                       'tracked_b1_in_mask': proj_share(tr1, m)[0], 'err_b2_mm': round(err(Mw, f, B2)), 'err_b1_mm': round(err(Mw, f, B1)),
                       'd_cm': None if np.isnan(D['d'][j]) else round(100 * float(D['d'][j]), 1),
                       'wrist_cm': None if np.isnan(D['grip'][j]) else round(100 * float(D['grip'][j]), 1)})
        res['frames'].append({'frame': f, 'true_b2_in_image': proj_share(p2, np.ones((250, 400), bool))[1],
                              'depth_b2_m': round(float(np.median(p2[:, 2])), 3), 'depth_b1_m': round(float(np.median(p1[:, 2])), 3),
                              'b2_b1_centroid_mm': round(float(np.linalg.norm(apply(GT[B2][f], c[B2]) - apply(GT[B1][f], c[B1])) * 1000)),
                              'merged_masks': sum(x['true_b2_in_mask'] >= 0.5 and x['true_b1_in_mask'] >= 0.5 for x in cs),
                              'b2_only_masks': sum(x['true_b2_in_mask'] >= 0.5 and x['true_b1_in_mask'] < 0.2 for x in cs),
                              'best': min(cs, key=lambda x: x['err_b2_mm']), 'candidates': cs})
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps({k: res[k] for k in ('arm_err_mm',)}, default=float))
    print('R0 wrist near', res['R0_wrist']['near_wrist_cm_range'], 'far', res['R0_wrist']['far_wrist_cm_range'])
    print('online at 149', [(e['d_cm'], e['grip_cm'], e['plausible']) for e in res['online']['at_149']])
    for x in res['frames']:
        b = x['best']
        print(x['frame'], 'in_img', x['true_b2_in_image'], 'z b2/b1 %.3f/%.3f' % (x['depth_b2_m'], x['depth_b1_m']), 'sep', x['b2_b1_centroid_mm'],
              'merged', x['merged_masks'], 'b2only', x['b2_only_masks'], '| best rank', b['rank'], 'asg', b['assigned'], 'e_b2', b['err_b2_mm'],
              'e_b1', b['err_b1_mm'], 'b2in', b['true_b2_in_mask'], 'b1in', b['true_b1_in_mask'], 'trk_b1in', b['tracked_b1_in_mask'])


if __name__ == '__main__':
    main()
