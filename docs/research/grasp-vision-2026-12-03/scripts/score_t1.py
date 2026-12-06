"""Score hypothesis T1 (README §6) from the box output of soma_t2_contact.py. CPU only; reads Track 2 data (a public
training dataset; its object poses are that dataset's labels, not Track 3 ground truth).

Definitions, fixed on 2026-12-03 before any SOMA-X result was seen:
- Region of a hand vertex = its dominant public skinning joint:
    thumb = Thumb2, Thumb3, ThumbEnd; fingers = Index/Middle/Ring/Pinky 2, 3, 4, End; palm = Hand, Thumb1, the four
    finger metacarpals (*1).
- Region contact in a frame: min |distance| over the region's vertices <= 10 mm (20 mm reported too).
- Object speed: visible positions, 30 fps, central difference, then a 5-frame running median.
- Carry frame: object visible and speed > 0.05 m/s.
- Hold: a run of carry frames (gaps <= 5 frames bridged) lasting >= 15 frames (0.5 s). Holding hand: finger or palm
  contact in >= 50 % of the hold's frames. Thumb touches in a hold: a holding hand has thumb contact in >= 50 % of the
  hold's frames.
- Lifted hold: the object's height above the episode's ground plane exceeds its height in the first visible frame by
  >= 5 cm in >= 50 % of the hold's frames.
- Foot-task episodes (13 snack box pushed by foot, 29 luggage pushed by foot) are excluded from the primary numbers
  and reported separately.
- Alignment sanity check: if the median over carry frames of the closest hand's min distance exceeds 30 mm, the
  frames are probably misaligned and T1 is reported as INVALID, not as passed or failed.
T1 falsified if: pooled finger/palm contact share over carry frames < 0.50 (finger use falsified), or thumb touches in
>= 80 % of lifted holds (thumb doubt falsified).
Usage: python score_t1.py --soma DIR --t2 TIER1_ROOT --out OUT.json"""
import argparse
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

FOOT_EPISODES = {13, 29}


def groups(names, hand_joint):
    g = np.full(len(hand_joint), 'palm', object)
    for i, j in enumerate(hand_joint):
        n = names[j]
        k = n.replace('LeftHand', '').replace('RightHand', '')
        if k.startswith('Thumb') and k != 'Thumb1':
            g[i] = 'thumb'
        elif k[:-1] in ('Index', 'Middle', 'Ring', 'Pinky') and k[-1] in '234' or k.endswith('End'):
            g[i] = 'fingers'
    return g


def runs(mask, bridge=5, min_len=15):
    m = mask.copy()
    idx = np.nonzero(m)[0]
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= bridge + 1:
            m[a:b] = True
    out, s = [], None
    for i, v in enumerate(np.append(m, False)):
        if v and s is None:
            s = i
        elif not v and s is not None:
            if i - s >= min_len:
                out.append((s, i))
            s = None
    return out


