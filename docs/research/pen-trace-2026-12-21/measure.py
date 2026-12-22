"""Measure a photo of a drawn pen-trace sheet: where the arm drew each line and cross, against the printed targets.

  python measure.py PHOTO --sheet V --round 1 [--ruler-mm 100.0] [--out DIR]
  python measure.py PHOTO2 --sheet V --round 2 --round1 DIR/<photo1>_r1.json [--out DIR]

How:
  1. The sheet's four ArUco markers (at least three must be seen) give the homography from the photo to the page;
     the page is resampled at PX_MM pixels per mm.
  2. Ink is what is clearly darker than the paper around it (the cyan targets are not: their red channel is low but
     their green and blue are not).
  3. Each line: a robust line fit to the ink in a band around the target, then at every millimetre along it the
     ink's darkness-weighted centre across a +-1.2 mm window. The cross-track error is that centre's signed distance
     from the target line, positive toward n (the target's direction turned +90 deg, toward the robot's left of travel).
  4. Each cross: its two strokes found from the ink's projections (the across stroke is a narrow peak along the
     line's direction), refined by weighted total least squares; the centre is where they meet.
  5. Round 1: the corrections (rigid, one_point, two_point, map) fitted from the crosses, what each leaves on every
     line, the spread of the crosses after the rigid fit (P5), and the commands for round 2's copies (two-point).
     Round 2: the copies' errors against round 1's two-point prediction (P3) and the slip check (the x crosses
     against round 1's + crosses at the same commanded point, both measured in this photo).

All distances are in real mm: page mm times ruler_mm / 100 (what the printed 100 mm ruler measures). Positions in the
JSON are in the sheet's nominal robot frame (metres): see pen_layout.py.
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
import pen_layout as PL  # noqa: E402

PX_MM = 10.0             # rectified page resolution
INK_MIN = 0.15           # least darkness (of the least-darkened channel, against the paper) that counts as ink
BAND = dict(r1=15.0, r2=5.0)   # mm either side of a target line where its ink is looked for
STATION_MM = 1.0
MARKER_TOL = 0.30        # mm: a marker corner further than this from the others' fit drops that marker
PROFILE_HALF = 1.2       # mm either side of the fitted line, per station
END_SKIP = 2.0           # mm at each end of a line not measured (touch-down and lift-off)
SLIP_FLAG_MM = 2.0       # the x and + at one commanded point further apart than this: the holder or sheet probably
                         # moved. Provisional: in the simulated sessions (rigid holder, fixed sheet) they were
                         # 0.7-1.5 mm apart, because the arm's errors depend on the stroke direction (results/pen_sim);
                         # so this check cannot show a slip smaller than that. The copies against their prediction
                         # are the finer check.
PRINT_MARGIN = 0.8       # mm around the sheet's own black and grey print
INK_END_MARGIN = 1.5     # mm: stations this close to where the line's ink ends are not measured
GAP_INK = 0.5 * 0.3 * STATION_MM * PX_MM ** 2 / 3   # a station with less ink than a third of a faint 0.3 mm line is a gap


def load_image(path):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None and path.lower().endswith(('.heic', '.heif')) and sys.platform == 'darwin':
        out = path + '.jpg'
        os.system(f'sips -s format jpeg "{path}" --out "{out}" >/dev/null')
        img = cv2.imread(out, cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f'cannot read {path} (a JPEG or PNG; an iPhone HEIC needs converting)')
    return img


def detect(img):
    """{id: 4 x 2 corners (px)} of the DICT_4X4_50 markers in the picture, sub-pixel."""
    d = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, PL.ARUCO_DICT))
    p = cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    p.cornerRefinementWinSize = 7
    det = cv2.aruco.ArucoDetector(d, p)
    scale = 1.0
    small = img
    if max(img.shape[:2]) > 2400:                     # detect on a smaller copy, refine on the full picture
        scale = 2400 / max(img.shape[:2])
        small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    corners, ids, _ = det.detectMarkers(small)
    out = {}
    if ids is None:
        return out
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    for c, i in zip(corners, ids.ravel()):
        c = (c.reshape(4, 2) / scale).astype(np.float32)
        win = max(3, int(round(0.08 * np.linalg.norm(c[0] - c[1]) / 6)))
        cv2.cornerSubPix(gray, c, (win, win), (-1, -1), (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.01))
        out[int(i)] = c.astype(float)
    return out


def rectify(img, sheet=None):
    """(page image at PX_MM, sheet, report). The sheet is taken from the markers seen when not given."""
    found = detect(img)
    if sheet is None:
        votes = [PL.sheet_of_marker(i) for i in found]
        votes = [v for v in votes if v]
        if not votes:
            raise SystemExit('no sheet marker seen: is the whole sheet in the photo, sharp and lit?')
        sheet = max(set(votes), key=votes.count)
    want = PL.marker_corners(sheet)
    have = [i for i in want if i in found]
    if len(have) < 3:
        raise SystemExit(f'only {len(have)} of the 4 markers of sheet {sheet} seen ({sorted(found)}): '
                         f'all four corners of the sheet must be in the photo')
    dropped = []
    while True:
        src = np.vstack([found[i] for i in have])
        dst = np.vstack([want[i] for i in have]) * PX_MM
        H, _ = cv2.findHomography(src, dst, 0)
        res = {i: float(np.abs(cv2.perspectiveTransform(found[i].reshape(-1, 1, 2), H).reshape(-1, 2) / PX_MM
                               - want[i]).max()) for i in have}
        worst = max(res, key=res.get)
        # a marker whose corners disagree with the others (ink drawn on it, a fold, glare) is left out, if three
        # remain: three markers' twelve corners still fix the homography
        if res[worst] <= MARKER_TOL or len(have) <= 3:
            break
        dropped.append(dict(id=worst, max_resid_mm=round(res[worst], 3)))
        have = [i for i in have if i != worst]
    W, Hh = int(PL.PAGE_W * PX_MM), int(PL.PAGE_H * PX_MM)
    page = cv2.warpPerspective(img, H, (W, Hh), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    back = cv2.perspectiveTransform(src.reshape(-1, 1, 2), H).reshape(-1, 2) / PX_MM - dst / PX_MM
    px_per_mm = float(np.median([np.linalg.norm(found[i][0] - found[i][1]) for i in have]) / PL.MARKER_MM)
    rep = dict(sheet=sheet, markers=sorted(have), dropped_markers=dropped, marker_fit_rms_mm=round(float(np.sqrt((back ** 2).sum(1).mean())), 3),
               photo_px_per_mm=round(px_per_mm, 1), photo_size=[int(img.shape[1]), int(img.shape[0])])
    return page, sheet, rep


_PRINT_MASK = {}


def print_mask(sheet):
    """Where the sheet itself is printed dark (markers, ruler, labels; not the cyan), widened by PRINT_MARGIN: ink is
    not looked for there, and a line station whose window touches it is not measured."""
    if sheet not in _PRINT_MASK:
        from make_sheets import render_sheet
        r = render_sheet(sheet, PX_MM).astype(np.float32).max(2)
        m = (r < 200).astype(np.uint8)
        k = int(round(2 * PRINT_MARGIN * PX_MM)) | 1
        _PRINT_MASK[sheet] = cv2.dilate(m, np.ones((k, k), np.uint8)) > 0
    return _PRINT_MASK[sheet]


def paper_white(page):
    """Each channel's local paper level: the brightest nearby, smoothed over 6 mm (ink lines are much narrower)."""
    k = int(6 * PX_MM) | 1
    out = np.empty(page.shape, np.float32)
    for c in range(3):
        w = cv2.dilate(page[..., c], np.ones((5, 5), np.uint8))
        out[..., c] = cv2.medianBlur(w, k)
    return np.maximum(out, 30)


