"""GC: rule-based GRASP-taxonomy classification (Feix et al., THMS 2016) of OUR fitted hand (pressure-map placement A)
per hold. Owner (2026-12-07): "based on the hand pose estimations we have can you try to classify them" (Feix 2016).
INFERENCE ONLY: the fitted MANO hand on OUR mesh (pressure_map.py --hand_dump: 778 vertices, 21 joints, signed distance
of each vertex to OUR surface, all in OUR object frame). No ground truth, no labels. Frozen with stepGC_prereg.md.

Feix's factors, read from the fitted hand per frame:
  contact     vertices with |signed distance| <= CONTACT_M (10 mm, as the pressure map);
  parts       palm = MANO vertices dominated by the wrist or the thumb's first (CMC) segment; thumb = thumb segments 2-3;
              index / middle / ring / pinky = their three segments; distal = segment 3, proximal = segments 1-2.
              A part touches with >= MIN_VERTS contact vertices;
  direction   d_P = the mean outward hand-surface normal of P's contact vertices (the way P pushes on the object);
              outward sign per frame: normals point away from the hand's centroid on average;
  opposed     d_A . d_B <= cos(OPP_DEG = 110 deg) (as October's rules);
  hand frame  from the joints (OpenPose order): distal x = wrist -> middle MCP; palm normal n = (index MCP - wrist) x
              (pinky MCP - wrist), signed volar (x +1 right hand, -1 left); radial r = pinky MCP -> index MCP, made
              orthogonal to x and n;
  thumb       functional, as Feix define it ("the thumb is adducted only in cases where the opposition is between the
              thumb and the side of the finger (e.g., lateral grasp) or the thumb is not involved in opposition at all";
              abducted = "able to oppose the fingertips") and as the GL guide: abducted if the thumb touches and is
              opposed to the palm or to >= 1 finger, outside side opposition; else adducted (out of the way, or along
              the side). The metacarpal angle (thumb CMC -> MCP vs wrist -> index MCP) is reported, not used: on a
              smoke-test hold (no label looked at) it stayed at 13-21 deg, under any usual abduction threshold.
Per-frame opposition (VF1 / VF2):
  palm  the palm touches and >= 2 of {thumb, index, middle, ring, pinky} are opposed to it -> palm opposition, power;
  side  else the thumb is opposed to the index only and the index pushes along its radial side (d_index . r >= SIDE_R)
        -> side opposition, intermediate;
  pad   else the thumb is opposed to >= 1 finger -> pad opposition; power if min(2, k) of the k opposed fingers also
        touch with their proximal segments (ring / sphere / extension types: the object sits in the fingers, no
        intrinsic movement), else precision;
  none  no opposition -> 'other' (non-prehensile, hook or one-sided).
Feix cell (17-cell prototypes, feix_taxonomy.csv merged17_id): palm abducted 3, adducted 5; pad precision: VF2 of 1
finger 9, 2 fingers 14, 3 fingers 7, 4 fingers 12 (22 if the thumb is adducted); pad power: 1 finger 31, 2 fingers 28,
3-4 fingers 18 (Fig. 4: Extension Type with Sphere 4 Finger, VF2 2-4); side: index only 16. Side opposition with the
middle finger (cells 20, 21, 25), index extension (17), distal type (19) and adduction grip (23) are not separable
by these rules and are never output.
Per hold: the coarse class (power / intermediate / precision / other) is the majority over the hold's matched frames
(ties: power > precision > intermediate > other); the Feix cell is the majority over the frames of that class.
Outputs per hold: labels and the frame shares (scalars only; the hand data stays in scratch).
Usage: gc_classify.py MANO_AUX.npz HOLDS_MAP.json DUMP_B DUMP_DEV OUT.json [--contact_mm 10]
  HOLDS_MAP: hold id -> {ep, hand, object, frames, src} (GL's idmap.json); src 'B' -> DUMP_B, 'A_dev' -> DUMP_DEV."""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

MIN_VERTS, OPP_DEG, SIDE_R = 3, 110.0, 0.6
FING = ('index', 'middle', 'ring', 'pinky')
ORDER = ('power', 'precision', 'intermediate', 'other')


def vertex_parts(aux):
    names = [str(x).lower() for x in aux['joint_names']]; P = {}
    for v, j in enumerate(aux['dominant_joint']):
        n = names[j]
        if n == 'wrist' or n == 'thumb_1':
            P.setdefault('palm', []).append(v)
        else:
            f, s = n.split('_'); P.setdefault(f, []).append(v); P.setdefault(f + ('_dist' if s == '3' else '_prox'), []).append(v)
    return {k: np.array(v) for k, v in P.items()}


