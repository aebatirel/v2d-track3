"""The two pen-trace sheets: where every line, cross and marker is, on the page and in the robot frame, and the
corrections fitted from the drawn crosses. Plain numpy: make_sheets.py, measure.py and pen.py all import it.

Frames:
  robot  metres; origin on the table under the pan axis, x forward, y to the robot's left (the kit's frame)
  page   mm on the printed A4 landscape sheet; origin at its top-left corner as printed, u to the right, v down.
         The sheet lies with its bottom edge (v = 210) toward the robot, 84 mm in front of the base's front face, and
         centred on the arm's straight-ahead line, so that read from behind the robot it is the right way up:
         x = NEAR_X + (210 - v) / 1000, y = (148.5 - u) / 1000.

Everything measured on a sheet is expressed in its nominal robot frame: the frame in which the printed targets sit
where the layout says. A sheet placed a few mm off therefore shows up as an error of the arm relative to the sheet,
which is what a touch-off on a real workpiece measures too.
"""
import numpy as np

PAGE_W, PAGE_H = 297.0, 210.0      # mm, A4 landscape
NEAR_X = 0.110                     # robot x of the sheet's near edge: the base's front face is at x = 25.8 mm
BASE_FRONT_X = 0.0258

# Lines (robot frame, m): start, end, the side the seam's second plate is on (n_v: sets the torch axis on sheet W).
SHEETS = dict(
    V=dict(L1=((0.18, 0.10), (0.24, 0.10), (0, -1)),          # radial
           L2=((0.29, 0.03), (0.29, -0.03), (-1, 0)),          # far, across
           L3=((0.185, -0.03), (0.185, 0.03), (1, 0)),         # near, across (as near as a vertical pen reaches)
           L4=((0.20, -0.05), (0.24, -0.09), (-1, -1))),       # diagonal
    W=dict(S1=((0.17, 0.08), (0.23, 0.08), (0, -1)),           # the seam test's S1 and S3 positions; S2 15 mm
           S2=((0.27, 0.03), (0.27, -0.03), (-1, 0)),          # nearer than its 0.285: there the start cross needs the
                                                               # wrist flex past the kit's 3.5 deg margin inside the
                                                               # owner's calibrated range (pen_kin check, 22 Dec)
           S3=((0.135, -0.03), (0.135, 0.03), (1, 0))))
CORNERS_V = [(0.175, -0.13), (0.305, -0.13), (0.305, 0.13), (0.175, 0.13)]
CROSS_GAP = 0.006                  # a cross 6 mm beyond each end of every line
COPY_OFF = 0.012                   # round 2 draws a corrected copy this far to one side ...
COPY_SIDE = dict(V=dict(L1=1, L2=1, L3=1, L4=1), W=dict(S1=1, S2=-1, S3=1))   # ... on this side (n = t turned +90)
STROKE_HALF = 0.004                # a drawn cross: two 8 mm strokes
TARGET_HALF = 0.005                # a printed cross: two 10 mm arms
DRIFT = dict(V=('corner1', 'corner3'), W=('S1.start', 'S3.end'))   # redrawn as an x in round 2 (slip check)

# Markers: ArUco DICT_4X4_50 (as the kit's marker page; other ids, so the two can lie on the table together).
ARUCO_DICT = 'DICT_4X4_50'
MARKER_MM = 18.0
MARKER_IDS = dict(V=(40, 41, 42, 43), W=(44, 45, 46, 47))
# top-left corner (u, v) of each, in id order. The top two sit well in from the corners: sheet V's top corner crosses
# are 11 mm from where they were first put, and a round-1 cross drawn a few mm off ran into one and spoiled it
# (measure_test seed 102).
MARKER_AT = ((60.0, 8.0), (219.0, 8.0), (8.0, 184.0), (271.0, 184.0))
RULER = dict(u=9.0, v0=30.0, v1=130.0)                                  # the 100 mm ruler, along the left edge
# the touch-off spots (page mm; far from the base, then near): blank paper at least 16 mm from every target and copy
# and 20 mm from the edges (tape), spanning the sheet's reach, where the pen can come down with the sheet's own axis
# from above the paper to below where it draws (pen.py probe_poses, the owner's joint ranges). pen.py lowers the pen
# there step by step before round 1 (it leaves a dot).
PROBES = dict(V=((90.0, 22.0), (204.0, 154.0)), W=((210.0, 40.0), (90.0, 187.0)))


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def perp(t):
    """t turned +90 deg (toward the robot's left of travel)."""
    return np.array([-t[1], t[0]])