def ink_map(page, sheet=None):
    """Per pixel: how much darker than the paper its least-darkened channel is (0..1), less the floor. Black ink
    darkens every channel, the cyan print mainly red, so the cyan stays near zero whatever the light's colour; ink
    drawn over the cyan still counts in full. The floor is set from the printed cyan in this very photo (its
    darkness here plus a margin), so a heavy cyan print does not read as ink. Returns (map, floor)."""
    dark = np.clip(1 - page.astype(np.float32) / paper_white(page), 0, 1).min(2)
    floor = INK_MIN
    if sheet is not None:
        cy = cyan_mask(sheet)
        vals = dark[cy]
        if len(vals) > 200:
            # a low percentile: up to about half the cyan may be under ink (round 2 draws the copies on it)
            floor = float(np.clip(np.percentile(vals, 30) + 0.12, INK_MIN, 0.45))
    w = np.clip(dark - floor, 0, None) / (1 - floor)
    return w, floor


_CYAN_MASK = {}


def cyan_mask(sheet):
    """Pixels well inside the printed cyan (the core of the 0.35 mm lines)."""
    if sheet not in _CYAN_MASK:
        from make_sheets import render_sheet
        r = render_sheet(sheet, PX_MM, text=False).astype(np.int16)
        _CYAN_MASK[sheet] = (r[..., 2] < 60) & (r[..., 0] > 200)
    return _CYAN_MASK[sheet]