def normals(V, F):
    n = np.zeros_like(V); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3):
        np.add.at(n, F[:, i], fn)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    if np.mean(np.sum(n * (V - V.mean(0)), 1)) < 0:
        n = -n
    return n


def frame_label(V, J, sd, F, P, side, contact_m):
    c = np.abs(sd) <= contact_m; nrm = normals(V, F)
    d, cnt = {}, {}
    for k in ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING):
        idx = P[k][c[P[k]]]; cnt[k] = len(idx)
        if len(idx) >= MIN_VERTS:
            v = nrm[idx].mean(0); d[k] = v / (np.linalg.norm(v) + 1e-12)
    x = J[9] - J[0]; x /= np.linalg.norm(x) + 1e-12
    n = np.cross(J[5] - J[0], J[17] - J[0]) * (1 if side == 'r' else -1); n -= (n @ x) * x; n /= np.linalg.norm(n) + 1e-12
    r = J[5] - J[17]; r -= (r @ x) * x + (r @ n) * n; r /= np.linalg.norm(r) + 1e-12
    a, b = J[2] - J[1], J[5] - J[0]
    ang = float(np.degrees(np.arccos(np.clip(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12), -1, 1))))
    cos_o = np.cos(np.radians(OPP_DEG)); opp = lambda p, q: p in d and q in d and d[p] @ d[q] <= cos_o  # noqa: E731
    vs_palm = [k for k in ('thumb',) + FING if opp('palm', k)]
    vs_thumb = [f for f in FING if opp('thumb', f)]
    is_side = vs_thumb == ['index'] and d['index'] @ r >= SIDE_R
    abd = bool(not is_side and (opp('thumb', 'palm') or vs_thumb))
    if 'palm' in d and len(vs_palm) >= 2:
        return 'power', 'palm', (3 if abd else 5), abd, len(vs_palm), ang
    if is_side:
        return 'intermediate', 'side', 16, abd, 1, ang
    if vs_thumb:
        k = len(vs_thumb)
        if sum(f + '_prox' in d for f in vs_thumb) >= min(2, k):
            return 'power', 'pad', {1: 31, 2: 28}.get(k, 18), abd, k, ang
        return 'precision', 'pad', {1: 9, 2: 14, 3: 7}.get(k, 12 if abd else 22), abd, k, ang
    return 'other', 'none', None, abd, 0, ang


def main():
    p = argparse.ArgumentParser()
    for k in ('aux', 'holds', 'dump_b', 'dump_dev', 'out'):
        p.add_argument(k)
    p.add_argument('--contact_mm', type=float, default=10.0)
    a = p.parse_args(); aux = np.load(a.aux); P = vertex_parts(aux)
    F = aux['faces_right'].astype(int)
    out = {'args': vars(a), 'holds': {}}
    for hid, h in sorted(json.load(open(a.holds)).items()):
        dd = Path(a.dump_b if h['src'] == 'B' else a.dump_dev)
        f = dd / f"hand_ep{h['ep']}_{h['object']}_{h['hand']}_{h['frames'][0]}.npz"
        if not f.exists():
            out['holds'][hid] = dict(missing=True); continue
        z = np.load(f); L = [frame_label(V, J, s, F, P, h['hand'], a.contact_mm / 1000) for V, J, s in zip(z['V'], z['J'], z['sd'])]
        cc = Counter(x[0] for x in L); top = max(ORDER, key=lambda c: (cc.get(c, 0), -ORDER.index(c)))
        cells = Counter(x[2] for x in L if x[0] == top and x[2] is not None)
        out['holds'][hid] = dict(n_frames=len(L), coarse=top, coarse_share=round(cc[top] / len(L), 3),
                                 shares={c: round(cc.get(c, 0) / len(L), 3) for c in ORDER},
                                 opposition=Counter(x[1] for x in L).most_common(1)[0][0],
                                 cell=cells.most_common(1)[0][0] if cells else None,
                                 thumb_abducted_share=round(float(np.mean([x[3] for x in L])), 3),
                                 vf2_median=float(np.median([x[4] for x in L])),
                                 thumb_metacarpal_deg_median=round(float(np.median([x[5] for x in L])), 1))
    json.dump(out, open(a.out, 'w'), indent=1)
    print(Counter(v.get('coarse') for v in out['holds'].values()), Counter(v.get('cell') for v in out['holds'].values()))


if __name__ == '__main__':
    main()
