"""POST-HOC check (written 2026-12-04 after the Hands23 Track 2 score; it changes no pre-registered result).

score_t2_vision.py reports Hands23 precision / recall / F1 against the SOMA-X 10 mm reference. About half of the
visible hand-frames are in reference contact, so a constant "always contact" predictor already reaches F1 about
0.67. This script puts the Hands23 numbers next to such baselines:
- always contact; a per-episode coin with the episode's own base rate (expected values, no sampling);
- Cohen's kappa (agreement beyond chance);
- the hand sides swapped (Hands23 left vs reference right), as a check of the side mapping;
- hand-agnostic: per frame, "any hand in contact" in both;
- per-episode F1 and kappa (episodes with >= 50 scored hand-frames; the kappa summary leaves out episodes whose
  reference is constant, where kappa is 0 by construction).
Rows are built exactly as in score_t2_vision.py (every 3rd frame, visible frames, best detection per side; a side with
no detection counts as no contact).
Usage: python diag_t2_hands23_baselines.py --soma DIR --hands23 result.json --out OUT.json"""
import argparse
import json
import re
from pathlib import Path

import numpy as np


def stats(pred, ref):
    pred, ref = np.asarray(pred, bool), np.asarray(ref, bool)
    n = len(ref)
    tp, fp, fn = int((pred & ref).sum()), int((pred & ~ref).sum()), int((~pred & ref).sum())
    p = tp / (tp + fp) if tp + fp else float('nan')
    r = tp / (tp + fn) if tp + fn else float('nan')
    f = 2 * p * r / (p + r) if p + r else float('nan')
    po = float((pred == ref).mean())
    pe = float(pred.mean() * ref.mean() + (1 - pred.mean()) * (1 - ref.mean()))
    k = (po - pe) / (1 - pe) if pe < 1 else float('nan')
    return {'n': n, 'ref_pos_rate': round(float(ref.mean()), 3), 'pred_pos_rate': round(float(pred.mean()), 3),
            'precision': round(p, 3), 'recall': round(r, 3), 'f1': round(f, 3), 'accuracy': round(po, 3),
            'kappa': round(k, 3)}


def main():
    ap = argparse.ArgumentParser()
    for k in ('soma', 'hands23', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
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
    rows = []   # (ep, frame, side, pred, ref, ref_other_side)
    for f in sorted(Path(a.soma).glob('t2_ep*.npz'), key=lambda p: int(p.stem[5:])):
        ep = int(f.stem[5:])
        z = np.load(f)
        D, vis, side = z['dist'].astype(np.float32), z['visible'], z['hand_side']
        R = np.stack([np.nan_to_num(np.abs(D[:, side == s]), nan=np.inf).min(1) <= 0.010 for s in (0, 1)], 1)
        for (e2, fr), best in sorted(hands.items()):
            if e2 != ep or fr >= len(R) or not vis[fr]:
                continue
            for s in (0, 1):
                p = best.get(s)
                rows.append((ep, fr, s, p is not None and p['contact_state'] == 'object_contact', bool(R[fr, s]),
                             bool(R[fr, 1 - s])))
    ep_ = np.array([r[0] for r in rows])
    fr_ = np.array([r[1] for r in rows])
    pred = np.array([r[3] for r in rows])
    ref = np.array([r[4] for r in rows])
    ref_sw = np.array([r[5] for r in rows])
    out = {'definitions': __doc__.split('Usage:')[0], 'hands23': stats(pred, ref),
           'always_contact': stats(np.ones_like(ref), ref)}
    # per-episode coin at the episode's own base rate: expected precision = base rate, recall = base rate, kappa = 0
    exp_tp = sum(ref[ep_ == e].mean() * ref[ep_ == e].sum() for e in np.unique(ep_))
    out['episode_base_rate_coin_expected'] = {'precision_recall_f1': round(float(exp_tp / ref.sum()), 3), 'kappa': 0.0}
    out['hands23_sides_swapped'] = stats(pred, ref_sw)
    key = ep_ * 100000 + fr_
    uk = np.unique(key)
    any_pred = np.array([pred[key == k].any() for k in uk])
    any_ref = np.array([ref[key == k].any() for k in uk])
    out['hand_agnostic_any_hand'] = {'hands23': stats(any_pred, any_ref),
                                     'always_contact': stats(np.ones_like(any_ref), any_ref)}
    per = {}
    for e in np.unique(ep_):
        m = ep_ == e
        if m.sum() >= 50:
            s = stats(pred[m], ref[m])
            per[f'ep{e}'] = {k: s[k] for k in ('n', 'ref_pos_rate', 'pred_pos_rate', 'f1', 'kappa')}
    out['per_episode'] = per
    # kappa is 0 by construction where the reference has no contact at all (foot-task episode 29): left out here
    ks = [v['kappa'] for v in per.values() if 0 < v['ref_pos_rate'] < 1]
    fs = [v['f1'] for v in per.values() if v['f1'] == v['f1']]
    out['per_episode_summary'] = {'episodes': len(per), 'episodes_in_kappa': len(ks), 'kappa_median': round(float(np.median(ks)), 3),
                                  'kappa_min_max': [min(ks), max(ks)], 'f1_median': round(float(np.median(fs)), 3),
                                  'f1_min_max': [min(fs), max(fs)]}
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ('definitions', 'per_episode')}, indent=1))


if __name__ == '__main__':
    main()