class Frame:
    """Page mm <-> rectified pixels, and real (ruler-scaled) robot coordinates."""

    def __init__(self, ruler_mm=100.0):
        self.s = ruler_mm / 100.0

    def px(self, uv):
        return np.asarray(uv, float) * PX_MM

    def real_robot(self, uv):
        """Where a point on the page is, in the nominal robot frame, the page scaled about its near edge's middle."""
        uv = np.asarray(uv, float)
        return np.stack([PL.NEAR_X + (PL.PAGE_H - uv[..., 1]) * self.s / 1000,
                         (148.5 - uv[..., 0]) * self.s / 1000], -1)

    def page_from_robot(self, xy):
        xy = np.asarray(xy, float)
        return np.stack([148.5 - 1000 * xy[..., 1] / self.s, PL.PAGE_H - 1000 * (xy[..., 0] - PL.NEAR_X) / self.s], -1)


def pixels_near(w, a, b, half_across, ext=0.0, thresh=0.25):
    """Ink pixels (page mm) within half_across of segment a-b (page mm), extended by ext at both ends, with weights."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    n = np.array([-t[1], t[0]])
    corners = np.array([a - ext * t + s * half_across * n for s in (-1, 1)] +
                       [b + ext * t + s * half_across * n for s in (-1, 1)]) * PX_MM
    x0, y0 = np.floor(corners.min(0)).astype(int) - 2
    x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, w.shape[1] - 1), min(y1, w.shape[0] - 1)
    if x1 <= x0 or y1 <= y0:
        return np.zeros((0, 2)), np.zeros(0)
    sub = w[y0:y1 + 1, x0:x1 + 1]
    ys, xs = np.nonzero(sub > thresh)
    P = (np.c_[xs + x0, ys + y0] + 0.0) / PX_MM
    wt = sub[ys, xs]
    d = P - a
    s_, c_ = d @ t, d @ n
    keep = (s_ >= -ext) & (s_ <= L + ext) & (np.abs(c_) <= half_across)
    return P[keep], wt[keep]


def wtls(P, wt):
    """Weighted total least squares line: (point, unit direction)."""
    c = (P * wt[:, None]).sum(0) / wt.sum()
    X = (P - c) * np.sqrt(wt)[:, None]
    _, _, Vt = np.linalg.svd(X, full_matrices=False)
    return c, Vt[0]


def fit_line_robust(P, wt, t_hint, iters=300, tol=0.5, rng=None):
    """RANSAC (pairs of pixels far apart along t_hint, direction within 12 deg of it), then a weighted TLS refit."""
    rng = rng or np.random.default_rng(0)
    if len(P) < 20:
        return None
    s = P @ t_hint
    best, best_score = None, 0.0
    for _ in range(iters):
        i, j = rng.integers(0, len(P), 2)
        if abs(s[i] - s[j]) < 10:
            continue
        d = (P[j] - P[i]) / np.linalg.norm(P[j] - P[i])
        if abs(d @ t_hint) < np.cos(np.radians(12)):
            continue
        n = np.array([-d[1], d[0]])
        inl = np.abs((P - P[i]) @ n) < tol
        score = wt[inl].sum()
        if score > best_score:
            best, best_score = inl, score
    if best is None:
        return None
    c, d = wtls(P[best], wt[best])
    for _ in range(2):
        n = np.array([-d[1], d[0]])
        inl = np.abs((P - c) @ n) < 0.8
        c, d = wtls(P[inl], wt[inl])
    if d @ t_hint < 0:
        d = -d
    return c, d


def ink_extent(w, a, t, L, c, d, mask=None, blocked=None):
    """Along the target (s from a, mm): the stretch the line's own ink covers without a break of more than 1 mm,
    from the ink within 0.8 mm of the fitted line (point c, direction d), looked for up to 1.5 mm beyond the
    target's ends. Where the sheet's own print hides the line, it counts as covered (unknown, not a break)."""
    n_pg = np.array([-t[1], t[0]])
    n_fit = np.array([-d[1], d[0]])

    def on_fit(p):                       # p moved along the target's normal onto the fitted line (as the stations are)
        return p - ((p - c) @ n_fit) / (n_pg @ n_fit) * n_pg
    a_f, b_f = on_fit(a), on_fit(a + L * t)
    P, wt = pixels_near(w, a_f, b_f, 0.8, ext=INK_END_MARGIN)
    if mask is not None and len(P):
        keep = mask(P)
        P, wt = P[keep], wt[keep]
    sv = (P - a_f) @ d * (L / max(np.linalg.norm(b_f - a_f), 1e-9))
    edges = np.arange(-INK_END_MARGIN, L + INK_END_MARGIN + 0.25, 0.25)
    h, _ = np.histogram(sv, edges, weights=wt)
    if not (h > 0).any():
        return 0.0, 0.0
    cov = h > 0.25 * np.median(h[h > 0])
    if blocked is not None:
        sc = (edges[:-1] + edges[1:]) / 2
        on_line = a_f + np.outer(sc * np.linalg.norm(b_f - a_f) / L, d)
        hid = np.zeros(len(sc), bool)
        for off in np.arange(-0.8, 0.81, 0.4):
            q = np.round((on_line + off * n_fit) * PX_MM).astype(int)
            q[:, 0] = np.clip(q[:, 0], 0, blocked.shape[1] - 1)
            q[:, 1] = np.clip(q[:, 1], 0, blocked.shape[0] - 1)
            hid |= blocked[q[:, 1], q[:, 0]] > 0.5
        cov = cov | hid
    ci = np.flatnonzero(cov)
    mid = int(ci[np.argmin(np.abs(ci - len(cov) / 2))])          # the covered bin nearest the middle
    gap = 4                                                     # bins: 1 mm
    lo = hi = mid
    while lo > 0 and cov[max(0, lo - gap):lo].any():
        lo = max(0, lo - gap) + int(np.flatnonzero(cov[max(0, lo - gap):lo])[0])
    while hi < len(cov) - 1 and cov[hi + 1:hi + 1 + gap].any():
        hi = hi + 1 + int(np.flatnonzero(cov[hi + 1:hi + 1 + gap])[-1])
    return float(edges[lo]), float(edges[hi + 1])


def measure_line(w, frame, tgt, band, mask=None, blocked=None):
    """A target line (dict p0, p1 in the nominal robot frame): the ink's cross-track error every STATION_MM.
    Stations are skipped (None) where the line has no ink (a gap), within INK_END_MARGIN of the ends of its ink, or
    where their window touches the sheet's own print (blocked: float image, 1 = printed)."""
    a, b = PL.page_of(tgt['p0']), PL.page_of(tgt['p1'])        # printed positions on the page (nominal mm)
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    n_pg = np.array([-t[1], t[0]])
    n_robot = tgt['n']                                           # +n in the robot frame, as a page direction:
    sgn = 1.0 if (PL.page_vec(n_robot) @ n_pg) > 0 else -1.0     # (the page is mirrored against the robot frame)
    P, wt = pixels_near(w, a + END_SKIP * t, b - END_SKIP * t, band)
    if mask is not None and len(P):
        keep = mask(P)
        P, wt = P[keep], wt[keep]
    fit = fit_line_robust(P, wt, t)
    out = dict(name=tgt['name'], length_mm=round(L * frame.s, 1))
    if fit is None:
        out.update(found=False)
        return out
    c, d = fit
    n_fit = np.array([-d[1], d[0]])
    s_lo, s_hi = ink_extent(w, a, t, L, c, d, mask, blocked)
    st, err, pts = [], [], []
    why = dict(gap=0, ink_end=0, print=0)
    for s in np.arange(END_SKIP, L - END_SKIP + 1e-6, STATION_MM):
        p_nom = a + s * t
        st.append(round(s * frame.s, 2))
        # the fitted line where it crosses the target's normal at p_nom
        k = ((p_nom - c) @ n_fit) / (n_pg @ n_fit) if abs(n_pg @ n_fit) > 1e-6 else 0.0
        q0 = p_nom - k * n_pg
        if s < s_lo + INK_END_MARGIN or s > s_hi - INK_END_MARGIN:
            err.append(None)
            why['ink_end'] += 1
            continue
        if blocked is not None and len(pixels_near(blocked, q0 - 0.5 * STATION_MM * t, q0 + 0.5 * STATION_MM * t,
                                                   PROFILE_HALF + 0.3, thresh=0.5)[0]):
            err.append(None)
            why['print'] += 1
            continue
        Q, qw = pixels_near(w, q0 - 0.5 * STATION_MM * t, q0 + 0.5 * STATION_MM * t, PROFILE_HALF, thresh=0.03)
        if mask is not None and len(Q):
            keep = mask(Q)
            Q, qw = Q[keep], qw[keep]
        if qw.sum() < GAP_INK:                                   # a gap in the line
            err.append(None)
            why['gap'] += 1
            continue
        off = float(((Q - p_nom) @ n_pg * qw).sum() / qw.sum())
        err.append(round(sgn * off * frame.s, 3))
        pts.append(p_nom + off * n_pg)
    e = np.array([x for x in err if x is not None])
    out.update(found=True, stations_mm=st, cross_track_mm=err, drawn_fraction=round(len(e) / max(1, len(err)), 3),
               skipped=why, ink_span_mm=[round(s_lo * frame.s, 1), round(s_hi * frame.s, 1)])
    if len(e):
        out.update(median_abs_mm=round(float(np.median(np.abs(e))), 3), mean_mm=round(float(e.mean()), 3),
                   max_abs_mm=round(float(np.abs(e).max()), 3), p95_abs_mm=round(float(np.percentile(np.abs(e), 95)), 3))
    out['_pts_page'] = np.array(pts)
    return out