def page_of(xy):
    """Robot frame (m) -> page (mm). Works on (2,) or (n, 2)."""
    xy = np.asarray(xy, float)
    return np.stack([148.5 - 1000 * xy[..., 1], PAGE_H - 1000 * (xy[..., 0] - NEAR_X)], -1)


def robot_of(uv):
    """Page (mm) -> robot frame (m)."""
    uv = np.asarray(uv, float)
    return np.stack([NEAR_X + (PAGE_H - uv[..., 1]) / 1000, (148.5 - uv[..., 0]) / 1000], -1)


def page_vec(dxy):
    """A displacement in the robot frame (m) as one on the page (mm)."""
    dxy = np.asarray(dxy, float)
    return np.stack([-1000 * dxy[..., 1], -1000 * dxy[..., 0]], -1)


def robot_vec(duv):
    duv = np.asarray(duv, float)
    return np.stack([-duv[..., 1] / 1000, -duv[..., 0] / 1000], -1)


def lines(sheet, copy=False):
    """The sheet's lines (round 1), or with copy=True their round-2 copies, as dicts: name, sheet, p0, p1 (m), t, n
    (unit vectors: along, and t turned +90), n_v, copy."""
    out = []
    for name, (p0, p1, nv) in SHEETS[sheet].items():
        p0, p1 = np.array(p0, float), np.array(p1, float)
        t = unit(p1 - p0)
        n = perp(t)
        off = COPY_OFF * COPY_SIDE[sheet][name] if copy else 0.0
        out.append(dict(name=name + ('c' if copy else ''), base=name, sheet=sheet, p0=p0 + off * n, p1=p1 + off * n,
                        t=t, n=n, n_v=unit(nv), copy=copy))
    return out


def crosses(sheet):
    """The round-1 crosses: dicts name, P (m), t (the direction of its first stroke), line (the line's name or None)."""
    out = []
    for ln in lines(sheet):
        out.append(dict(name=f'{ln["name"]}.start', P=ln['p0'] - CROSS_GAP * ln['t'], t=ln['t'], line=ln['name']))
        out.append(dict(name=f'{ln["name"]}.end', P=ln['p1'] + CROSS_GAP * ln['t'], t=ln['t'], line=ln['name']))
    if sheet == 'V':
        out += [dict(name=f'corner{i + 1}', P=np.array(p, float), t=np.array([1.0, 0.0]), line=None)
                for i, p in enumerate(CORNERS_V)]
    return out


def cross_by_name(sheet, name):
    return {c['name']: c for c in crosses(sheet)}[name]


def strokes(P, t, kind='+', half=STROKE_HALF):
    """A cross's two strokes [(a, b), (a, b)] (m): '+' along t and across it, 'x' at 45 deg to those."""
    t = unit(t)
    if kind == 'x':
        t = unit(t + perp(t))
    n = perp(t)
    P = np.asarray(P, float)
    return [(P - half * t, P + half * t), (P - half * n, P + half * n)]


def marker_corners(sheet):
    """{id: 4 x 2 page corners (mm)} in ArUco's order: top-left, top-right, bottom-right, bottom-left as printed."""
    out = {}
    for mid, (u, v) in zip(MARKER_IDS[sheet], MARKER_AT):
        s = MARKER_MM
        out[mid] = np.array([[u, v], [u + s, v], [u + s, v + s], [u, v + s]], float)
    return out


