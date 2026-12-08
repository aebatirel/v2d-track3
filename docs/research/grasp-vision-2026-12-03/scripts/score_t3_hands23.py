"""Hands23 zero-shot on the 20 Track 3 PUBLIC episodes (every 6th colour frame). Descriptive, no pass/fail threshold.
Fixed 2026-12-04 before any Hands23 output existed. CPU only.

Ground truth use: object mocap from the public parquets is read ONLY here, after inference (repo rule). Hands23 saw
only the colour frames.
Per frame and hand side: the highest-scoring Hands23 detection of that side (as score_t2_vision.py). A hand is "in
contact" when its contact_state is 'object_contact'. Colour frame j <-> parquet frame k = j - 1 (A_OFFSET).
(a) All 20 episodes, motion proxy (definitions of score_t3_egotac.py): moving frame = some visible object faster than
    5 cm/s; rest frame = every visible object slower than 1 cm/s. Frame contact = some hand in contact. Reported:
    precision / recall / accuracy of frame contact for moving (positive) vs rest frames, pooled and per episode; the
    detection rate per side; grasp classes of hands in contact during moving frames.
(b) The 8 C1 holds (score_c1_mano.py: public episodes 18, 24, 39; our references; thin objects; >= 15 frames) and
    the C1 far-hands check, so Hands23 and HACO are compared on the same hands:
    - hand matching as C1: the detection box holding the most of our 21 image landmarks (>= 11) when our hand is
      measured, else the best detection of that side;
    - per hold, on sampled frames: the holding hand's detection rate, share in contact, grasp class counts;
    - far hands: hands that our perception puts > 10 cm from every perceived object; share labelled in contact
      (HACO zero-shot: 0.74, run 20261204-gcpP1mano2-717e879).
Usage: python score_t3_hands23.py --hands23 result.json --t3 PUBLIC_ROOT --inputs IN.json --meshes MESH_ROOT
       --out OUT.json"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / 'research' / 'approaches-2026-10-25' / 'approach3-scripts'))
from score_t3_egotac import running_median  # noqa: E402
from score_c1_mano import Scan, apply, THIN  # noqa: E402

A_OFFSET = 1


def prf(pred, ref):
    tp, fp, fn = int((pred & ref).sum()), int((pred & ~ref).sum()), int((~pred & ref).sum())
    p = tp / (tp + fp) if tp + fp else float('nan')
    r = tp / (tp + fn) if tp + fn else float('nan')
    return {'n': int(len(ref)), 'ref_pos': int(ref.sum()), 'precision': round(p, 3), 'recall': round(r, 3),
            'accuracy': round(float((pred == ref).mean()), 3) if len(ref) else None}


def load_h23(path):
    """{(ep, colour frame): [detections]}"""
    out = {}
    for im in json.load(open(path))['images']:
        m = re.match(r'ep(\d+)_a_f(\d+)\.jpg', Path(im['file_name']).name)
        if m:
            out[int(m[1]), int(m[2])] = im['predictions']
    return out


def best_per_side(preds):
    best = {}
    for p in preds:
        s = 0 if p['hand_side'] == 'left_hand' else 1
        if s not in best or float(p['hand_pred_score']) > float(best[s]['hand_pred_score']):
            best[s] = p
    return best


def motion(parquet):
    t = pq.read_table(parquet, columns=['observation.objects', 'timestamp'])
    objs = t.column('observation.objects').to_pylist()
    ts = np.asarray(t.column('timestamp').to_pylist(), float)
    T, n = len(objs), len(objs[0])
    X = np.full((T, n, 3), np.nan)
    for k, row in enumerate(objs):
        for j, o in enumerate(row):
            if o['visible']:
                X[k, j] = o['pose'][:3]
    sp = np.full((T, n), np.nan)
    sp[1:-1] = np.linalg.norm(X[2:] - X[:-2], axis=2) / (ts[2:] - ts[:-2])[:, None]
    sp = np.stack([running_median(sp[:, j]) for j in range(n)], 1)
    moving = np.nanmax(np.nan_to_num(sp, nan=-1), axis=1) > 0.05
    rest = np.all(np.nan_to_num(sp, nan=0) < 0.01, axis=1) & np.isfinite(sp).any(1)
    return moving, rest


def part_a(h23, t3):
    eps, pool_p, pool_m, det, grasp = {}, [], [], [], {}
    have = {e for e, _ in h23}
    for f in sorted((Path(t3) / 'data' / 'chunk-000').glob('episode_*.parquet')):
        ep = int(f.stem.split('_')[1])
        if ep not in have:
            continue
        moving, rest = motion(f)
        P, M = [], []
        for (e, j), preds in h23.items():
            k = j - A_OFFSET
            if e != ep or k < 0 or k >= len(moving):
                continue
            best = best_per_side(preds)
            det.append([s in best for s in (0, 1)])
            if not (moving[k] or rest[k]):
                continue
            c = any(p['contact_state'] == 'object_contact' for p in best.values())
            P.append(c)
            M.append(bool(moving[k]))
            if moving[k]:
                for p in best.values():
                    if p['contact_state'] == 'object_contact':
                        grasp[p['grasp']] = grasp.get(p['grasp'], 0) + 1
        P, M = np.array(P, bool), np.array(M, bool)
        eps[f'ep{ep}'] = prf(P, M)
        pool_p.append(P)
        pool_m.append(M)
    det = np.array(det, bool)
    return {'episodes': eps, 'pooled': prf(np.concatenate(pool_p), np.concatenate(pool_m)),
            'detection_rate_left_right': [round(float(det[:, 0].mean()), 3), round(float(det[:, 1].mean()), 3)],
            'sampled_frames': int(len(det)),
            'grasp_classes_in_contact_moving': dict(sorted(grasp.items(), key=lambda x: -x[1]))}


def part_b(h23, spec, mesh_root):
    from common import load_ref, hold_list  # approach-3 loaders (our references only)
    scans, holds_out = {}, []
    far = {'hands': 0, 'detected': 0, 'contact': 0}
    for ep_s, sp in sorted(spec.items(), key=lambda x: int(x[0])):
        ep = int(ep_s)
        H = np.load(sp['hands'])
        Pz = np.load(sp['poses'])
        W_C = Pz['world_T_cam'].astype(float)
        off = int(H['a_offset'])
        d = load_ref(sp['ref'])
        names = d['names']
        for n in names:
            if n not in scans:
                p = Path(mesh_root) / n / f'{n}.glb'
                scans[n] = Scan(p if p.exists() else Path(mesh_root) / n / f'{n}_visual.glb')
        Tn = min(len(W_C), int(H['T']))
        PW = {n: np.stack([W_C[k] @ Pz[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}

        def match(k, side):
            preds = h23.get((ep, k + off))
            if preds is None:
                return 'not sampled'
            s = 'right' if side == 'r' else 'left'
            if H[f'measured_{s}'][k]:
                uv = H[f'uv_a_{s}'][k]
                best, bn = None, 10
                for p in preds:
                    b = [float(x) for x in p['hand_bbox']]
                    inside = int(((uv[:, 0] >= b[0]) & (uv[:, 0] <= b[2]) & (uv[:, 1] >= b[1]) & (uv[:, 1] <= b[3])).sum())
                    if inside > bn or (inside == bn and best is not None
                                       and float(p['hand_pred_score']) > float(best['hand_pred_score'])):
                        best, bn = p, inside
                return best
            return best_per_side(preds).get(1 if side == 'r' else 0)

        holds = [h for h in hold_list(sp['ref']) if h['end'] - h['start'] >= 15 and h['object'] in THIN]
        for h in holds:
            rec = {'episode': ep, 'hand': h['hand'], 'object': h['object'], 'frames': [h['start'], h['end']],
                   'sampled': 0, 'detected': 0, 'contact': 0, 'grasp': {}}
            for k in range(h['start'], min(h['end'], Tn)):
                p = match(k, h['hand'][0])   # references name the hand 'left' / 'right'
                if isinstance(p, str):
                    continue
                rec['sampled'] += 1
                if p is None:
                    continue
                rec['detected'] += 1
                rec['contact'] += int(p['contact_state'] == 'object_contact')
                rec['grasp'][p['grasp']] = rec['grasp'].get(p['grasp'], 0) + 1
            rec['contact_share_of_sampled'] = round(rec['contact'] / rec['sampled'], 3) if rec['sampled'] else None
            holds_out.append(rec)
        for k in range(Tn):
            for side in 'lr':
                sn = 'right' if side == 'r' else 'left'
                if not H[f'measured_{sn}'][k]:
                    continue
                J = H[f'joints_{sn}'][k].astype(float)
                if min(scans[n].dist(apply(np.linalg.inv(PW[n][k]), J))[0].min() for n in names) <= 0.10:
                    continue
                p = match(k, side)
                if isinstance(p, str):
                    continue
                far['hands'] += 1
                if p is not None:
                    far['detected'] += 1
                    far['contact'] += int(p['contact_state'] == 'object_contact')
    shares = [r['contact_share_of_sampled'] for r in holds_out if r['contact_share_of_sampled'] is not None]
    return {'holds': holds_out, 'median_hold_contact_share': round(float(np.median(shares)), 3) if shares else None,
            'far_hands': far,
            'far_hands_contact_rate': round(far['contact'] / far['hands'], 3) if far['hands'] else None,
            'far_hands_contact_rate_detected': round(far['contact'] / far['detected'], 3) if far['detected'] else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hands23', required=True)
    ap.add_argument('--t3', required=True)
    ap.add_argument('--inputs', required=True)
    ap.add_argument('--meshes', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    h23 = load_h23(a.hands23)
    out = {'definitions': __doc__.split('Usage:')[0], 'images': len(h23),
           'a_motion_proxy': part_a(h23, a.t3), 'b_c1_holds': part_b(h23, json.load(open(a.inputs)), a.meshes)}
    json.dump(out, open(a.out, 'w'), indent=1)
    s = {k: v for k, v in out['a_motion_proxy'].items() if k != 'episodes'}
    print(json.dumps(s, indent=1))
    b = out['b_c1_holds']
    for r in b['holds']:
        print(r['episode'], r['hand'], r['object'], r['frames'], r['sampled'], r['detected'], r['contact'], r['grasp'])
    print('median hold contact share', b['median_hold_contact_share'], 'far', b['far_hands'],
          b['far_hands_contact_rate'], b['far_hands_contact_rate_detected'])


if __name__ == '__main__':
    main()