def _peak(vals, wt, lo, hi, bin_mm=0.1, smooth_mm=0.3):
    edges = np.arange(lo, hi + bin_mm, bin_mm)
    h, _ = np.histogram(vals, edges, weights=wt)
    k = max(1, int(round(smooth_mm / bin_mm)))
    h = np.convolve(h, np.ones(2 * k + 1) / (2 * k + 1), 'same')
    i = int(np.argmax(h))
    return float(edges[i] + bin_mm / 2), float(h[i])


def measure_cross(w, frame, P_robot, t_robot, kind='+', guess_page=None, win=12.0):
    """The drawn cross near the target at P_robot (nominal robot frame), strokes along t and across (or diagonal for
    'x'). Returns dict(found, centre_page, centre_robot, error_mm (drawn - printed, robot frame))."""
    p_pg = PL.page_of(P_robot)
    g = p_pg if guess_page is None else np.asarray(guess_page, float)
    a_dir = PL.page_vec(t_robot)
    a_dir = a_dir / np.linalg.norm(a_dir)
    if kind == 'x':
        a_dir = (a_dir + np.array([-a_dir[1], a_dir[0]])) / np.sqrt(2)
    b_dir = np.array([-a_dir[1], a_dir[0]])
    P, wt = pixels_near(w, g - win * a_dir, g + win * a_dir, win)
    out = dict(found=False)
    if len(P) < 30:
        return out
    pa, pb = (P - g) @ a_dir, (P - g) @ b_dir
    # the stroke across a (along b) is a narrow peak of the a-coordinates; that along a, of the b-coordinates of the
    # ink within its half-length of the across stroke (the line beyond it starts 2 mm past its end)
    a0, ha = _peak(pa, wt, -win, win)
    near = np.abs(pa - a0) < PL.STROKE_HALF * 1000 + 0.5
    if near.sum() < 10:
        return out
    b0, hb = _peak(pb[near], wt[near], -win, win)
    res = {}
    # each stroke from 1.8 to 4.5 mm out from the centre: clear of the other stroke, and of the other cross's strokes
    # where an x is drawn over a + (the slip check)
    for name, sel in (('across', (np.abs(pa - a0) < 0.9) & (np.abs(pb - b0) > 1.8) & (np.abs(pb - b0) < 4.5)),
                      ('along', (np.abs(pb - b0) < 0.9) & (np.abs(pa - a0) > 1.8) & (np.abs(pa - a0) < 4.5))):
        if sel.sum() < 10:
            return out
        res[name] = wtls(P[sel], wt[sel])
    (c1, d1), (c2, d2) = res['across'], res['along']
    A = np.c_[d1, -d2]
    if abs(np.linalg.det(A)) < 0.3:
        return out
    k = np.linalg.solve(A, c2 - c1)
    cen = c1 + k[0] * d1
    drawn = frame.real_robot(cen)
    printed = frame.real_robot(p_pg)
    ang = np.degrees(np.arccos(abs(np.clip(d1 @ d2, -1, 1))))
    out.update(found=True, centre_page=cen.round(3).tolist(), centre_robot=drawn.round(6).tolist(),
               printed_robot=printed.round(6).tolist(), error_mm=(1000 * (drawn - printed)).round(3).tolist(),
               stroke_angle_deg=round(float(ang), 1))
    return out


