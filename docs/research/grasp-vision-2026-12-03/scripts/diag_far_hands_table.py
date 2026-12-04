"""POST-HOC diagnostic (written 2026-12-04 after the C1 and Hands23 results; it changes no pre-registered verdict).

Question: the far-hands check (score_c1_mano.py, score_t3_hands23.py) counts hands that our perception puts more
than 10 cm from every TRACKED object. HACO marks 74 % and Hands23 72 % of them as in contact. Hands23's
"object_contact" includes furniture, and the table is not tracked, so part of these may be true table contact, not
false contact.

Method (public episodes of inputs.json; mocap read here only, after inference):
- The registration G from our perceived world to the mocap world is the one in score_c1_mano.py: Kabsch on scan
  samples over the first 10 frames where every object rests.
- Table height: per object, the lowest point of its scan under the mocap pose in those rest frames; the median over
  objects (mocap z is up).
- For each far hand (as in the C1 check), the height above the table is the lowest of our 21 joints after G.
  Reported in bins: < 3 cm, 3-10 cm, >= 10 cm. Joint centres sit about 1-2 cm inside the skin, so a hand resting on
  the table falls in the first bin.
- In each bin: HACO's contact rate (any vertex) and Hands23's object_contact rate; hand matching as in the two
  scorers.
Episode 24 is reported separately: its object tracking is off by 15-18 cm.
Usage: python diag_far_hands_table.py --box WILOR_HACO_DIR --hands23 t3_result.json --inputs IN.json --gt T3_PUBLIC
       --meshes MESH_ROOT --out OUT.json"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / 'research' / 'approaches-2026-10-25' / 'approach3-scripts'))
from score_c1_mano import Scan, apply, kabsch, T_of  # noqa: E402
from score_t3_hands23 import load_h23  # noqa: E402

BINS = [(-np.inf, 0.03, '<3cm'), (0.03, 0.10, '3-10cm'), (0.10, np.inf, '>=10cm')]


def match_uv(uv, boxes, scores):
    best, bn = None, 10
    for i, b in enumerate(boxes):
        inside = int(((uv[:, 0] >= b[0]) & (uv[:, 0] <= b[2]) & (uv[:, 1] >= b[1]) & (uv[:, 1] <= b[3])).sum())
        if inside > bn or (inside == bn and best is not None and scores[i] > scores[best]):
            best, bn = i, inside
    return best


def main():
    from common import load_ref
    ap = argparse.ArgumentParser()
    for k in ('box', 'hands23', 'inputs', 'gt', 'meshes', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
    spec = json.load(open(a.inputs))
    h23 = load_h23(a.hands23)
    scans, out = {}, {'definitions': __doc__.split('Usage:')[0], 'episodes': {}}
    for ep_s, sp in sorted(spec.items(), key=lambda x: int(x[0])):
        ep = int(ep_s)
        H, P = np.load(sp['hands']), np.load(sp['poses'])
        Z = np.load(Path(a.box) / f'ep{ep}.npz')
        W_C = P['world_T_cam'].astype(float)
        off = int(H['a_offset'])
        names = load_ref(sp['ref'])['names']
        for n in names:
            if n not in scans:
                p = Path(a.meshes) / n / f'{n}.glb'
                scans[n] = Scan(p if p.exists() else Path(a.meshes) / n / f'{n}_visual.glb')
        rows = pq.read_table(Path(a.gt) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                             columns=['observation.objects']).column('observation.objects').to_pylist()
        GT = {n: np.stack([T_of(np.array([o for o in r if o['name'] == n][0]['pose'], float)) for r in rows]) for n in names}
        Tn = min(len(W_C), len(rows), int(H['T']))
        PW = {n: np.stack([W_C[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(Tn)]) for n in names}
        spd = np.stack([np.r_[np.inf, np.linalg.norm(np.diff(GT[n][:Tn, :3, 3], axis=0), axis=1) * 20.25] for n in names], 1)
        rest = [k for k in range(1, Tn) if (spd[k] < 0.01).all()][:10] or [0]
        G = kabsch(np.concatenate([apply(PW[n][k], scans[n].few) for k in rest for n in names]),
                   np.concatenate([apply(GT[n][k], scans[n].few) for k in rest for n in names]))
        z_table = float(np.median([min(apply(GT[n][k], scans[n].P)[:, 2].min() for k in rest) for n in names]))
        by_frame = {}
        for i, j in enumerate(Z['frame']):
            by_frame.setdefault(int(j), []).append(i)
        haco_any = Z['haco_mask'].astype(bool).any(1)
        res = {b[2]: {'haco': [0, 0], 'hands23': [0, 0]} for b in BINS}
        for k in range(Tn):
            for sn in ('left', 'right'):
                if not H[f'measured_{sn}'][k]:
                    continue
                J = H[f'joints_{sn}'][k].astype(float)
                if min(scans[n].dist(apply(np.linalg.inv(PW[n][k]), J))[0].min() for n in names) <= 0.10:
                    continue
                h = float(apply(G, J)[:, 2].min() - z_table)
                b = next(x[2] for x in BINS if x[0] <= h < x[1])
                uv = H[f'uv_a_{sn}'][k]
                cand = by_frame.get(k + off, [])
                i = match_uv(uv, [Z['box'][c] for c in cand], [Z['conf'][c] for c in cand]) if cand else None
                if i is not None:
                    res[b]['haco'][0] += 1
                    res[b]['haco'][1] += int(haco_any[cand[i]])
                preds = h23.get((ep, k + off))
                if preds is not None:
                    j = match_uv(uv, [[float(x) for x in p['hand_bbox']] for p in preds],
                                 [float(p['hand_pred_score']) for p in preds])
                    if j is not None:
                        res[b]['hands23'][0] += 1
                        res[b]['hands23'][1] += int(preds[j]['contact_state'] == 'object_contact')
        out['episodes'][f'ep{ep}'] = {'z_table_m': round(z_table, 3), 'rest_frames': rest, **{
            b: {m: {'hands': v[0], 'contact': v[1], 'rate': round(v[1] / v[0], 3) if v[0] else None}
                for m, v in r.items()} for b, r in res.items()}}
        print(ep, json.dumps(out['episodes'][f'ep{ep}']), flush=True)
    pooled = {}
    for b in [x[2] for x in BINS]:
        for m in ('haco', 'hands23'):
            for tag, eps in (('no24', [e for e in out['episodes'] if e != 'ep24']), ('all', list(out['episodes']))):
                n = sum(out['episodes'][e][b][m]['hands'] for e in eps)
                c = sum(out['episodes'][e][b][m]['contact'] for e in eps)
                pooled[f'{b} {m} {tag}'] = {'hands': n, 'contact': c, 'rate': round(c / n, 3) if n else None}
    out['pooled'] = pooled
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(pooled, indent=1))


if __name__ == '__main__':
    main()
