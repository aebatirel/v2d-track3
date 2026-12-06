"""Zero-shot hand-object contact of EgoTac and Hands23 on the Track 2 exo video vs the SOMA-X hand surface (10 mm).
Descriptive (fixed 2026-12-03 before results; no pass/fail threshold). CPU only.

Reference per frame and hand: SOMA-X contact = any hand vertex within 10 mm of the object scan (visible frames only),
from soma_t2_contact.py. Foot-task episodes 13 and 29 are kept: the reference handles them.
EgoTac (h4, exo video is out of its egocentric domain): contact_prob (T, 1556) = 2 x 778 MANO vertices; the first
778 are assumed to be the left hand [I, from the repo's visualiser]; the swapped order is scored too, as a check.
  frame contact = max vertex probability > 0.5; also AUROC of that max probability; total force per hand.
Hands23 (every 3rd frame): per hand side, the highest-scoring detection; contact = contact_state == 'object_contact'.
  A hand side with no detection counts as no contact (and the detection rate is reported).
Usage: python score_t2_vision.py --soma DIR --egotac DIR --hands23 result.json --out OUT.json"""
import argparse
import json
import re
from pathlib import Path

import numpy as np


def prf(pred, ref):
    tp, fp, fn = int((pred & ref).sum()), int((pred & ~ref).sum()), int((~pred & ref).sum())
    p = tp / (tp + fp) if tp + fp else float('nan')
    r = tp / (tp + fn) if tp + fn else float('nan')
    f = 2 * p * r / (p + r) if p + r else float('nan')
    return {'n': int(len(ref)), 'ref_pos': int(ref.sum()), 'precision': round(p, 3), 'recall': round(r, 3),
            'f1': round(f, 3), 'accuracy': round(float((pred == ref).mean()), 3) if len(ref) else None}


def auroc(score, ref):
    pos, neg = score[ref], score[~ref]
    if not len(pos) or not len(neg):
        return None
    order = np.argsort(np.concatenate([pos, neg]), kind='mergesort')
    ranks = np.empty(len(order))
    ranks[order] = np.arange(1, len(order) + 1)
    return round(float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--soma', required=True)
    ap.add_argument('--egotac')
    ap.add_argument('--hands23')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    ref, egot, h23 = {}, {'as_is': [], 'swapped': []}, []
    hands = None
    if a.hands23 and Path(a.hands23).exists():
        hands = {}
        for im in json.load(open(a.hands23))['images']:
            m = re.match(r'episode_(\d+)_f(\d+)\.jpg', Path(im['file_name']).name)
            if not m:
                continue
            best = {}
            for p in im['predictions']:
                s = 0 if p['hand_side'] == 'left_hand' else 1
                if s not in best or float(p['hand_pred_score']) > float(best[s]['hand_pred_score']):
                    best[s] = p
            hands[int(m[1]), int(m[2])] = best
    per_ep = {}
    for f in sorted(Path(a.soma).glob('t2_ep*.npz'), key=lambda p: int(p.stem[5:])):
        ep = int(f.stem[5:])
        z = np.load(f)
        D, vis, side = z['dist'].astype(np.float32), z['visible'], z['hand_side']
        R = np.stack([np.nan_to_num(np.abs(D[:, side == s]), nan=np.inf).min(1) <= 0.010 for s in (0, 1)], 1)  # (T, 2)
        ref[ep] = (R, vis)
        rec = {}
        if a.egotac and (Path(a.egotac) / f'ep{ep}.npz').exists():
            e = np.load(Path(a.egotac) / f'ep{ep}.npz')
            cp, fo = e['contact_prob'], e['force']
            T = min(len(cp), len(R))
            mx = np.stack([cp[:T, :778].max(1), cp[:T, 778:].max(1)], 1)
            ft = np.stack([fo[:T, :778].sum(1), fo[:T, 778:].sum(1)], 1)
            v = vis[:T]
            egot['as_is'].append((mx[v], R[:T][v]))
            egot['swapped'].append((mx[v][:, ::-1], R[:T][v]))
            rec['egotac_frames'] = [int(len(cp)), int(len(R))]
            rec['egotac_force_sum_p50_contact_vs_not'] = [
                round(float(np.median(ft[v][R[:T][v]])), 2) if R[:T][v].any() else None,
                round(float(np.median(ft[v][~R[:T][v]])), 2) if (~R[:T][v]).any() else None]
        if hands is not None:
            for (e2, fr), best in hands.items():
                if e2 != ep or fr >= len(R) or not vis[fr]:
                    continue
                for s in (0, 1):
                    p = best.get(s)
                    h23.append((p is not None, p is not None and p['contact_state'] == 'object_contact',
                                p['grasp'] if p is not None else None, bool(R[fr, s]), ep))
        per_ep[f'ep{ep}'] = rec
    out = {'definitions': __doc__.split('Usage:')[0], 'episodes': per_ep}
    for k, rows in egot.items():
        if rows:
            mx = np.concatenate([r[0] for r in rows]).reshape(-1)
            rf = np.concatenate([r[1] for r in rows]).reshape(-1)
            out[f'egotac_{k}'] = dict(prf(mx > 0.5, rf), auroc=auroc(mx, rf))
    if h23:
        det = np.array([r[0] for r in h23])
        pred = np.array([r[1] for r in h23])
        rf = np.array([r[3] for r in h23])
        out['hands23'] = dict(prf(pred, rf), detection_rate=round(float(det.mean()), 3),
                              detected_only=prf(pred[det], rf[det]))
        gr = {}
        for d, p, g, r, _ in h23:
            if d and r:
                gr[g] = gr.get(g, 0) + 1
        out['hands23_grasp_classes_in_reference_contact'] = dict(sorted(gr.items(), key=lambda x: -x[1]))
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ('definitions', 'episodes')}, indent=1))


if __name__ == '__main__':
    main()