def predicted_error(f, pts_robot, n_robot):
    """The cross-track error a correction f predicts at the given points (mm, along n)."""
    pr = np.atleast_2d(f(pts_robot)) - pts_robot
    return 1000 * pr @ n_robot


def measure(path, sheet=None, rnd=1, ruler_mm=100.0, round1=None, out_dir=None, say=print):
    t0 = time.time()
    img = load_image(path)
    page, sheet, rep = rectify(img, sheet)
    w, floor = ink_map(page, sheet)
    pm = print_mask(sheet)
    w[pm] = 0.0
    # scale so the ink's core reads about 1 whatever the pen (a pale or blurred line too): the thresholds below are
    # fractions of it
    inked = w[w > 0.02]
    scale = float(np.percentile(inked, 90)) if inked.size > 2000 else 1.0
    w = np.clip(w / max(scale, 0.03), 0, 1.5)
    blocked = pm.astype(np.float32)
    rep['ink_floor'] = round(floor, 3)
    rep['ink_scale'] = round(scale, 3)
    if scale < 0.15:
        rep['warning'] = 'the ink is very faint in this photo: use a black fineliner, and light the sheet evenly'
    fr = Frame(ruler_mm)
    R = dict(photo=os.path.abspath(path), sheet=sheet, round=rnd, ruler_mm=ruler_mm, rectify=rep,
             t=time.strftime('%Y-%m-%d %H:%M:%S'))
    lines_r1 = {ln['name']: ln for ln in PL.lines(sheet)}
    crs = {}
    meas_lines = {}
    if rnd == 1:
        for ln in PL.lines(sheet):
            meas_lines[ln['name']] = measure_line(w, fr, ln, BAND['r1'], blocked=blocked)
        for c in PL.crosses(sheet):
            guess = None
            ml = meas_lines.get(c['line'])
            if ml is not None and ml.get('found') and len(ml['_pts_page']) > 5:
                # start from where the line's own ink, carried on to the cross, puts it
                P = ml['_pts_page']
                k = 0 if c['name'].endswith('start') else -1
                tt = PL.page_vec(c['t']) / 1000
                guess = P[k] + (-1 if k == 0 else 1) * (PL.CROSS_GAP * 1000 + END_SKIP) * tt
            if c['line'] is None:
                continue                                         # the corners: after the line crosses, below
            crs[c['name']] = measure_cross(w, fr, c['P'], c['t'], '+', guess)
            if not crs[c['name']].get('found') and guess is not None:
                crs[c['name']] = measure_cross(w, fr, c['P'], c['t'], '+', None)
        # the corner crosses have no line to lead to them: look where a rigid fit of the line crosses found so far
        # puts them (a far corner can be drawn >12 mm off), then at the printed spot
        got = {k: v for k, v in crs.items() if v.get('found')}
        f = None
        if len(got) >= 3:
            pr = {x['name']: x['P'] for x in PL.crosses(sheet)}
            f = PL.fit_rigid([pr[k] for k in got], [np.array(v['centre_robot']) for v in got.values()])
        for c in PL.crosses(sheet):
            if c['line'] is not None:
                continue
            guess = PL.page_of(f(c['P'])) if f is not None else None
            crs[c['name']] = measure_cross(w, fr, c['P'], c['t'], '+', guess)
            if not crs[c['name']].get('found') and guess is not None:
                crs[c['name']] = measure_cross(w, fr, c['P'], c['t'], '+', None)
    else:
        prev = json.load(open(round1)) if round1 else None
        prev_lines = (prev or {}).get('lines', {})

        def mask_for(base):
            # leave out round 1's ink of the same line (12 mm away, but it may have strayed toward the copy)
            pl = prev_lines.get(base)
            if not pl or not pl.get('found'):
                return None
            pts = np.array(pl.get('drawn_page', []))
            if not len(pts):
                return None
            return lambda X: np.min(np.linalg.norm(X[:, None, :] - pts[None, ::4, :], axis=2), axis=1) > 2.0
        for cp in PL.lines(sheet, copy=True):
            meas_lines[cp['name']] = measure_line(w, fr, cp, BAND['r2'], mask_for(cp['base']), blocked)
        for cn in PL.DRIFT[sheet]:
            c = PL.cross_by_name(sheet, cn)
            plus = measure_cross(w, fr, c['P'], c['t'], '+')
            ex = measure_cross(w, fr, c['P'], c['t'], 'x', guess_page=plus.get('centre_page'))
            d = None
            if plus.get('found') and ex.get('found'):
                d = (1000 * (np.array(ex['centre_robot']) - np.array(plus['centre_robot']))).round(3).tolist()
            crs[cn] = dict(plus=plus, x=ex, slip_mm=d, slip_abs_mm=None if d is None else round(float(np.hypot(*d)), 3))
    # results
    R['lines'] = {}
    for k, ml in meas_lines.items():
        pts = ml.pop('_pts_page', np.zeros((0, 2)))
        ml['drawn_page'] = np.round(pts, 3).tolist()
        R['lines'][k] = ml
    R['crosses'] = crs
    if rnd == 1:
        drawn = {k: np.array(v['centre_robot']) for k, v in crs.items() if v.get('found')}
        R['corrections'] = analyse_round1(sheet, R['lines'], drawn, fr)
    else:
        R['round2'] = analyse_round2(sheet, R['lines'], crs, json.load(open(round1)) if round1 else None)
    R['seconds'] = round(time.time() - t0, 1)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        stem = os.path.splitext(os.path.basename(path))[0] + f'_r{rnd}'
        jp = os.path.join(out_dir, stem + '.json')
        json.dump(R, open(jp, 'w'), indent=1)
        op = os.path.join(out_dir, stem + '_overlay.jpg')
        cv2.imwrite(op, overlay(page, w, sheet, R), [cv2.IMWRITE_JPEG_QUALITY, 88])
        R['_paths'] = dict(json=jp, overlay=op)
    say(summary(R))
    return R


