"""POST-HOC diagnostic (written 2026-12-04 after the H-gate test verdict; it changes no verdict). CPU only.

score_gate.py found gate10 on the surface (0.84 within 10 mm of mocap) and better than MediaPipe on the physics, but it
lost the thumb (median thumb share 0.51 vs MediaPipe 0.83), and prox10 (no HACO labels) did as well. Two questions:

Q1, what limits placement (the literature review's H1): the hand's pose, or HACO's choice of vertices?
  Per matched hold frame with n >= 1 HACO contact vertices, on the same placed and fitted hand as score_gate.py:
  - HACO: share of its n vertices within 10 mm of the mocap-posed scan;
  - ORACLE: the n vertices of the same hand nearest the mocap surface, share within 10 mm (a ceiling for any vertex
    classifier on this hand pose).
  Reading: oracle >> HACO -> the vertex choice limits; oracle about equal to HACO and well below 1 -> the pose limits.
Q2, why does gating lose the thumb?
  Per matched hold frame: the distance of the nearest thumb-region vertex (C1's region: Thumb_2 / Thumb_3) to our
  perceived surface after the fit (what the gate sees) and to the mocap surface. Medians per hold, split by whether the
  MediaPipe reference has a thumb contact slot on the held object in that frame.
  Also the distance of the hand's nearest vertex of any kind (does the hand reach the surface at all).
Mocap is read only here, after inference. Holds with a registration residual > 20 mm are left out of every
mocap-based number (episode 24's three holds).
Placement, hand match and fit are copied from score_gate.py (which is pre-registered and not edited).
Usage: python diag_gate_posthoc.py --box DIR --test TEST.json --dev DEV.json --gt T3_PUBLIC --meshes MESH_ROOT --out OUT.json"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score_c1_mano import MP_THUMB_SLOTS, Scan, T_of, apply, kabsch, mano_regions  # noqa: E402


def episode(ep, spec, box, aux, gt_root, mesh_root, scans):
    from common import hold_list, load_ref
    thumb, _ = mano_regions(aux)
    Z = np.load(box / f'ep{ep}.npz')
    H = np.load(spec['hands'])
    P = np.load(spec['poses'])
    W_C = P['world_T_cam'].astype(float)
    T_ra = H['T_rect_a'].astype(float)
    Ka, Da = H['Ka'].astype(float), H['Da'].astype(float)
    f = 0.5 * (Ka[0, 0] + Ka[1, 1])
    off = int(H['a_offset'])
    d = load_ref(spec['ref'])
    names = d['names']
    for n in names:
        if n not in scans:
            sp_ = Path(mesh_root) / n / f'{n}.glb'
            scans[n] = Scan(sp_ if sp_.exists() else Path(mesh_root) / n / f'{n}_visual.glb')
    rows = pq.read_table(Path(gt_root) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                         columns=['observation.objects']).column('observation.objects').to_pylist()
    GT = {n: np.stack([T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows]) for n in names}
    Tn = min(len(W_C), len(rows), int(H['T']))
    PW = {n: np.stack([W_C[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}
    sp = np.stack([np.r_[np.inf, np.linalg.norm(np.diff(GT[n][:Tn, :3, 3], axis=0), axis=1) * 20.25] for n in names], 1)
    rest = [k for k in range(1, Tn) if (sp[k] < 0.01).all()][:10] or [0]
    G = kabsch(np.concatenate([apply(PW[n][k], scans[n].few) for k in rest for n in names]),
               np.concatenate([apply(GT[n][k], scans[n].few) for k in rest for n in names]))
    reg = {n: np.array([np.linalg.norm(apply(G @ PW[n][k], scans[n].few) - apply(GT[n][k], scans[n].few), axis=1).mean()
                        for k in range(Tn)]) for n in names}
    by_frame = {}
    for i, j in enumerate(Z['frame']):
        by_frame.setdefault(int(j), []).append(i)
    mask = Z['haco_mask'].astype(bool)

    def match(k, side):
        cand = by_frame.get(k + off, [])
        if not cand:
            return None
        s = 'right' if side == 'r' else 'left'
        if H[f'measured_{s}'][k]:
            uv = H[f'uv_a_{s}'][k]
            best, bn = None, 10
            for i in cand:
                b = Z['box'][i]
                inside = int(((uv[:, 0] >= b[0]) & (uv[:, 0] <= b[2]) & (uv[:, 1] >= b[1]) & (uv[:, 1] <= b[3])).sum())
                if inside > bn or (inside == bn and best is not None and Z['conf'][i] > Z['conf'][best]):
                    best, bn = i, inside
            return best
        same = [i for i in cand if Z['side'][i] == (1 if side == 'r' else 0)]
        return max(same, key=lambda i: Z['conf'][i]) if same else None

    def place_B(i, k, side):
        s, tx, ty = (float(x) for x in Z['pred_cam'][i])
        tz = 2 * f / (float(Z['crop_size'][i]) * s + 1e-9)
        xn, yn = cv2.undistortPoints(Z['crop_center'][i].reshape(1, 1, 2).astype(np.float64), Ka, Da).reshape(2)
        V, J = Z['verts'][i].astype(float), Z['joints'][i].astype(float)
        sn = 'right' if side == 'r' else 'left'
        if H[f'measured_{sn}'][k] and H[f'depth_ok_{sn}'][k]:
            Ja = apply(np.linalg.inv(W_C[k] @ T_ra), H[f'joints_{sn}'][k].astype(float))
            return V + np.median(Ja - J, axis=0)
        return V + np.array([tx + xn * tz, ty + yn * tz, tz])

    out = []
    for ph in hold_list(spec['ref']):
        if ph['end'] - ph['start'] < 15:
            continue
        side, obj, a0, a1 = ph['hand'][0], ph['object'], ph['start'], ph['end']
        on = d[f'pid_{ph["hand"]}'][a0:a1] == names.index(obj) + 1
        r = {'episode': ep, 'hand': side, 'object': obj, 'frames': [int(a0), int(a1)],
             'registration_residual_mm': round(float(1000 * np.median(reg[obj][a0:min(a1, Tn)])), 1),
             'haco': [0, 0], 'oracle': [0, 0], 'thumb_our_mm': [], 'thumb_gt_mm': [], 'hand_gt_mm': [], 'mp_thumb': []}
        for k in range(a0, min(a1, Tn)):
            i = match(k, side)
            if i is None:
                continue
            to_obj = np.linalg.inv(PW[obj][k]) @ W_C[k] @ T_ra
            to_gt = np.linalg.inv(GT[obj][k]) @ G @ W_C[k] @ T_ra
            Vo = apply(to_obj, place_B(i, k, side))
            m = mask[i]
            delta = np.zeros(3)
            if m.any():
                for _ in range(10):
                    _, q = scans[obj].dist(Vo[m] + delta)
                    delta += (q - (Vo[m] + delta)).mean(0)
                    nd = np.linalg.norm(delta)
                    if nd > 0.03:
                        delta *= 0.03 / nd
            X = Vo + delta
            dour = scans[obj].dist(X)[0]
            dgt = scans[obj].dist(apply(to_gt @ np.linalg.inv(to_obj), X))[0]
            n = int(m.sum())
            if n:
                r['haco'][0] += int((dgt[m] <= 0.010).sum())
                r['haco'][1] += n
                r['oracle'][0] += int((np.sort(dgt)[:n] <= 0.010).sum())
                r['oracle'][1] += n
            r['thumb_our_mm'].append(1000 * float(dour[thumb].min()))
            r['thumb_gt_mm'].append(1000 * float(dgt[thumb].min()))
            r['hand_gt_mm'].append(1000 * float(dgt.min()))
            r['mp_thumb'].append(bool(on[k - a0, MP_THUMB_SLOTS].any()))
        out.append(r)
    return out


def summary(holds):
    ok = [h for h in holds if h['registration_residual_mm'] <= 20]
    s = {'holds_registered': len(ok)}
    for key in ('haco', 'oracle'):
        a, b = sum(h[key][0] for h in ok), sum(h[key][1] for h in ok)
        s[f'{key}_within10'] = round(a / b, 3) if b else None
    to = np.concatenate([h['thumb_our_mm'] for h in ok]) if ok else np.zeros(0)
    tg = np.concatenate([h['thumb_gt_mm'] for h in ok]) if ok else np.zeros(0)
    hg = np.concatenate([h['hand_gt_mm'] for h in ok]) if ok else np.zeros(0)
    mt = np.concatenate([h['mp_thumb'] for h in ok]).astype(bool) if ok else np.zeros(0, bool)
    q = lambda x: [round(float(v), 1) for v in np.percentile(x, [25, 50, 75])] if len(x) else None  # noqa: E731
    s.update({'frames': int(len(to)),
              'thumb_to_our_surface_mm_p25_50_75': q(to), 'thumb_to_mocap_surface_mm_p25_50_75': q(tg),
              'thumb_to_mocap_when_MP_thumb_contact': q(tg[mt]), 'thumb_to_mocap_when_MP_no_thumb': q(tg[~mt]),
              'hand_to_mocap_surface_mm_p25_50_75': q(hg),
              'share_thumb_within10_our': round(float((to <= 10).mean()), 3) if len(to) else None,
              'share_thumb_within10_mocap': round(float((tg <= 10).mean()), 3) if len(tg) else None,
              'share_thumb_within20_mocap': round(float((tg <= 20).mean()), 3) if len(tg) else None})
    return s


def main():
    ap = argparse.ArgumentParser()
    for k in ('box', 'test', 'dev', 'gt', 'meshes', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
    box = Path(a.box)
    aux = np.load(box / 'mano_aux.npz')
    scans, out = {}, {'definitions': __doc__.split('Usage:')[0]}
    for split in ('test', 'dev'):
        holds = []
        for ep, sp in sorted(json.load(open(getattr(a, split))).items(), key=lambda x: int(x[0])):
            holds += episode(int(ep), sp, box, aux, a.gt, a.meshes, scans)
            print(split, ep, flush=True)
        out[split] = {'summary': summary(holds), 'holds': [
            {**{k: v for k, v in h.items() if k not in ('thumb_our_mm', 'thumb_gt_mm', 'hand_gt_mm', 'mp_thumb')},
             **summary([h])} for h in holds]}
        print(split, json.dumps(out[split]['summary'], indent=1), flush=True)
    json.dump(out, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
