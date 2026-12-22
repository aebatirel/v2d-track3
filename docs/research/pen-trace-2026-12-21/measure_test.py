"""Validate measure.py on synthetic photos (synth.py) where the true ink is known.

Each trial: an error field like a mis-calibrated arm's (a shift, a turn, a stretch and a quadratic term, sized by
--mm, the typical uncorrected error) plus a small tracking wobble per stroke; round 1 drawn with it, photographed
from a random viewpoint, measured; round 2's copies drawn at measure.py's corrected commands with the same field,
and the slip-check crosses drawn with a known slip; photographed and measured again. Compared with the truth:
  - every line station's cross-track error (measured - true)
  - every cross centre (measured - true)
  - round 2: the copies' errors, and the slip (measured - injected)

Usage: python measure_test.py [--trials 4] [--mm 4] [--ink black|blue] [--blur S] [--out DIR] [--work DIR]
  --ink blue: a pale blue ballpoint-like ink instead of a black fineliner; --blur: the photo's blur sigma (px)
  instead of a random 0.8-1.6. The summary and one overlay pair per sheet go to --out; the photos, per-trial json
  and overlays to --work (default: a temporary folder).
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import measure as M  # noqa: E402
import pen_layout as PL  # noqa: E402
import synth  # noqa: E402


def error_field(rng, mm):
    """E(p): metres, p in metres (robot frame). Sized so that |E| over the sheet is about mm."""
    c = np.array([0.22, 0.0])
    d = rng.normal(0, mm / 1000 / 1.5, 2)
    th = rng.normal(0, mm / 1000 / 0.15 / 2)                 # a turn: mm/2 at 15 cm
    sc = rng.normal(0, mm / 1000 / 0.15 / 3)
    Q = rng.normal(0, mm / 1000 / 0.15 ** 2 / 4, (2, 3))

    def E(p):
        p = np.atleast_2d(p) - c
        rot = th * np.c_[-p[:, 1], p[:, 0]]
        quad = np.c_[p[:, 0] ** 2, p[:, 0] * p[:, 1], p[:, 1] ** 2] @ Q.T
        return d + rot + sc * p + quad
    return E


def wobble(rng, amp=0.00012):
    """A tracking wobble across a stroke: a few sinusoids along it (metres of s)."""
    k = rng.uniform(2 * np.pi / 0.03, 2 * np.pi / 0.008, 3)
    ph = rng.uniform(0, 2 * np.pi, 3)
    a = rng.uniform(0.3, 1.0, 3) * amp / 1.5
    return lambda s: (a[None, :] * np.sin(np.outer(s, k) + ph[None, :])).sum(1)


def draw_stroke(P0, P1, E, wob, extra=np.zeros(2), step=0.0002):
    """The drawn path (robot frame) for a commanded stroke P0 -> P1."""
    L = np.linalg.norm(P1 - P0)
    n = max(2, int(L / step))
    s = np.linspace(0, L, n)
    t = (P1 - P0) / L
    nn = PL.perp(t)
    P = P0 + np.outer(s, t)
    return P + E(P) + np.outer(wob(s), nn) + extra


def true_cross_track(drawn, tgt):
    """At each of measure.py's stations: where the drawn path crosses the target's normal, along n (mm)."""
    p0, t, n = tgt['p0'], tgt['t'], tgt['n']
    L = np.linalg.norm(tgt['p1'] - p0) * 1000
    st = np.arange(M.END_SKIP, L - M.END_SKIP + 1e-6, M.STATION_MM)
    a = (drawn - p0) @ t * 1000
    c = (drawn - p0) @ n * 1000
    order = np.argsort(a)
    return st, np.interp(st, a[order], c[order])


def true_centre(strokes, lo=0.0018, hi=0.0045):
    """The two drawn strokes' crossing, defined as measure.py does: each stroke's least-squares line through its
    points 1.8 to 4.5 mm from the crossing (iterated from the whole strokes' crossing)."""
    def cross(fits):
        (c1, d1), (c2, d2) = fits
        k = np.linalg.solve(np.c_[d1, -d2], c2 - c1)
        return c1 + k[0] * d1

    def fit(S):
        c = S.mean(0)
        _, _, Vt = np.linalg.svd(S - c)
        return c, Vt[0]
    X = cross([fit(S) for S in strokes])
    for _ in range(3):
        fits = []
        for S in strokes:
            r = np.linalg.norm(S - X, axis=1)
            fits.append(fit(S[(r > lo) & (r < hi)]))
        X = cross(fits)
    return X


def trial(sheet, seed, mm, out_dir, keep_photos=False, blur=None):
    rng = np.random.default_rng(seed)
    E = error_field(rng, mm)
    ink, truth_lines, truth_cross = [], {}, {}
    for ln in PL.lines(sheet):
        dr = draw_stroke(ln['p0'], ln['p1'], E, wobble(rng))
        ink.append(PL.page_of(dr))
        truth_lines[ln['name']] = true_cross_track(dr, ln)
    for c in PL.crosses(sheet):
        S = [draw_stroke(a, b, E, wobble(rng)) for a, b in PL.strokes(c['P'], c['t'])]
        ink += [PL.page_of(x) for x in S]
        truth_cross[c['name']] = true_centre(S)
    page = synth.render_sheet(sheet, synth.RENDER_PX_MM, text=True)
    img, _ = synth.photo(sheet, ink, rng, page_img=page.copy(), blur=blur)
    p1 = os.path.join(out_dir, f'{sheet}_{seed}_photo1.jpg')
    cv2.imwrite(p1, img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    R1 = M.measure(p1, sheet, 1, out_dir=out_dir, say=lambda s: None)
    res = dict(sheet=sheet, seed=seed, mm=mm, rectify=R1['rectify'], seconds_r1=R1['seconds'])
    dl, true_abs = [], []
    for name, (st, ct) in truth_lines.items():
        m = R1['lines'][name]
        if not m.get('found'):
            res.setdefault('lines_not_found', []).append(name)
            continue
        e = np.array([np.nan if x is None else x for x in m['cross_track_mm']], float)
        dl += list((e - ct)[np.isfinite(e)])
        res.setdefault('r1_bias_mm', {})[name] = round(float(np.nanmean(e - ct)), 3)
        true_abs += list(np.abs(ct))
    dc = []
    for name, tc in truth_cross.items():
        c = R1['crosses'].get(name, {})
        if not c.get('found'):
            res.setdefault('crosses_not_found', []).append(name)
            continue
        dc.append(np.array(c['centre_robot']) - tc)
    dl, dc = np.abs(np.array(dl)), 1000 * np.linalg.norm(np.array(dc), axis=1) if dc else np.zeros(0)
    res['r1'] = dict(true_error_median_mm=round(float(np.median(true_abs)), 2),
                     station_err_mm=dict(median=round(float(np.median(dl)), 3), p95=round(float(np.percentile(dl, 95)), 3),
                                         max=round(float(dl.max()), 3), n=int(len(dl))),
                     cross_err_mm=dict(median=round(float(np.median(dc)), 3), max=round(float(dc.max()), 3),
                                       n=int(len(dc))) if len(dc) else None)
    # round 2: the copies at measure.py's commands, the slip crosses with a known slip
    cmds = R1['corrections']['round2_commands']
    slip = rng.normal(0, 0.00015, 2)
    ink2 = list(ink)
    truth_copies = {}
    for cp in PL.lines(sheet, copy=True):
        if cp['name'] not in cmds:
            continue
        P0, P1 = (np.array(x) for x in cmds[cp['name']])
        dr = draw_stroke(P0, P1, E, wobble(rng))
        ink2.append(PL.page_of(dr))
        truth_copies[cp['name']] = true_cross_track(dr, cp)
    truth_slip = {}
    for cn in PL.DRIFT[sheet]:
        c = PL.cross_by_name(sheet, cn)
        S = [draw_stroke(a, b, E, wobble(rng), slip) for a, b in PL.strokes(c['P'], c['t'], 'x')]
        ink2 += [PL.page_of(x) for x in S]
        truth_slip[cn] = 1000 * (true_centre(S) - truth_cross[cn])
    img2, _ = synth.photo(sheet, ink2, rng, page_img=page.copy(), blur=blur)
    p2 = os.path.join(out_dir, f'{sheet}_{seed}_photo2.jpg')
    cv2.imwrite(p2, img2, [cv2.IMWRITE_JPEG_QUALITY, 95])
    R2 = M.measure(p2, sheet, 2, round1=R1['_paths']['json'], out_dir=out_dir, say=lambda s: None)
    d2, true2 = [], []
    for name, (st, ct) in truth_copies.items():
        m = R2['lines'][name]
        if not m.get('found'):
            res.setdefault('copies_not_found', []).append(name)
            continue
        e = np.array([np.nan if x is None else x for x in m['cross_track_mm']], float)
        d2 += list(np.abs(e - ct)[np.isfinite(e)])
        true2.append(float(np.median(np.abs(ct))))
        res.setdefault('r2_bias_mm', {})[name] = round(float(np.nanmean(e - ct)), 3)
    ds = []
    for cn, ts in truth_slip.items():
        v = R2['round2']['slip'][cn]
        if v.get('slip_mm') is not None:
            ds.append(float(np.linalg.norm(np.array(v['slip_mm']) - ts)))
    res['r2'] = dict(copy_true_median_mm=[round(x, 3) for x in true2],
                     station_err_mm=dict(median=round(float(np.median(d2)), 3), p95=round(float(np.percentile(d2, 95)), 3),
                                         max=round(float(np.max(d2)), 3)) if d2 else None,
                     slip_true_mm=round(float(1000 * np.linalg.norm(slip)), 3),
                     slip_err_mm=[round(x, 3) for x in ds])
    if not keep_photos:
        for p in (p1, p2):
            os.remove(p)
    return res


INKS = dict(black=(38, 34, 30), blue=(150, 75, 35))


if __name__ == '__main__':
    import shutil
    import tempfile
    ap = argparse.ArgumentParser()
    ap.add_argument('--trials', type=int, default=4)
    ap.add_argument('--mm', type=float, default=4.0)
    ap.add_argument('--ink', choices=list(INKS), default='black')
    ap.add_argument('--blur', type=float, default=None)
    ap.add_argument('--out', default=os.path.join(HERE, 'results', 'measure_test'))
    ap.add_argument('--work', default=None)
    ap.add_argument('--keep-photos', action='store_true')
    a = ap.parse_args()
    synth.INK_BGR = INKS[a.ink]
    work = a.work or tempfile.mkdtemp(prefix='measure_test_')
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    t0 = time.time()
    allr = []
    for sheet in ('V', 'W'):
        for k in range(a.trials):
            r = trial(sheet, 100 + k, a.mm, work, a.keep_photos, a.blur)
            print(json.dumps(r), flush=True)
            allr.append(r)
        for f in (f'{sheet}_100_photo1_r1_overlay.jpg', f'{sheet}_100_photo2_r2_overlay.jpg'):
            shutil.copy(os.path.join(work, f), os.path.join(a.out, f))
    st = np.array([r['r1']['station_err_mm']['p95'] for r in allr])
    bias = [abs(v) for r in allr for k in ('r1_bias_mm', 'r2_bias_mm') for v in r.get(k, {}).values()]
    summ = dict(trials=len(allr), mm=a.mm, ink=a.ink, blur=a.blur, wall_s=round(time.time() - t0, 1),
                r1_station_err_p95_mm_worst=float(st.max()),
                r1_station_err_median_mm_worst=max(r['r1']['station_err_mm']['median'] for r in allr),
                r1_stations_measured_min=min(r['r1']['station_err_mm']['n'] for r in allr),
                r1_cross_err_max_mm=max(r['r1']['cross_err_mm']['max'] for r in allr if r['r1']['cross_err_mm']),
                r2_station_err_p95_mm_worst=max(r['r2']['station_err_mm']['p95'] for r in allr if r['r2']['station_err_mm']),
                line_bias_max_mm=round(max(bias), 3) if bias else None,
                slip_err_max_mm=max(max(r['r2']['slip_err_mm']) for r in allr if r['r2']['slip_err_mm']),
                markers_dropped=sum(len(r['rectify'].get('dropped_markers', [])) for r in allr),
                not_found=[(r['sheet'], r['seed'], k, r[k]) for r in allr for k in ('lines_not_found', 'crosses_not_found',
                                                                                   'copies_not_found') if r.get(k)])
    print('SUMMARY', json.dumps(summ))
    json.dump(dict(summary=summ, trials=allr), open(os.path.join(a.out, 'measure_test.json'), 'w'), indent=1)