def analyse_round1(sheet, lines, drawn, fr):
    """What each correction leaves on each line, the crosses' spread after the rigid fit, and round 2's commands."""
    corr = PL.corrections(sheet, drawn)
    printed = {c['name']: c['P'] for c in PL.crosses(sheet)}
    names = [n for n in printed if n in drawn]
    out = dict(crosses_found=len(names), crosses_total=len(printed))
    if len(names) >= 3:
        f = PL.fit_rigid([printed[n] for n in names], [drawn[n] for n in names])
        res = [1000 * np.linalg.norm(drawn[n] - f(printed[n])) for n in names]
        out['rigid_residual_mm'] = dict(median=round(float(np.median(res)), 3), max=round(float(max(res)), 3))
    per = {}
    for ln in PL.lines(sheet):
        m = lines.get(ln['name'], {})
        if not m.get('found'):
            per[ln['name']] = dict(found=False)
            continue
        st = np.array(m['stations_mm'], float) / fr.s / 1000
        e = np.array([np.nan if x is None else x for x in m['cross_track_mm']], float)
        pts = ln['p0'] + np.outer(st, ln['t'])
        d = {'none': dict(median_abs_mm=m.get('median_abs_mm'), max_abs_mm=m.get('max_abs_mm'))}
        for meth, f in corr.get(ln['name'], {}).items():
            r = e - predicted_error(f, pts, ln['n'])
            r = r[np.isfinite(r)]
            if not len(r):
                continue
            d[meth] = dict(median_abs_mm=round(float(np.median(np.abs(r))), 3), max_abs_mm=round(float(np.abs(r).max()), 3),
                           mean_mm=round(float(r.mean()), 3))
        per[ln['name']] = d
    out['after_correction'] = per
    cmds = {}
    for cp in PL.lines(sheet, copy=True):
        g = corr['_inverse'].get(cp['base'])
        if g is None:
            continue
        want0 = fr.real_robot(PL.page_of(cp['p0']))                 # the printed copy, where it really is
        want1 = fr.real_robot(PL.page_of(cp['p1']))
        cmds[cp['name']] = [np.round(g(want0), 6).tolist(), np.round(g(want1), 6).tolist()]
    out['round2_commands'] = cmds
    return out