def running_median(x, k=5):
    pad = np.pad(x, (k // 2, k // 2), mode='edge')
    return np.nanmedian(np.lib.stride_tricks.sliding_window_view(pad, k), axis=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--soma', required=True)
    ap.add_argument('--t2', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    soma, t2 = Path(a.soma), Path(a.t2)
    hv = json.load(open(soma / 'soma_hand_vertices.json'))
    names = hv['public_joint_names']
    meta = {m['episode_index']: m for m in map(json.loads, open(t2 / 'meta' / 'episodes_metadata.jsonl'))}
    res, pooled = {}, {'main': [], 'foot': []}
    holds_all = {'main': [], 'foot': []}
    for f in sorted(soma.glob('t2_ep*.npz'), key=lambda p: int(p.stem[5:])):
        ep = int(f.stem[5:])
        z = np.load(f)
        D, vis, side, hj = z['dist'].astype(np.float32), z['visible'], z['hand_side'], z['hand_joint']
        g = groups(names, hj)
        t = pq.read_table(t2 / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet', columns=['observation.object.pose'])
        O = np.stack(t.column('observation.object.pose').to_numpy(zero_copy_only=False)).astype(float)
        x = O[:, :3].copy()
        x[~vis] = np.nan
        v = np.full(len(x), np.nan)
        v[1:-1] = np.linalg.norm(x[2:] - x[:-2], axis=1) * 30 / 2
        speed = running_median(v)
        carry = vis & (np.nan_to_num(speed) > 0.05)
        gp = json.load(open(t2 / meta[ep]['ground_plane']))['plane']
        h = x @ np.array(gp[:3]) + gp[3]
        h0 = h[np.nonzero(vis)[0][0]] if vis.any() else np.nan
        # per frame, hand, region: contact at 10 / 20 mm
        C = {}
        for s, sn in ((0, 'L'), (1, 'R')):
            for r in ('palm', 'fingers', 'thumb'):
                m = (side == s) & (g == r)
                mn = np.abs(D[:, m]).min(1) if m.any() else np.full(len(D), np.inf)
                C[sn, r, 10] = np.nan_to_num(mn, nan=np.inf) <= 0.010
                C[sn, r, 20] = np.nan_to_num(mn, nan=np.inf) <= 0.020
        closest = np.nanmin(np.abs(D), axis=1)
        fp = (C['L', 'palm', 10] | C['L', 'fingers', 10] | C['R', 'palm', 10] | C['R', 'fingers', 10])
        key = 'foot' if ep in FOOT_EPISODES else 'main'
        pooled[key].append((carry.sum(), (fp & carry).sum()))
        hl = []
        for s0, s1 in runs(carry):
            sl = slice(s0, s1)
            holding = [sn for sn in 'LR' if (C[sn, 'palm', 10][sl] | C[sn, 'fingers', 10][sl]).mean() >= 0.5]
            thumb = any(C[sn, 'thumb', 10][sl].mean() >= 0.5 for sn in holding)
            lifted = bool(np.nanmean((h[sl] - h0) >= 0.05) >= 0.5)
            hl.append({'frames': [int(s0), int(s1)], 'holding': holding, 'thumb': bool(thumb), 'lifted': lifted})
        holds_all[key] += [dict(x, ep=ep) for x in hl]
        res[f'ep{ep}'] = {
            'object': meta[ep]['object'], 'frames': int(len(D)), 'visible': int(vis.sum()), 'carry': int(carry.sum()),
            'closest_min_dist_carry_p50_mm': round(float(1000 * np.nanmedian(closest[carry])), 1) if carry.any() else None,
            'finger_or_palm_contact_share_carry': round(float(fp[carry].mean()), 3) if carry.any() else None,
            'region_contact_share_carry_10mm': {f'{sn}_{r}': round(float(C[sn, r, 10][carry].mean()), 3)
                                                for sn in 'LR' for r in ('palm', 'fingers', 'thumb')} if carry.any() else None,
            'region_contact_share_carry_20mm': {f'{sn}_{r}': round(float(C[sn, r, 20][carry].mean()), 3)
                                                for sn in 'LR' for r in ('palm', 'fingers', 'thumb')} if carry.any() else None,
            'deepest_penetration_mm': round(float(1000 * np.nanmin(D)), 1) if vis.any() else None,
            'holds': hl}
    out = {'definitions': __doc__.split('Usage:')[0], 'episodes': res}
    for key in ('main', 'foot'):
        n = sum(c for c, _ in pooled[key])
        k = sum(c for _, c in pooled[key])
        lifted = [x for x in holds_all[key] if x['lifted']]
        held = [x for x in lifted if x['holding']]
        out[key] = {'carry_frames': int(n), 'finger_or_palm_share': round(k / n, 3) if n else None,
                    'holds': len(holds_all[key]), 'lifted_holds': len(lifted), 'lifted_holds_with_hand': len(held),
                    'thumb_share_lifted_holds_with_hand': round(np.mean([x['thumb'] for x in held]), 3) if held else None}
    closest_all = [r['closest_min_dist_carry_p50_mm'] for k, r in res.items() if r['closest_min_dist_carry_p50_mm'] is not None
                   and int(k[2:]) not in FOOT_EPISODES]
    med = float(np.median(closest_all)) if closest_all else float('nan')
    m = out['main']
    verdict = 'INVALID (alignment)' if not med <= 30 else (
        'falsified: finger use' if (m['finger_or_palm_share'] or 0) < 0.5 else
        'falsified: thumb doubt' if (m['thumb_share_lifted_holds_with_hand'] or 0) >= 0.8 else 'not falsified')
    out['alignment_median_of_episode_p50_mm'] = round(med, 1)
    out['T1'] = verdict
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps({k: out[k] for k in ('main', 'foot', 'alignment_median_of_episode_p50_mm', 'T1')}, indent=1))


if __name__ == '__main__':
    main()
