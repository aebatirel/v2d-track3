"""Score the hand-consistency checks (stepHC_prereg.md) against mocap. DIAGNOSTIC SIDE: runs hand_check.py (inference,
no ground truth) on each track first, then reads mocap and the public scans.

Labels:
- Alignment per track: pressure_map.align_WX over all frames, then refit twice on the frames whose centroid error is
  <= 20 mm (when >= 20 such frames).
- Loss event: a run of >= 10 frames with centroid error > 50 mm, preceded by >= 10 frames <= 20 mm; onset = first frame
  of the run. An R-sep detection (its frame k) matches an event if |k - onset| <= 10; otherwise it is false.
- False-lift frame: lifted by our rule (centroid height >= median of frames 0-9 + 2 cm, our table plane) while the true
  centroid (mocap brought into our world by W^-1) is < 1 cm above its own frames 0-9 median.
- True-lift frame: true centroid >= 2 cm above that median and our centroid error <= 20 mm.
H-carry (v2 set, ep 23 excluded): holds of correctly tracked objects = runs of >= 20 measured frames (gaps of up to 5
unmeasured frames inside a run) with d <= 3 cm and centroid error <= 20 mm. A carry starts at the run's 10th measured
frame g (hand_check.carry), and its prior is scored over the next <= 60 frames of the run.

Usage: python score_hand_check.py INPUTS.json GT_ROOT SCAN_ROOT LIB OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hand_check as hc  # noqa: E402
from pressure_map import align_WX  # noqa: E402
from score_c1_mano import T_of  # noqa: E402

SETS = ('v2', 'v5mix', 'obb', 'g1')


def robust_align(PW, GT, pts):
    c = pts.mean(0, keepdims=True)
    sel = np.arange(len(PW))
    for _ in range(3):
        W, X, _ = align_WX(PW[sel], GT[sel], pts)
        err = np.array([np.linalg.norm(hc.apply(W @ PW[k] @ X, c) - hc.apply(GT[k], c)) for k in range(len(PW))]) * 1000
        good = np.flatnonzero(err <= 20)
        if len(good) < 20:
            break
        sel = good
    return W, X, err


def runs(mask):
    out, k = [], 0
    while k < len(mask):
        if mask[k]:
            e = k
            while e + 1 < len(mask) and mask[e + 1]:
                e += 1
            out.append((k, e))
            k = e + 1
        else:
            k += 1
    return out


def loss_events(err):
    ev = []
    for a, b in runs(err > 50):
        if b - a + 1 >= 10 and a >= 10 and np.all(err[a - 10:a] <= 20):
            ev.append(int(a))
    return ev


def main():
    I = json.load(open(sys.argv[1]))
    gt_root, scan_root, lib, out = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5]
    tracks, carries, scan = [], [], {}
    for ep_s, spec in sorted(I.items(), key=lambda x: int(x[0])):
        ep = int(ep_s)
        rows = pq.read_table(gt_root / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                             columns=['observation.objects']).column('observation.objects').to_pylist()
        t = np.load(spec['table'])
        n_, d_ = t['plane_n'].astype(float), float(t['plane_d'])
        for st in SETS:
            if not spec.get(st):
                continue
            res, _ = hc.run(spec[st], spec['hands'], lib, spec['table'])            # inference first
            names, T, O, S, J, M = hc.load(spec[st], spec['hands'], lib)
            T = min(T, len(rows))
            for o in names:
                if o not in scan:
                    sp = scan_root / o / f'{o}.glb'
                    sp = sp if sp.exists() else scan_root / o / f'{o}_visual.glb'
                    scan[o] = np.asarray(trimesh.sample.sample_surface(trimesh.load(sp, force='mesh'), 300, seed=0)[0])
                GT = np.stack([T_of(np.array([x for x in r if x['name'] == o][0]['pose'], float)) for r in rows[:T]])
                PW = O[o][:T]
                W, X, err = robust_align(PW, GT, scan[o])
                Wi = np.linalg.inv(W)
                cs = scan[o].mean(0, keepdims=True)
                cl = S[o].mean(0, keepdims=True)
                h_our = np.array([hc.apply(PW[k], cl)[0] @ n_ + d_ for k in range(T)]) * 100
                h_true = np.array([hc.apply(Wi @ GT[k], cs)[0] @ n_ + d_ for k in range(T)]) * 100
                lifted = h_our >= np.median(h_our[:10]) + 2
                dz_true = h_true - np.median(h_true[:10])
                false_lift = np.flatnonzero(lifted & (dz_true < 1))
                true_lift = np.flatnonzero((dz_true >= 2) & (err <= 20))
                r = res['objects'][o]
                ev = loss_events(err)
                dets = [e for e in r['sep']]
                matched = [any(abs(e['k'] - a) <= 10 for a in ev) for e in dets]
                in_loss = [bool(err[min(e['k'], T - 1)] > 50 and err[max(0, e['g'])] > 20) for e in dets]
                d = hc.distances(PW, S[o], J, M, T)
                has_hold = any(np.nansum(d[s] <= 3) >= 5 for s in hc.SIDES)
                fr = set(r['flag_rise'])
                tracks.append({
                    'set': st, 'episode': ep, 'object': o, 'frames': T, 'has_hold': bool(has_hold),
                    'loss_events': ev, 'sep': [{**e, 'matched': m, 'k_err_mm': round(float(err[min(e['k'], T - 1)]), 1),
                                                'g_err_mm': round(float(err[e['g']]), 1), 'inside_loss': il}
                                               for e, m, il in zip(dets, matched, in_loss)],
                    'carry': r['carry'], 'rise': r['rise'],
                    'false_lift_frames': int(len(false_lift)), 'false_lift_flagged': int(len(fr & set(false_lift.tolist()))),
                    'true_lift_frames': int(len(true_lift)), 'true_lift_flagged': int(len(fr & set(true_lift.tolist()))),
                    'flag_rise_frames': int(len(fr)), 'err_median_mm': round(float(np.median(err)), 2)})
                # carry prior error on the episode's own carries (dev / diagnostics)
                for cinfo in r['carry']:
                    pr, _ = hc.carry(PW, J[cinfo['hand']], M[cinfo['hand']], d[cinfo['hand']], cinfo['g'], T)
                    e_c = [float(np.linalg.norm(hc.apply(W @ pr[k] @ X, cs) - hc.apply(GT[k], cs)) * 1000) for k in sorted(pr)]
                    tracks[-1].setdefault('carry_err', []).append(
                        {'g': cinfo['g'], 'frames': len(e_c), 'prior_centre_median_mm': round(float(np.median(e_c)), 1),
                         'prior_centre_p90_mm': round(float(np.percentile(e_c, 90)), 1),
                         'track_centre_median_mm': round(float(np.median(err[sorted(pr)])), 1)})
                # H-carry simulation: v2 set, ep 23 excluded
                if st != 'v2' or ep == 23:
                    continue
                for s in hc.SIDES:
                    good = [k for k in np.flatnonzero(M[s]) if d[s][k] <= 3 and err[k] <= 20]
                    seg, cur = [], []
                    for k in good:
                        if cur and k - cur[-1] > 6:
                            seg.append(cur)
                            cur = []
                        cur.append(k)
                    if cur:
                        seg.append(cur)
                    for sg in seg:
                        if len(sg) < 20:
                            continue
                        g = sg[9]
                        pr, info = hc.carry(PW, J[s], M[s], d[s], g, T)
                        if not pr:
                            continue
                        ks = [k for k in sorted(pr) if k <= min(sg[-1], g + 60)]
                        ec = [float(np.linalg.norm(hc.apply(W @ pr[k] @ X, cs) - hc.apply(GT[k], cs)) * 1000) for k in ks]
                        er = [float(np.degrees((Rot.from_matrix((W @ pr[k] @ X)[:3, :3]).inv() *
                                               Rot.from_matrix(GT[k][:3, :3])).magnitude())) for k in ks]
                        ea = [float(cKDTree(hc.apply(GT[k], scan[o])).query(hc.apply(W @ pr[k] @ X, scan[o]))[0].mean() * 1000)
                              for k in ks]
                        carries.append({'episode': ep, 'object': o, 'hand': s, 'g': int(g), 'frames': len(ks),
                                        'centre_mm': ec, 'rot_deg': er, 'adds_mm': ea})
            print(ep, st, 'done', flush=True)
    # ---- verdicts
    test_sep = [t for t in tracks if t['episode'] != 23 and t['has_hold']]
    false_det = sum(1 for t in test_sep for e in t['sep'] if not e['matched'])
    ev_n = sum(len(t['loss_events']) for t in test_sep)
    ev_hit = sum(sum(any(abs(e['k'] - a) <= 10 for e in t['sep']) for a in t['loss_events']) for t in test_sep)
    test_rise = [t for t in tracks if t['episode'] != 11]
    tl = sum(t['true_lift_frames'] for t in test_rise)
    tlf = sum(t['true_lift_flagged'] for t in test_rise)
    fl = sum(t['false_lift_frames'] for t in test_rise)
    flf = sum(t['false_lift_flagged'] for t in test_rise)
    C = np.concatenate([c['centre_mm'] for c in carries]) if carries else np.array([])
    Rr = np.concatenate([c['rot_deg'] for c in carries]) if carries else np.array([])
    Aa = np.concatenate([c['adds_mm'] for c in carries]) if carries else np.array([])
    rate = false_det / max(1, len(test_sep))
    res = {
        'H-sep1': {'tracks_with_hold': len(test_sep), 'false_detections': false_det, 'rate': round(rate, 3),
                   'false_inside_an_ongoing_loss': sum(1 for t in test_sep for e in t['sep'] if not e['matched'] and e['inside_loss']),
                   'verdict': 'not falsified' if rate <= 0.05 else 'falsified'},
        'H-sep2': {'loss_events': ev_n, 'detected': ev_hit,
                   'verdict': ('descriptive only (< 3 events)' if ev_n < 3 else
                               'not falsified' if ev_hit >= 0.5 * ev_n else 'falsified')},
        'H-rise1': {'true_lift_frames': tl, 'flagged': tlf, 'share': round(tlf / tl, 4) if tl else None,
                    'verdict': 'INVALID (< 200 true-lift frames)' if tl < 200 else
                    'not falsified' if tlf <= 0.05 * tl else 'falsified'},
        'H-rise2': {'false_lift_frames': fl, 'flagged': flf,
                    'verdict': ('descriptive only (< 20 frames)' if fl < 20 else
                                'not falsified' if flf >= 0.5 * fl else 'falsified')},
        'H-carry': {'carries': len(carries), 'frames': int(len(C)),
                    'centre_median_mm': round(float(np.median(C)), 1) if len(C) else None,
                    'centre_p90_mm': round(float(np.percentile(C, 90)), 1) if len(C) else None,
                    'rot_median_deg': round(float(np.median(Rr)), 1) if len(Rr) else None,
                    'adds_median_mm': round(float(np.median(Aa)), 1) if len(Aa) else None,
                    'verdict': ('not falsified' if len(C) and np.median(C) <= 30 and np.percentile(C, 90) <= 60
                                else 'falsified')}}
    by_t = {}
    for c in carries:
        for i, e in enumerate(c['centre_mm']):
            by_t.setdefault(min(i // 10, 5), []).append(e)
    res['H-carry']['centre_median_by_10_frames'] = {f'{10 * b + 1}-{10 * b + 10}': round(float(np.median(v)), 1)
                                                    for b, v in sorted(by_t.items())}
    json.dump({'definitions': __doc__, 'verdicts': res, 'tracks': tracks,
               'carries': [{k: v for k, v in c.items() if k not in ('centre_mm', 'rot_deg', 'adds_mm')} |
                           {'centre_median_mm': round(float(np.median(c['centre_mm'])), 1)} for c in carries]},
              open(out, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