def analyse_round2(sheet, lines, crs, r1):
    out = dict(copies={}, slip=crs)
    for cp in PL.lines(sheet, copy=True):
        m = lines.get(cp['name'], {})
        pred = None
        if r1:
            pred = r1.get('corrections', {}).get('after_correction', {}).get(cp['base'], {}).get('two_point', {}).get(
                'median_abs_mm')
        got = m.get('median_abs_mm')
        out['copies'][cp['name']] = dict(found=m.get('found', False), median_abs_mm=got, max_abs_mm=m.get('max_abs_mm'),
                                         mean_mm=m.get('mean_mm'), round1_two_point_median_mm=pred,
                                         off_prediction_mm=None if got is None or pred is None else round(got - pred, 3))
    sl = [v['slip_abs_mm'] for v in crs.values() if v.get('slip_abs_mm') is not None]
    out['max_slip_mm'] = max(sl) if sl else None
    out['slip_ok'] = None if not sl else bool(max(sl) <= SLIP_FLAG_MM)
    out['slip_flag_mm'] = SLIP_FLAG_MM
    return out


def summary(R):
    s = [f'sheet {R["sheet"]}, round {R["round"]}: markers {R["rectify"]["markers"]}, '
         f'{R["rectify"]["photo_px_per_mm"]} px/mm in the photo, marker fit {R["rectify"]["marker_fit_rms_mm"]} mm']
    for k, m in R['lines'].items():
        if not m.get('found'):
            s.append(f'  {k}: NOT FOUND')
            continue
        s.append(f'  {k}: cross-track median {m.get("median_abs_mm")} mm, max {m.get("max_abs_mm")} mm, mean '
                 f'{m.get("mean_mm")} mm, drawn {100 * m["drawn_fraction"]:.0f} %')
    if R['round'] == 1:
        nf = [k for k, v in R['crosses'].items() if not v.get('found')]
        c = R['corrections']
        s.append(f'  crosses found {c["crosses_found"]}/{c["crosses_total"]}' + (f' (missing: {nf})' if nf else '')
                 + (f'; spread after the rigid fit: median {c["rigid_residual_mm"]["median"]} mm' if
                    'rigid_residual_mm' in c else ''))
        for k, d in c['after_correction'].items():
            if d.get('found') is False:
                continue
            s.append(f'  {k} after correction (median |e| mm): ' + ', '.join(
                f'{m} {v["median_abs_mm"]}' for m, v in d.items()))
    else:
        r2 = R['round2']
        for k, v in r2['copies'].items():
            s.append(f'  {k}: median {v["median_abs_mm"]} mm (round 1 two-point predicted {v["round1_two_point_median_mm"]})')
        s.append(f'  slip check (x against + at the same command): max {r2["max_slip_mm"]} mm ' + (
            f'(under {SLIP_FLAG_MM} mm: no sign of a slip; the simulation shows 0.7-1.5 mm without one)'
            if r2['slip_ok'] else f'(OVER {SLIP_FLAG_MM} mm: the holder or the sheet probably moved between the '
                                  f'rounds; check them before another run)' if r2['slip_ok'] is False
            else '(not measured)'))
    return '\n'.join(s)