def sheet_of_marker(mid):
    for sh, ids in MARKER_IDS.items():
        if mid in ids:
            return sh
    return None


# ------------------------------------------------------------------------------------------------ corrections
def fit_rigid(P, D):
    """Least-squares rotation + translation taking P (n x 2) to D. Returns f(p)."""
    P, D = np.asarray(P, float), np.asarray(D, float)
    cp, cd = P.mean(0), D.mean(0)
    H = (P - cp).T @ (D - cd)
    U, _, Vt = np.linalg.svd(H)
    Rm = Vt.T @ U.T
    if np.linalg.det(Rm) < 0:
        Vt[-1] *= -1
        Rm = Vt.T @ U.T
    return lambda p: (np.asarray(p, float) - cp) @ Rm.T + cd


def fit_quad(P, D, x0=0.21):
    """A quadratic map p -> p + c(p) fitted to the pairs (needs 6 or more)."""
    def feats(p):
        p = np.atleast_2d(p)
        x, y = p[:, 0] - x0, p[:, 1]
        return np.c_[np.ones_like(x), x, y, x * x, x * y, y * y]
    C, *_ = np.linalg.lstsq(feats(P), np.asarray(D, float) - np.asarray(P, float), rcond=None)
    return lambda p: np.atleast_2d(p) + feats(p) @ C


def fit_two(p0, p1, d0, d1):
    """Similarity (rotation, scale, translation) taking p0 -> d0 and p1 -> d1. Returns (f, f_inverse)."""
    p0, p1, d0, d1 = (np.asarray(x, float) for x in (p0, p1, d0, d1))
    z = complex(*(d1 - d0)) / complex(*(p1 - p0))

    def f(p):
        p = np.asarray(p, float)
        w = (p[..., 0] - p0[0] + 1j * (p[..., 1] - p0[1])) * z
        return np.stack([d0[0] + w.real, d0[1] + w.imag], -1)

    def finv(d):
        d = np.asarray(d, float)
        w = (d[..., 0] - d0[0] + 1j * (d[..., 1] - d0[1])) / z
        return np.stack([p0[0] + w.real, p0[1] + w.imag], -1)
    return f, finv


def corrections(sheet, drawn):
    """The corrections the plan compares, from the measured crosses. drawn: {cross name: drawn centre (m, nominal
    robot frame)}. Returns {line name: {method: f}} where f maps a commanded point to where the arm is predicted to
    draw it (f(p) - p is the predicted error), for method in rigid, one_point, two_point and (sheet V) map; plus
    '_inverse': {line name: g} with g the two-point inverse (the command that draws at a given point)."""
    cr = {c['name']: c for c in crosses(sheet)}
    have = [n for n in cr if n in drawn and drawn[n] is not None]
    out, inv = {}, {}
    rigid = None
    if len(have) >= 2:
        rigid = fit_rigid([cr[n]['P'] for n in have], [drawn[n] for n in have])
    for ln in lines(sheet):
        nm = ln['name']
        m = {}
        if rigid is not None:
            m['rigid'] = rigid
        s, e = f'{nm}.start', f'{nm}.end'
        if s in have:
            d = np.asarray(drawn[s]) - cr[s]['P']
            m['one_point'] = (lambda d: lambda p: np.asarray(p, float) + d)(d)
        if s in have and e in have:
            f, g = fit_two(cr[s]['P'], cr[e]['P'], drawn[s], drawn[e])
            m['two_point'] = f
            inv[nm] = g
        if sheet == 'V':
            others = [n for n in have if not n.startswith(nm + '.')]
            if len(others) >= 6:
                m['map'] = fit_quad([cr[n]['P'] for n in others], [drawn[n] for n in others])
        out[nm] = m
    out['_inverse'] = inv
    return out