def overlay(page, w, sheet, R, px_out=4.0):
    k = px_out / PX_MM
    img = cv2.resize(page, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    f = lambda p: tuple(int(round(x * px_out)) for x in p)
    for name, m in R['lines'].items():
        pts = np.array(m.get('drawn_page', []))
        if len(pts) > 1:
            cv2.polylines(img, [np.round(pts * px_out).astype(np.int32)], False, (0, 160, 0), 1, cv2.LINE_AA)
        if m.get('found'):
            tgt = ([x for x in PL.lines(sheet, R['round'] == 2) if x['name'] == name] or [None])[0]
            if tgt is not None:
                p = PL.page_of((tgt['p0'] + tgt['p1']) / 2)
                cv2.putText(img, f'{name} {m.get("median_abs_mm")}/{m.get("max_abs_mm")} mm', f(p + np.array([4, -4])),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 200), 1, cv2.LINE_AA)
    cr = R['crosses']
    items = cr.items() if R['round'] == 1 else [(k + '.x', v['x']) for k, v in cr.items()]
    for name, c in items:
        if c.get('found'):
            p = np.array(c['centre_page'])
            cv2.circle(img, f(p), 3, (0, 0, 255), 1, cv2.LINE_AA)
            e = c['error_mm']
            cv2.putText(img, f'{np.hypot(*e):.2f}', f(p + np.array([3, 5])), cv2.FONT_HERSHEY_SIMPLEX, 0.38,
                        (0, 0, 200), 1, cv2.LINE_AA)
    return img


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('photo')
    ap.add_argument('--sheet', choices=['V', 'W'], default=None, help='default: from the markers seen')
    ap.add_argument('--round', type=int, choices=[1, 2], default=1)
    ap.add_argument('--round1', default=None, help='round 2: the round-1 measurement json')
    ap.add_argument('--ruler-mm', type=float, default=100.0, help='what the printed 100 mm ruler measures')
    ap.add_argument('--out', default=None, help='folder for the json and the overlay (default: next to the photo)')
    a = ap.parse_args()
    measure(a.photo, a.sheet, a.round, a.ruler_mm, a.round1, a.out or os.path.dirname(os.path.abspath(a.photo)))
