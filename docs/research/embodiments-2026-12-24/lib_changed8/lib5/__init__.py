"""Action library v4 (milestone 4): library v3.2 plus generic primitives, on top of library v2 (so101-viz
`v2d_demo/actions2`, used unchanged).

v2 left geometry to the task program: finding parts in the point cloud, choosing grasp azimuths, heights and
reference points, and making sure the later poses are reachable with the grasp. The models that wrote v2 programs
failed mostly there (PLAN.md). v3 moves that into the library:

- `see(r)` classifies what the camera sees into typed parts (tray, cup with rim and handle, lid with knob, board,
  block) with their measurements;
- a `Place` says where a part goes (`place_in`, `place_at`) and with what orientation goal;
- `pick_for(r, part, place)` searches the grasp so that every pose of that place is reachable with it, keeps the
  jaws clear of handles, and retries from the other side after looking again;
- `put(r, held, place)` carries, checks the part is still held, lowers, waits and lets go.

v3.2 (milestone 3, grown on pour and slot): every Part has the same flat attributes (records read as dicts and as
attributes); orientation goals by a part's long axis; impossible requests raise errors that say what to do; a
pour (`pour_plan`, `pour_into`) and a slot insertion (`place_in_slot`), ported from the v2 reference programs.

v4 (milestone 4, grown on all five dev tasks): see() drops the robot's own points; two kinds named by their
geometry, `disc` (a flat round part) and `rack` (a row of thin parallel walls on a base, with the gaps between
them); an edge pinch (`at='edge'`); `reorient` (turn the held part about a horizontal axis through a pivot);
`look_held` (measure the part hanging in the jaws); `place_in_gap` (a thin part into a gap between walls); every
public function checks its arguments and says what to pass.

v5 (milestone 5, grown on all eight dev tasks): the interface explains itself: unit-like arguments are checked
against their documented unit and usual range (the error names the likely slip); a part keeps its id from look to
look (`==`, `exclude=` and `near=` work with parts of an earlier look); every refusal comes with a `.detail` (which
pose or constraint failed, by how much). New geometry: box-like parts' faces (`part.box`, face-square grasps,
orient=('faces', az)), openings in a part's top (`openings`), things sticking out of a part's side (`protrusions`),
and `slide` (pull or push a grasped knob along a line).

Everything from actions2 (and v1) stays available. See API_v5.md.

    from lib5 import *
"""
import json as _json
import os as _os
import weakref as _weakref

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from actions2 import *                       # noqa: F401,F403
from actions2 import __all__ as _V2_ALL
from actions2.skills import point, _as_pose
from actions.robot import TCP_LOCAL

VIEW = (-0.10, 0.40, -0.30, 0.30)   # the table area the fixed camera sees (x0, x1, y0, y1), m
Z_CUT = 0.10                        # points above this are ignored by see(): the folded arm can sit above parts
HANDLE_OUT = 0.006                  # a handle's points lie at least this far outside a cup's outer wall
TRAY_MAX_TOP, TRAY_MIN_LEN = 0.045, 0.09
TRAY_MIN_W = 0.04                   # v5: a tray (a container) is at least this wide (a lying pen 9 cm long is a block)
STANDS = 0.03                       # a part reaches down to within this of the table; higher ones hang (the arm)
LID_T = 0.004                       # default lid plate thickness (a lid's reference point is its underside)
RIM_R = (0.012, 0.075)              # rim radii (wall middle) a cup, bowl or pot can have
RIM_CIRC = 0.6                      # share of the top band's points within 4 mm of the rim circle (round, not square)


# ---------------------------------------------------------------------- parts
class Rec(dict):
    """A record that reads both ways: rec['slot'] and rec.slot."""

    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(f"this record has no field '{k}'; its fields are: {', '.join(sorted(self))}") from None


def _rec(d):
    return None if d is None else Rec(d)


PART_FIELDS = ('kind', 'center', 'top', 'length', 'width', 'axis', 'az', 'normal', 'radius', 'n', 'P', 'rim', 'handle',
               'knob', 'board', 'inside', 'disc', 'rack', 'slot', 'gap', 'box', 'id', 'xyz')
KINDS = ('board', 'rack', 'cup', 'lid', 'disc', 'tray', 'block')


@dataclass(eq=False)
class Part:
    """One thing on the table, as the camera sees it. Lengths in m, angles in rad, xy in the robot's frame."""
    kind: str                       # 'board' | 'rack' | 'cup' | 'lid' | 'disc' | 'tray' | 'block'
    center: np.ndarray              # xy: cup = rim centre, lid = knob centre, tray = middle of its inside
    top: float                      # height of its top (cup: rim height)
    length: float                   # spread along `axis` (2nd-98th percentile)
    width: float                    # spread across it
    axis: np.ndarray                # xy unit vector of the longest spread
    n: int                          # camera points
    P: np.ndarray = field(repr=False, default=None)
    rim: Optional[dict] = None      # cup: center, radius (wall middle), outer, height
    handle: Optional[dict] = None   # cup: az (direction from the cup's centre), reach (beyond the outer wall), n
    knob: Optional[dict] = None     # lid: center, radius, top, base_top (the plate's top), base_radius
    board: Optional[dict] = None    # board: find_boards entry (axis, normal, gap, slot, ...)
    inside: Optional[dict] = None   # tray: center (xy), size (xy extent of its walls' top band)
    disc: Optional[dict] = None     # disc: center, radius, inner_radius, brim, top, profile
    rack: Optional[dict] = None     # rack: center, u, v, length, width, wall_top, floor, fin_top, pitch, slots, ...
    box: Optional[dict] = None      # v5, a block with straight sides: center, yaw (a face's normal), size, sym, rect
    id: int = 0                     # v5: the same thing keeps its id from look to look (see())
    on: Optional[object] = None     # v5: the Part this one stands on (a stack seen as one blob, split by see())

    def __post_init__(self):
        for k in ('rim', 'handle', 'knob', 'board', 'inside', 'disc', 'rack', 'box'):
            setattr(self, k, _rec(getattr(self, k)))

    def __eq__(self, other):                  # v5: the same thing (by id), also across looks
        return isinstance(other, Part) and other.id == self.id

    def __hash__(self):
        return hash(('Part', self.id))

    @property
    def xyz(self):
        """xyz of the middle of its top: np.r_[center, top] (center is xy only)."""
        return np.r_[np.asarray(self.center, float)[:2], float(self.top)]

    def __iter__(self):
        raise TypeError('a Part is one part, not a list of parts: use scene.all(kind) for a list, '
                        'scene.find(kind) for one')

    def __getattr__(self, k):                 # only for names that are not attributes
        raise AttributeError(f"a Part has no attribute '{k}'. Every Part has: {', '.join(PART_FIELDS)} "
                             f"(None where it does not apply)")

    @property
    def az(self):
        """Azimuth (rad) of the part's long axis, in (-pi/2, pi/2] (an axis has no sign)."""
        a = float(np.arctan2(self.axis[1], self.axis[0]))
        return a - np.pi if a > np.pi / 2 else (a + np.pi if a <= -np.pi / 2 else a)

    @property
    def normal(self):
        """xy unit vector across the long axis (a board's face normal)."""
        if self.board is not None and self.board.get('normal') is not None:
            return np.asarray(self.board['normal'], float)
        return np.array([-self.axis[1], self.axis[0]])

    @property
    def slot(self):
        """Board: xy of the slot seen in its top edge, else None."""
        if self.board is None or self.board.get('slot') is None:
            return None
        return np.asarray(self.board['slot'], float)

    @property
    def gap(self):
        """Board: width (m) of the widest gap in its top edge, else None."""
        return None if self.board is None else self.board.get('gap')

    @property
    def radius(self):
        """Outer radius for a cup, plate radius for a lid, half the width otherwise."""
        if self.rim is not None:
            return float(self.rim['outer'])
        if self.knob is not None:
            return float(self.knob['base_radius'])
        if self.disc is not None:
            return float(self.disc['radius'])
        return self.width / 2

    def summary(self):
        s = dict(id=self.id, kind=self.kind, center=np.round(self.center, 4), top=round(self.top, 4),
                 length=round(self.length, 4), width=round(self.width, 4), n=self.n)
        if self.on is not None:
            s['on'] = self.on.id
        if self.rim is not None:
            s['outer_r'] = round(float(self.rim['outer']), 4)
            s['circ'] = round(float(self.rim.get('circ', 1.0)), 2)
        if self.handle is not None:
            s['handle_deg'] = round(float(np.degrees(self.handle['az'])), 1)
            s['handle_reach'] = round(float(self.handle['reach']), 4)
        if self.knob is not None:
            s.update(knob_r=round(float(self.knob['radius']), 4), plate_top=round(float(self.knob['base_top']), 4),
                     plate_r=round(float(self.knob['base_radius']), 4))
        if self.inside is not None:
            s['inside_size'] = np.round(self.inside['size'], 3)
        if self.board is not None:
            s['slot'] = None if self.slot is None else np.round(self.slot, 4)
            s['gap'] = None if self.gap is None else round(float(self.gap), 4)
            s['az_deg'] = round(float(np.degrees(self.az)), 1)
        if self.disc is not None:
            s.update(radius=round(float(self.disc['radius']), 4), inner_r=round(float(self.disc['inner_radius']), 4),
                     brim_top=round(float(self.disc['top']), 4))
        if self.rack is not None:
            k = self.rack
            s.update(n_slots=len(k['slots']), free=list(k['free']), pitch=round(float(k['pitch']), 4),
                     row_deg=round(float(np.degrees(np.arctan2(k['u'][1], k['u'][0]))), 1),
                     wall_top=round(float(k['wall_top']), 4), floor=round(float(k['floor']), 4),
                     fin_top=round(float(k['fin_top']), 4))
        if self.box is not None:
            s.update(shape=self.box['shape'], face_deg=round(float(np.degrees(self.box['yaw'])), 1),
                     sym_deg=int(self.box['sym_deg']))
        return s


class Scene:
    """What one look saw: `parts` (largest first), the raw points `P` and the image `rgb`."""

    def __init__(self, parts, P, rgb):
        self.parts, self.P, self.rgb = parts, P, rgb

    def all(self, kind=None):
        if kind is not None and kind not in KINDS:
            raise ValueError(f"kind {kind!r} is not a kind see() gives; kinds: {', '.join(KINDS)} (see() names "
                             f"parts by shape only: a cube, a cabinet or a marker is a 'block')")
        return [p for p in self.parts if kind is None or p.kind == kind]

    def find(self, kind=None, near=None, within=None, exclude=()):
        """The largest part of that kind (any kind if None), or the nearest one to `near` (xy, or a Part) within
        `within` m. None if there is none. exclude: parts (of this look or an earlier one: a part keeps its id while
        it stays where it was) not to return."""
        if isinstance(exclude, Part):
            exclude = [exclude]
        ex = set()
        for e in exclude:
            if not isinstance(e, Part):
                raise TypeError(f'exclude: a list of Parts, got a {type(e).__name__} in it')
            ex.add(e.id)
        c = [p for p in self.all(kind) if p.id not in ex]
        if near is not None:
            near = np.asarray(near.center, float) if isinstance(near, Part) else _xy(near, 'near')
            if within is not None:
                within = _num(within, 'within', 0.0, 0.5, 'm', '0.01-0.1')
            c = [p for p in c if within is None or np.linalg.norm(p.center - near) <= within]
            c.sort(key=lambda p: np.linalg.norm(p.center - near))
        return c[0] if c else None

    def get(self, part):
        """The same thing as `part` (a Part from an earlier look) in this look, or None (moved, or not seen)."""
        _part(part, 'part')
        return next((p for p in self.parts if p.id == part.id), None)


def _handle(o, rim):
    v = o['P'][:, :2] - rim['center']
    d = np.linalg.norm(v, axis=1)
    out = d > rim['outer'] + HANDLE_OUT
    if out.sum() < 15:
        return None
    u = (v[out] / d[out, None]).sum(0)
    return dict(az=float(np.arctan2(u[1], u[0])), reach=float(np.percentile(d[out], 95) - rim['outer']),
                n=int(out.sum()))


def _rim(r, P):
    """A circular rim through the object's top band, with the share of the band's points on it (circularity)."""
    rim = fit_rim(P, r.rng, RIM_R)
    if rim is None:
        return None
    top = np.percentile(P[:, 2], 98)
    band = P[P[:, 2] > top - 0.006]
    d = np.abs(np.linalg.norm(band[:, :2] - rim['center'], axis=1) - rim['radius'])
    rim['circ'] = float(np.mean(d < 0.004))
    return rim


BOX_BAND = 0.0025         # a block's top face: its points within this of the top's median height (m); a wider
                          # band lets depth noise along the slanted view stretch the face (calibration on 80 blocks:
                          # 4 mm: sides up to +4.1 mm, 3 not square; 2.5 mm: up to +2.7 mm, all square)
TOP_BAND = 0.004          # the band for the top's height, and for openings (a hole's bevel counts as surface)
BOX_Q = 1.0               # percentile trimmed off each side of the top face's extent (noise), corrected for
ROUND_RATIO = 1.18        # a top face whose bounding area changes less than this with direction is round
SQUARE_TOL = 0.15         # sides within this fraction (and 3 mm) of each other: a square top
BOARD_TALL = 1.8          # v5: a board stands on its edge: its top at least this many times its width (a lying
                          # marker passed the kit's top-edge test in one of three drawer scenes)


def _top_band(P, band=BOX_BAND):
    """The points of the top face and its height: the median of the band around the highest points' median
    (that median alone sits in the upper half of the depth noise: +1.9 mm on the tower's blocks)."""
    z = P[:, 2]
    zt = float(np.median(z[z >= np.percentile(z, 80)]))
    for _ in range(2):
        zt = float(np.median(z[np.abs(z - zt) < TOP_BAND]))
    return P[np.abs(z - zt) < band], zt


def _rect_fit(P2, step_deg=0.5, q=BOX_Q):
    """Smallest-area rectangle (percentile extents) over directions in [0, 90) deg: (theta, (a0, a1, b0, b1),
    max/min area over the directions)."""
    ths = np.radians(np.arange(0.0, 90.0, step_deg))
    A = P2 @ np.c_[np.cos(ths), np.sin(ths)].T
    B = P2 @ np.c_[-np.sin(ths), np.cos(ths)].T
    a0, a1 = np.percentile(A, [q, 100 - q], axis=0)
    b0, b1 = np.percentile(B, [q, 100 - q], axis=0)
    area = (a1 - a0) * (b1 - b0)
    i = int(np.argmin(area))
    return float(ths[i]), (float(a0[i]), float(a1[i]), float(b0[i]), float(b1[i])), float(area.max() / area[i])


def _box(P):
    """The top face of a block: a rectangle (or a circle) fitted to the points of its top. None if too few."""
    band, zt = _top_band(P)
    if len(band) < 40:
        return None
    th, (a0, a1, b0, b1), ratio = _rect_fit(band[:, :2])
    k = 1.0 - 2 * BOX_Q / 100
    la, lb = (a1 - a0) / k, (b1 - b0) / k
    u = np.array([np.cos(th), np.sin(th)])
    v = np.array([-u[1], u[0]])
    c = u * (a0 + a1) / 2 + v * (b0 + b1) / 2
    if lb > la:
        la, lb, u, v = lb, la, v, -u
    yaw = float(np.arctan2(u[1], u[0]))
    if ratio < ROUND_RATIO:
        d = float(np.sqrt(la * lb))
        shape, sym, yaw, size = 'round', 0, 0.0, (d, d)
    else:
        square = la - lb < max(0.003, SQUARE_TOL * lb)
        shape, sym = ('square', 90) if square else ('rect', 180)
        per = np.pi / 2 if square else np.pi
        yaw = float((yaw + per / 2) % per - per / 2)
        size = (float(la), float(lb))
    corners = np.array([c + su * u * la / 2 + sv * v * lb / 2 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    return dict(center=c, yaw=yaw, size=np.asarray(size), sym_deg=sym, shape=shape, top=zt, u=u, v=v,
                corners=corners, n_top=int(len(band)))


STACK_STEP = 0.006        # v5: a second face at least this far below the top face, showing beyond at least two sides
STACK_RING = 0.0015       # of the top face's outline (by this; the upper part hides it on the sides away from the
STACK_MIN = 20            # camera), is a part the top one stands on. A side counts with this many points beyond it,
STACK_ALONG = 0.5         # spread along at least this fraction of the side (a knob covers a sixth of a cabinet's
STACK_OUT = 0.003         # front), and reaching this far out (a lying cylinder's flank reaches 2.3 mm)
STACK_FLAT = 0.25         # ... and level: its height changes less than this per m away from the top face (a lying
                          # cylinder's flanks fall away at 0.5-1)


def _blob(P):
    c = np.median(P[:, :2], axis=0)
    X = P[:, :2] - c
    w, V = np.linalg.eigh(X.T @ X / max(1, len(X)))
    a = V[:, 1]
    u, v = X @ a, X @ np.array([-a[1], a[0]])
    return dict(center=c, top=float(np.percentile(P[:, 2], 97)), axis=a,
                length=float(np.percentile(u, 98) - np.percentile(u, 2)),
                width=float(np.percentile(v, 98) - np.percentile(v, 2)), n=int(len(P)), P=P)


def _split_stack(o):
    """A block standing on another, seen as one blob: (upper blob, lower blob), or None."""
    P = o['P']
    band, zt = _top_band(P)
    if len(band) < 40:
        return None
    th, (a0, a1, b0, b1), _ = _rect_fit(band[:, :2])
    u = np.array([np.cos(th), np.sin(th)])
    v = np.array([-u[1], u[0]])
    A, B = P[:, :2] @ u, P[:, :2] @ v
    m = STACK_RING
    outside = (A < a0 - m) | (A > a1 + m) | (B < b0 - m) | (B > b1 + m)
    low = P[outside & (P[:, 2] < zt - STACK_STEP) & (P[:, 2] > PROT_LOW)]
    if len(low) < 2 * STACK_MIN:
        return None
    h, e = np.histogram(low[:, 2], bins=np.arange(PROT_LOW, zt - STACK_STEP + 0.001, 0.001))
    if not len(h) or h.max() < STACK_MIN:
        return None
    z2 = float(e[int(np.argmax(h))] + 0.0005)
    sel = np.abs(low[:, 2] - z2) < BOX_BAND
    z2 = float(np.median(low[sel, 2]))
    if z2 > zt - STACK_STEP:
        return None
    face = low[np.abs(low[:, 2] - z2) < BOX_BAND]
    fa, fb = face[:, :2] @ u, face[:, :2] @ v
    beyond = np.maximum.reduce([a0 - fa, fa - a1, b0 - fb, fb - b1])
    if np.ptp(beyond) > 0.002 and len(face) >= 20:
        slope = float(np.polyfit(beyond, face[:, 2], 1)[0])
        if abs(slope) > STACK_FLAT:                   # it falls away from the top face: a curved side, no face
            return None
    sides = 0
    for out_, along, length in ((a0 - fa, fb, b1 - b0), (fa - a1, fb, b1 - b0), (b0 - fb, fa, a1 - a0),
                                (fb - b1, fa, a1 - a0)):
        k_ = out_ > m
        if (k_.sum() >= STACK_MIN and np.ptp(along[k_]) >= STACK_ALONG * length
                and np.percentile(out_[k_], 95) >= STACK_OUT):
            sides += 1
    if sides < 2:                                     # one side only: a knob, a handle, a part beside it
        return None
    up = (~outside) & (P[:, 2] > z2 + 0.003)
    if up.sum() < 40 or (~up).sum() < 40:
        return None
    return _blob(P[up]), _blob(P[~up])


def _classify_all(r, o, boards, depth=0, under=False):
    """_classify, and a block that is a stack (one part standing on another) split into its parts, top first.
    under: the part under a stack is a block (its top face, partly hidden, could read as a rim)."""
    p = _as_block(o) if under else _classify(r, o, boards)
    if p.kind != 'block' or depth >= 3:
        return [p]
    sp = _split_stack(o)
    if sp is None:
        return [p]
    upper = _classify_all(r, sp[0], boards, depth + 1)
    lower = _classify_all(r, sp[1], boards, depth + 1, under=True)
    upper[-1].on = lower[0]
    return upper + lower


def _as_block(o):
    base = dict(center=np.asarray(o['center'], float), top=float(o['top']), length=float(o['length']),
                width=float(o['width']), axis=np.asarray(o['axis'], float), n=int(o['n']), P=o['P'])
    bx = _box(o['P'])
    if bx is not None:
        base.update(center=np.asarray(bx['center'], float), top=float(bx['top']), length=float(bx['size'][0]),
                    width=float(bx['size'][1]), axis=np.asarray(bx['u'], float))
    return Part('block', box=bx, **base)


def _classify(r, o, boards):
    base = dict(center=np.asarray(o['center'], float), top=float(o['top']), length=float(o['length']),
                width=float(o['width']), axis=np.asarray(o['axis'], float), n=int(o['n']), P=o['P'])
    for b in boards:
        if base['top'] < BOARD_TALL * base['width']:
            break                                    # v5: too low for its width to stand on an edge
        if np.linalg.norm(np.asarray(b['center'])[:2] - base['center']) < 0.02:
            # a board's geometry from the board finder (its top edge), which is more exact than the blob's
            base.update(center=np.asarray(b['center'], float)[:2], top=float(b['top']), length=float(b['length']),
                        axis=np.asarray(b['axis'], float)[:2], n=int(b.get('n', base['n'])))
            return Part('board', board=b, **base)
    rk = _rack(o)
    if rk is not None:
        base['center'] = np.asarray(rk['center'], float)
        base['top'] = float(rk['wall_top'])
        base['axis'] = np.asarray(rk['u'], float)
        base['length'], base['width'] = float(rk['length']), float(rk['width'])
        return Part('rack', rack=rk, **base)
    rim = _rim(r, o['P'])
    if rim is not None and rim['circ'] >= RIM_CIRC:
        inner = o['P'][np.linalg.norm(o['P'][:, :2] - rim['center'], axis=1) < 0.6 * rim['radius']]
        if len(inner) < 10 or np.median(inner[:, 2]) < rim['height'] - 0.01:     # hollow: a cup, bowl or pot
            base['center'] = np.asarray(rim['center'], float)
            base['top'] = float(rim['height'])
            return Part('cup', rim=rim, handle=_handle(o, rim), **base)
    k = top_feature(o['P'], min_rise=0.008, r_range=(0.006, 0.02))
    if k is not None and k['base_radius'] > 2 * k['radius']:
        base['center'] = np.asarray(k['center'], float)
        return Part('lid', knob=k, **base)
    dk = _disc(o)
    if dk is not None:
        base['center'] = np.asarray(dk['center'], float)
        base['top'] = float(dk['top'])
        return Part('disc', disc=dk, **base)
    if base['top'] < TRAY_MAX_TOP and base['length'] > TRAY_MIN_LEN and base['width'] > TRAY_MIN_W:
        band = o['P'][o['P'][:, 2] > base['top'] - 0.006]
        lo, hi = np.percentile(band[:, :2], 2, axis=0), np.percentile(band[:, :2], 98, axis=0)
        base['center'] = (lo + hi) / 2
        return Part('tray', inside=dict(center=(lo + hi) / 2, size=hi - lo), **base)
    return _as_block(o)                               # v5: a block's top face (its sides, its true size)


def see(r, roi=VIEW, z_cut=Z_CUT, show=True):
    """Look and classify. Needs: the arm folded out of the camera's view (r.home() or after let_go).
    Returns a Scene; logs a 'see' event with every part's summary. A part's kind comes from its shape only:
    - tray: low (top < 4.5 cm) and long (> 9 cm), e.g. a basket; `inside` = middle and extent of its walls;
    - cup: a circular rim with a hollow inside; `handle` if points stick out of the wall (its direction and reach);
    - lid: a knob at least 8 mm above a plate more than twice the knob's radius;
    - board: a thin board standing on an edge (see find_boards); block: anything else;
    - rack (v4): a base with a row of evenly spaced thin parallel walls (fins) and the gaps (slots) between them;
    - disc (v4): a flat round part (top under 3 cm, 6-17 cm across, a round outline), e.g. a plate or a saucer.
    v4: the robot's own points are dropped first (when the arm is folded at home). Things that do not reach down
    to the table are skipped. Scene.P_all keeps every point seen (above z_cut too), without the robot's."""
    rgb, P = r.look(roi)
    P, n_robot = drop_robot(r, P)
    P_all = P
    P = P[P[:, 2] < z_cut]
    boards = find_boards(P) or []
    objs = objects(P)
    standing = [o for o in objs if np.percentile(o['P'][:, 2], 2) < STANDS]
    parts = [q for o in standing for q in _classify_all(r, o, boards)]
    _match_ids(r, parts)
    r.log('see', n=len(parts), parts=[p.summary() for p in parts], skipped_hanging=len(objs) - len(standing),
          robot_points_dropped=n_robot)
    if show:
        polys, texts = [], []
        for p in parts:
            rad = p.rim['outer'] if p.rim is not None else (p.knob['radius'] if p.knob is not None else 0.01)
            polys.append((circle_pts(p.center, rad, p.top), (0, 255, 0), True))
            texts.append(f'{p.kind} at ({p.center[0]:.3f}, {p.center[1]:.3f})')
        r.show(rgb, polys=polys, texts=texts)
    sc = Scene(parts, P, rgb)
    sc.P_all = P_all
    try:
        _BACKGROUND[r] = P_all              # embodiments change 1: the scene with the arm out of the view
    except TypeError:
        pass
    return sc


_BACKGROUND = _weakref.WeakKeyDictionary()   # embodiments change 1: robot -> points of the last see()
_SEEN = _weakref.WeakKeyDictionary()   # robot -> dict(t, next, prev=[(id, cells)]): the parts of earlier looks
ID_CELL = 0.005                     # footprint cells (m) for matching a part to an earlier look's
ID_OVERLAP = 0.4                    # shared cells / the larger footprint's cells: the same thing


def _cells(P):
    return set(map(tuple, np.floor(np.asarray(P)[:, :2] / ID_CELL).astype(np.int64).tolist()))


def _match_ids(r, parts):
    """Give each part the id of the earlier look's part whose footprint it overlaps most (shared cells over the
    larger footprint >= ID_OVERLAP), else a new id. Parts not seen now are remembered (they may be seen again)."""
    t = float(r.t)
    try:
        st = _SEEN.get(r)
    except TypeError:                                                      # not weakly referable: no memory
        st = None
    if st is None or t < st['t']:                                          # a new trial
        st = dict(t=t, next=1, prev=[])
    cells = [_cells(p.P) for p in parts]
    used_i, used_id = set(), set()
    mv = st.pop('moved', None)
    if mv is not None:                     # the part put() set down last: the highest part at its target now
        pid, xy = mv
        near = [i for i, p in enumerate(parts) if np.linalg.norm(np.asarray(p.center) - xy) < 0.03]
        if near:
            i = max(near, key=lambda i: parts[i].top)
            parts[i].id = pid
            used_i.add(i)
            used_id.add(pid)
        st['prev'] = [x for x in st['prev'] if x[0] != pid]          # its old place is empty
    pairs = []
    for i, cs in enumerate(cells):
        for pid, pcs in st['prev']:
            ov = len(cs & pcs) / max(1, len(cs), len(pcs))
            if ov >= ID_OVERLAP:
                pairs.append((ov, i, pid))
    for ov, i, pid in sorted(pairs, reverse=True):
        if i not in used_i and pid not in used_id:
            parts[i].id = pid
            used_i.add(i)
            used_id.add(pid)
    for i, p in enumerate(parts):
        if i not in used_i:
            p.id = st['next']
            st['next'] += 1
    now = {p.id for p in parts}
    st['prev'] = [(p.id, cs) for p, cs in zip(parts, cells)] + [x for x in st['prev'] if x[0] not in now]
    st['tops'] = [(p.id, np.asarray(p.center, float)[:2].copy(), float(p.top)) for p in parts]
    st['t'] = t
    try:
        _SEEN[r] = st
    except TypeError:
        pass


OPEN_MIN_EXTRA = 0.004              # put(): open at least this much wider than the jaws hold the part now
VIA_CLEAR = 0.035                   # come in from above: the via point's TCP this far above the tallest part near
VIA_MIN_Z = 0.088                   # ... and at least this high (the tower oracle's via height)


def _via_above(r, plan, part, own_top=False):
    """Before the grasp: if a part of the last look other than `part` (or, own_top, `part` itself: a grasp on its
    side) stands taller than the pre-grasp height, go first to above the pre-grasp at a safe height, so the swing
    from the folded arm does not sweep low over it (a two-block stack knocked down in 2 of 20 tower trials; an
    opened drawer pushed back in by the swing to its knob)."""
    if not plan.ok:
        return
    try:
        st = _SEEN.get(r)
    except TypeError:
        st = None
    tops = [] if st is None else [t for pid, xy, t in st.get('tops', []) if pid != part.id]
    if own_top:
        tops.append(float(part.box['top'] if part.box is not None else part.top))
    if not tops or max(tops) < plan.above[2] - 0.03:
        return
    z = max(VIA_MIN_Z, max(tops) + VIA_CLEAR, float(plan.above[2]))
    ok, q = r.reach(np.r_[plan.above[:2], z], plan.R, plan.q_pre)
    if ok:
        r.move_joints(q, 1.4, jaw=r.jaw(plan.gap_open))
        r.log('via_above', z_mm=round(z * 1000, 1), tallest_mm=round(max(tops) * 1000, 1))


def _moved(r, part, xy):
    """Remember that `part` was set down at xy (its id goes with it to the next look)."""
    try:
        st = _SEEN.get(r)
        if st is not None and part is not None:
            st['moved'] = (part.id, np.asarray(xy, float)[:2])
    except TypeError:
        pass


def turn_to(part, feature='handle', az=0.0):
    """The turn (rad, about the vertical, to apply while carrying) that points the part's `feature` at azimuth `az`.
    feature 'handle': a cup's handle points at az. feature 'axis': the part's long axis lies along az (either way
    round: the smaller turn). Raises ValueError, saying what to use instead, if the part has no such feature."""
    az = _angle(az, 'az')
    if feature == 'axis':
        d = float(wrap(az - part.az))
        return d - np.pi if d > np.pi / 2 else (d + np.pi if d <= -np.pi / 2 else d)
    if feature == 'handle':
        if part.handle is None:
            raise ValueError(f"orient=('handle', ...): this {part.kind} has no handle seen. Use orient=None, or "
                             f"('axis', az) to turn a part by its long axis")
        return float(wrap(az - part.handle['az']))
    if feature == 'faces':
        if part.box is None or part.box['shape'] == 'round':
            raise ValueError(f"orient=('faces', ...): this {part.kind} has no straight sides seen "
                             f"({'round top' if part.box is not None else 'no box fit'}); it needs no turn: "
                             f"use orient=None")
        per = np.radians(part.box['sym_deg'])
        return float((az - part.box['yaw'] + per / 2) % per - per / 2)
    raise ValueError(f"orient=({feature!r}, ...): unknown feature. Use ('handle', az) for a cup's handle, "
                     f"('axis', az) for a part's long axis (boards, blocks), or ('faces', az) to line up a block's "
                     f"sides with az (part.box.yaw of another block, opening.yaw of a square hole)")


def across(part):
    """The azimuth (rad) square to the part's long axis: orient=('axis', across(a)) makes the held part cross `a`."""
    a = part.az + np.pi / 2
    return a - np.pi if a > np.pi / 2 else a


# ---------------------------------------------------------------------- places
@dataclass
class Place:
    """Where a part's reference point (the middle of its underside) goes, how high it travels, what to keep clear
    of, the orientation goal, and how fast the last descent is."""
    xy: np.ndarray
    z: float                         # reference point's height when set down
    hover: float                     # reference point's height for the carry across
    clear: list = field(default_factory=list)   # [(xy, radius, top)] obstacles the carry passes over
    orient: Optional[tuple] = None   # (feature, az): e.g. ('handle', 0.0) = the handle ends pointing at +x
    footprint: bool = True           # centre body + feature together (else the body's centre) on xy
    descent_speed: float = 0.02      # m/s for the last descent
    name: str = 'place'
    loose: bool = False              # the tool may tilt up to 0.35 rad at this place (a spot on the table)
    compliant: bool = False          # v5: the last descent gives way sideways (an opening's bevel)
    pads_above: Optional[float] = None   # v5: pick_for grips this high on the part (pads above the part's bottom)
    look: bool = False               # v5: over the place, look at the hanging part and correct its offset
    open_to: Optional[float] = None  # v5: open the jaw this wide (m) to let go (default: the approach opening)

    def turn(self, part):
        return 0.0 if self.orient is None else turn_to(part, *self.orient)

    def target(self, part):
        """xy for the part's body centre: shifted so that body and feature (handle) are centred on xy together."""
        xy = np.asarray(self.xy, float)
        if self.orient is not None and self.footprint:
            f = part.handle if self.orient[0] == 'handle' else None
            if f is not None and 'reach' in f:
                xy = xy - np.array([np.cos(self.orient[1]), np.sin(self.orient[1])]) * f['reach'] / 2
        return xy

    def poses(self, part):
        """The poses of the reference point this place needs (for plan_grasp's later=): over it, then down."""
        t, xy = self.turn(part), self.target(part)
        return [pose(np.r_[xy, self.hover], t, loose=self.loose, tol=0.006 if self.loose else 0.003),
                pose(np.r_[xy, self.z], t, loose=self.loose)]


def place_in(container, part, floor=None, gap=0.002, clear_over=0.02, orient=None, footprint=True,
             descent_speed=0.02):
    """A Place inside a container part (a tray or a cup), for `part` standing upright on the container's floor.
    floor: height of the container's inside floor (default: 0.004 for a tray, i.e. a thin floor; for a cup, 0.004
      too: give the real value when the task description has it). The part's underside goes to floor + gap.
    clear_over: how far the part's underside passes above the container's top during the carry.
    orient: (feature, az) orientation goal, e.g. ('handle', 0.0); footprint: centre body + that feature."""
    _part(container, 'container')
    _part(part, 'part')
    floor = 0.004 if floor is None else _num(floor, 'floor', 0.0, 0.2, 'm', '0.002-0.01 (a container\'s inside floor)')
    gap = _num(gap, 'gap', 0.0, 0.03, 'm', '0.001-0.005')
    clear_over = _num(clear_over, 'clear_over', 0.0, 0.15, 'm', '0.01-0.04')
    descent_speed = _num(descent_speed, 'descent_speed', 0.002, 0.2, 'm/s', '0.01-0.05')
    if container.kind == 'tray':
        xy = np.asarray(container.inside['center'], float)
        rad = float(np.linalg.norm(container.inside['size']) / 2)
    elif container.kind == 'cup':
        xy = np.asarray(container.rim['center'], float)
        rad = float(container.rim['outer']) + 0.01
    else:
        raise ValueError(f'place_in: a {container.kind} is not a container (tray or cup)')
    return Place(xy, floor + gap, float(container.top) + float(clear_over), [(xy, rad, float(container.top))],
                 orient, footprint, float(descent_speed), f'in {container.kind}')


def place_at(xy, z=0.0, hover=None, clear=(), orient=None, gap=0.002, descent_speed=0.02, open_to=None):
    """A Place at a point on a surface of height z (default the table): the underside goes to z + gap.
    hover: the carry's height for the underside (default z + 4 cm); clear: obstacles [(xy, radius, top)].
    v5: open_to: how wide the jaw opens to let go (m; default the approach opening, about the part's width + 2.6
    cm): in a narrow place (between two walls) give the part's width + 0.006."""
    xy = _xy(xy, 'xy')
    z = _num(z, 'z', 0.0, 0.3, 'm', '0 (the table) to the top of what it goes on')
    gap = _num(gap, 'gap', 0.0, 0.03, 'm', '0.001-0.005')
    descent_speed = _num(descent_speed, 'descent_speed', 0.002, 0.2, 'm/s', '0.01-0.05')
    if hover is not None:
        hover = _num(hover, 'hover', z, 0.35, 'm', f'{z + 0.02:.2f}-{z + 0.08:.2f}', hint='hover is a height (m above '
                     'the table) for the part\'s underside during the carry, at least z')
    for c_ in clear:
        if len(c_) != 3:
            raise ValueError(f'clear: a list of (xy, radius, top) obstacles, got {c_!r} in it')
    if open_to is not None:
        open_to = _num(open_to, 'open_to', 0.005, MAX_GRASP_WIDTH + 0.02, 'm', "the part's width + 0.004-0.01")
    return Place(np.asarray(xy, float)[:2], float(z) + gap, float(z) + 0.04 if hover is None else float(hover),
                 list(clear), orient, True, float(descent_speed), 'at', open_to=open_to)


def place_on(base, part, depth=0.0, gap=0.0, clear_over=0.01, orient=None, descent_speed=0.02):
    """A Place on top of `base`: on a cup's rim (centred on it) or on any part's top. The held part's reference
    point (its underside) goes to base.top + gap. depth: how far the held part reaches below its reference point
    (a lid's skirt, a peg); the carry passes with the part's lowest point clear_over above the base."""
    _part(base, 'base')
    _part(part, 'part')
    depth = _num(depth, 'depth', 0.0, 0.1, 'm', '0-0.03 (a lid\'s skirt)')
    gap = _num(gap, 'gap', -0.01, 0.03, 'm', '0-0.005')
    clear_over = _num(clear_over, 'clear_over', 0.0, 0.15, 'm', '0.005-0.03')
    descent_speed = _num(descent_speed, 'descent_speed', 0.002, 0.2, 'm/s', '0.01-0.05')
    xy = np.asarray(base.rim['center'] if base.rim is not None else base.center, float)
    z = float(base.top) + float(gap)
    return Place(xy, z, float(base.top) + float(depth) + float(clear_over),
                 [(xy, float(base.radius) + 0.01, float(base.top) + float(depth))], orient, True, float(descent_speed),
                 f'on {base.kind}')


def place_aside(r, part, dist, z=0.0, scene=None, clear_r=0.0, hover=None, gap=0.002, descent_speed=0.02):
    """A Place on a free, reachable spot `dist` m from the part's centre (beside it), on a surface of height z (the
    table by default; for a part that stands on a rim or skirt, its underside's height when resting there).
    scene + clear_r: keep the spot at least clear_r from every point seen. hover: the underside's height for the
    carry (default: 3 cm above where the part's underside is now). The carry passes over where the part is now.
    Tries the directions sideways from the part first, then towards the arm's base. Returns None if no spot fits
    (the work area, 12-25 cm from the base, the gripper reachable at both the set-down and the hover height,
    the tool tilted if needed)."""
    _part(part, 'part')
    dist = _num(dist, 'dist', 0.01, 0.3, 'm', '0.05-0.12 (from the part\'s centre)')
    z = _num(z, 'z', 0.0, 0.3, 'm', '0 (the table)')
    clear_r = _num(clear_r, 'clear_r', 0.0, 0.2, 'm', '0-0.05')
    if hover is not None:
        hover = _num(hover, 'hover', 0.0, 0.35, 'm', '0.03-0.10')
    _, _, top, floor, ref, gz = _grip(part, 'auto')
    ref_z = float(ref[2])
    off = (gz if gz is not None else (floor + top) / 2) - ref_z       # gripper height above the part's reference
    hv = ref_z + 0.03 if hover is None else float(hover)
    c = np.asarray(part.center, float)[:2]
    rad = c / np.linalg.norm(c)
    tan = np.array([-rad[1], rad[0]])
    xy = None
    for dv in (tan, -tan, (tan - rad) / np.sqrt(2), (-tan - rad) / np.sqrt(2), -rad):   # sideways first
        P = None if scene is None else scene.P
        if (free_spot(r, c, dist, z + gap + off, directions=[dv], P=P, clear_r=clear_r) is not None and
                free_spot(r, c, dist, max(hv, z + 0.02) + off, directions=[dv]) is not None):
            xy = c + dist * dv
            break
    if xy is None:
        r.log('place_aside', ok=False, dist=round(float(dist), 3))
        return None
    pl = Place(np.asarray(xy, float), float(z) + gap, max(hv, float(z) + 0.02),
               [(np.asarray(part.center, float), float(part.radius) + 0.01, ref_z)], None, True, float(descent_speed),
               'aside', loose=True)
    r.log('place_aside', ok=True, xy=np.round(pl.xy, 4), dist=round(float(dist), 3))
    return pl


# ---------------------------------------------------------------------- pick for a place, put
def _grip(part, at):
    """(center, width, top, floor, ref, z) for a top-down grasp of the part."""
    if part.kind == 'cup':
        c, w, top = part.rim['center'], 2 * part.rim['outer'], part.top
        z = top - PAD_HALF_H + 0.003 if at in ('rim', 'top', 'high') else None
        return c, w, top, 0.0, np.r_[c, 0.0], z
    if part.kind == 'lid':
        k = part.knob
        return k['center'], 2 * k['radius'], k['top'], k['base_top'], np.r_[k['center'], k['base_top'] - LID_T], None
    w = min(part.length, part.width)
    if part.box is not None:
        w = float(part.box['size'][1])                # across the faces the jaws close on (a round's diameter)
    z = part.top - PAD_HALF_H + 0.003 if at in ('top', 'high') else None
    return part.center, w, part.top, 0.0, np.r_[part.center, 0.0], z


FACE_OFFSETS = (0, 10, -10)          # deg: face-square grasp azimuths tried, squarest first


def _face_cost(part):
    """plan_grasp check: the jaws' closing direction's angle from the nearest face normal costs (squarest first)."""
    per = np.radians(part.box['sym_deg'])
    base = part.box['yaw'] + (0.0 if part.box['shape'] == 'square' else np.pi / 2)

    def check(plan):
        d = abs(float((plan.az - base + per / 2) % per - per / 2))
        return True, 4.0 * d
    return check


def _azimuths(part, attempt):
    if part.box is not None and part.box['shape'] in ('square', 'rect') and part.handle is None:
        b = part.box                                   # v5: jaws square to a pair of faces
        if b['shape'] == 'square':
            ks = (0, 1, 2, 3) if attempt % 2 == 0 else (2, 3, 0, 1)
            return [b['yaw'] + k * np.pi / 2 + np.radians(o) for o in FACE_OFFSETS for k in ks]
        a = b['yaw'] + np.pi / 2                       # across the long sides (the short way)
        sides = (0, np.pi) if attempt % 2 == 0 else (np.pi, 0)
        return [a + s_ + np.radians(o) for o in FACE_OFFSETS + (20, -20) for s_ in sides]
    if part.handle is not None:                       # jaws square to the handle, so they close on the wall
        sides = (1, -1) if attempt % 2 == 0 else (-1, 1)
        return [part.handle['az'] + s * np.pi / 2 + np.radians(o) for s in sides for o in (0, 20, -20, 40, -40)]
    if part.kind in ('block', 'board') and part.length > MAX_GRASP_WIDTH:   # close across the short side
        a = float(np.arctan2(part.axis[1], part.axis[0])) + np.pi / 2
        sides = (0, np.pi) if attempt % 2 == 0 else (np.pi, 0)
        return [a + s + np.radians(o) for s in sides for o in (0, 15, -15, 30, -30)]
    return None


def _hand_room(r, part, then=None):
    """plan_grasp check (embodiments change 11): the whole hand, not only the jaws, keeps clear of what stands next to the part, as
    far as the last see() showed it: a grasp costs more the deeper the hand would go into it. then: another check, whose cost is added."""
    B = _BACKGROUND.get(r)
    if B is None or getattr(r, 'postures', None) is None:            # only a hand wider than what it grips
        return then
    B = np.asarray(B, float)
    near = B[np.linalg.norm(B[:, :2] - part.center, axis=1) < 0.20]
    own = set(map(tuple, np.floor(part.P[:, :2] / _CELL).astype(int).tolist()))
    own = {(a + i, b + j) for a, b in own for i in (-1, 0, 1) for j in (-1, 0, 1)}
    near = near[[c not in own for c in map(tuple, np.floor(near[:, :2] / _CELL).astype(int).tolist())]]
    H = _heights(near)

    def check(plan):
        ok, cost = then(plan)[:2] if then is not None else (True, 0.0)
        q = np.array(plan.q_at, float)
        q[5] = r.jaw(plan.gap_open)
        P = r.hand_points(q)
        U = _under(H, P)
        room = float((P[:, 2] - U)[U > 0].min()) if (U > 0).any() else 1.0
        return ok, cost + ROOM_COST * max(0.0, HAND_FREE - room), dict(hand_room_mm=round(1000 * min(room, 0.1), 1))
    return check


ROOM_COST = 300.0                  # per m the hand would go into something
GENTLE_N = 6.0                     # embodiments change 9: N per finger for dishes
DISHES = ('disc', 'cup')


def pick_for(r, part, place, at='auto', retries=2, roi=VIEW, ref_z=None, pads_above=None, force=None, **grab_kw):
    """Grasp `part` so that the whole of `place` is reachable with the same grasp, with retries.
    at: 'rim'/'top'/'high' (pads near the top, as a person grasping a cup at its rim) or 'mid'/'auto' (mid-height).
    The library chooses the azimuth (jaws square to a handle; across a long part's short side; else around the
    radial direction), plans every pose of `place` (and its orientation goal) for reachability, picks the grasp
    with the least wrist roll, and on a miss backs off, looks again (the part of the same kind nearest to where it
    was) and tries from the other side.
    Returns (held, None) or (None, label): 'perception' (part not found again), 'unreachable', 'grasp_miss'.
    held.plan.info has 'turn' (the carry's turn for the orientation goal) and 'target' (xy for the body).
    `place` may also be a SlotPlace (place_in_slot) or a PourPlan (pour_plan): the grasp is then chosen for that.
    Raises ValueError (with what to do instead) for a request that cannot work, e.g. an orientation goal the part
    has no feature for.
    v5: a block with straight sides is grasped square to a pair of faces (part.box); pads_above (m): the pads'
    bottom this far above the part's bottom (default: what the place needs, e.g. place_in_opening keeps the pads
    above the hole's rim). Refusals come as Why labels with a .detail.
    force (embodiments change 9): the most each finger may press with (N), on a hand that can be told; default: GENTLE_N for
    dishes (plates, cups), the hand's usual for the rest."""
    _part(part, 'part')
    if getattr(r, 'grip_limit', None) is not None:
        r.grip_limit(_num(force, 'force', 1, 100, 'N', '4-20') if force is not None else GENTLE_N if part.kind in DISHES else None)
    if place is None:
        raise TypeError('pick_for: place is None (place_aside returns None when no free spot fits: check it first)')
    if not isinstance(place, (Place, SlotPlace, PourPlan, GapPlace)):
        raise TypeError(f'pick_for: place must be a Place (place_in, place_on, place_at, place_aside), a SlotPlace, '
                        f'a PourPlan or a GapPlace, got {type(place).__name__}')
    if at not in GRIP_AT:
        raise ValueError(f"pick_for: at={at!r}; one of {', '.join(map(repr, GRIP_AT))}")
    retries = int(_num(retries, 'retries', 0, 6, 'tries', '1-3'))
    if ref_z is not None:
        ref_z = _num(ref_z, 'ref_z', -0.05, 0.3, 'm', 'a height on the part')
    if pads_above is None:
        pads_above = getattr(place, 'pads_above', None)
    if pads_above is not None:
        pads_above = _num(pads_above, 'pads_above', 0.0, 0.1, 'm', '0.005-0.02')
    for k_, (lo_, hi_, us_) in GRAB_RANGES.items():
        if grab_kw.get(k_) is not None:
            _num(grab_kw[k_], k_, lo_, hi_, 's' if k_.endswith('_s') else 'm', us_)
    state = dict(part=part, plan=None)

    def find(attempt):
        p = state['part']
        if attempt > 0:
            sc = see(r, roi=roi, show=False)
            p = sc.find(part.kind, near=p.center, within=0.04)
            if p is None:
                return 'perception'
            state['part'] = p
        if isinstance(place, (SlotPlace, PourPlan, GapPlace)):
            plan = place.plan(r, p, attempt)
            plan.info.setdefault('part_P', np.vstack([p.P, np.c_[p.P[:, :2], np.zeros(len(p.P))]]))
            plan.info['part'] = p
            state['plan'] = plan
            return plan
        if at == 'edge':
            plan = _edge_plan(r, p, attempt, later=place.poses(p))
            plan.info.update(turn=place.turn(p), target=place.target(p), height=float(p.top),
                             part_P=np.vstack([p.P, np.c_[p.P[:, :2], np.zeros(len(p.P))]]), part=p)
            state['plan'] = plan
            return plan
        turn = place.turn(p)                  # a ValueError here explains itself: it is not caught
        c, w, top, floor, ref, z = _grip(p, at)
        if pads_above is not None:
            z = float(ref[2]) + pads_above + PAD_HALF_H
        if ref_z is not None:
            ref = np.r_[ref[:2], float(ref_z)]
        later = place.poses(p)
        az_ = _azimuths(p, attempt)
        square = az_ is not None and p.box is not None and p.box['shape'] in ('square', 'rect')
        plan = plan_grasp(r, c, w, top, z=z, floor=floor, ref=ref, az=az_, later=later,
                          flip=attempt % 2 == 1, first_ok=False, check=_hand_room(r, p, _face_cost(p) if square else None),
                          **({'open_extra': 0.012} if pads_above is not None else {}))
        plan._later = [_as_pose(x) for x in later]
        if square and getattr(r, 'postures', None) is not None:      # embodiments change 13: gripped askew, the part squares up to the jaws: that much of
            per = np.radians(p.box['sym_deg'])                        # the turn to its place is done already
            turn = wrap(turn - float((plan.az - p.box['yaw'] - (0.0 if p.box['shape'] == 'square' else np.pi / 2) + per / 2) % per - per / 2))
        plan.info.update(turn=turn, target=place.target(p), height=float(top - ref[2]), part=p,
                         part_P=np.vstack([p.P, np.c_[p.P[:, :2], np.full(len(p.P), float(ref[2]))]]))
        state['plan'] = plan
        detail = None if plan.ok else _explain_grasp(r, plan, [f'over the place ({place.name}, at the carry height)',
                                                               f'down at the place ({place.name})'])
        if plan.ok:
            _via_above(r, plan, p)
        r.log('pick_for', attempt=attempt, kind=p.kind, ok=plan.ok, reason=plan.reason,
              az_deg=round(float(np.degrees(plan.az)), 1), turn_deg=round(float(np.degrees(turn)), 1), hand_room_mm=plan.info.get('hand_room_mm'),
              **({} if detail is None else dict(detail=detail)))
        return plan

    if isinstance(place, SlotPlace):
        grab_kw.setdefault('set_down', 0.001)
        grab_kw.setdefault('lift_s', 0.6)
    if isinstance(place, PourPlan):
        grab_kw.setdefault('back_up', 0.04)
    if isinstance(place, GapPlace) or at == 'edge':
        grab_kw.setdefault('set_down', 0.003)
        grab_kw.setdefault('track_max', None)
    grab_kw.setdefault('set_down', 0.002)
    if part.kind == 'lid':                   # held by its knob, the part hangs: no tracking-error judgement
        grab_kw.setdefault('track_max', None)
        grab_kw.setdefault('check_before_lift', True)
        grab_kw.setdefault('close_s', 0.4)
    held, why = pick(r, find, retries=retries, tag='pick', **grab_kw)
    if why is None:
        return held, None
    plan = state['plan']
    if why == 'perception':
        detail = (f'looked again after a miss and found no {part.kind} within 4 cm of where it was (it may have been '
                  f'pushed: see() again and pick the part from the new look)')
    elif why == 'grasp_miss':
        detail = (f'the jaw closed on nothing or the part slipped in all {retries + 1} attempts (the part may be '
                  f'heavier or smoother than the grasp allows, or the grasp off its middle: try at=\'mid\')')
    elif plan is not None and not plan.ok:
        detail = _explain_grasp(r, plan, [f'over the place ({getattr(place, "name", "")}, at the carry height)',
                                          f'down at the place ({getattr(place, "name", "")})'])
        if plan.reason == 'too_wide' and why == 'unreachable':
            why = 'too_wide'
    else:
        detail = str(why)
    r.log('refusal', what='pick_for', label=str(why), detail=detail)
    return None, Why(why, detail)


def put(r, held, place, wait=0.3, relax=False, compliant=False, search_axis=None):
    """Carry the held part over `place` (up, across at the hover height, clear of the place's obstacles), check it
    is still held, lower it at the place's descent speed, wait `wait` s, let go, rise above the part's top and fold
    the arm away.
    Returns None, or 'dropped' (no longer in the jaw after the carry).
    For a SlotPlace: carry above the slot turned across, look again, the insertion descent, release, check the
    crossing (and straighten it). Returns None or 'dropped'."""
    if isinstance(place, (SlotPlace, GapPlace)):
        return place.insert(r, held)
    if isinstance(place, PourPlan):
        raise ValueError("put(r, held, pour): to pour, call pour_into(r, held, pour); then put the cup down with "
                         "put(r, held, place_at(xy))")
    if held is None:
        raise TypeError('put: held is None: pick_for failed; check its label first (held, why = pick_for(...); '
                        'if why: return why)')
    wait = _num(wait, 'wait', 0.0, 5.0, 's', '0.2-1')
    turn, xy = held.plan.info.get('turn', 0.0), held.plan.info.get('target', place.xy)
    carry(r, held, np.r_[xy, place.hover], turn=turn, clear=place.clear)
    if not check_holding(r, held)['ok']:
        r.log('refusal', what='put', label='dropped', detail='the part was no longer in the jaw after the carry')
        return Why('dropped', 'the part was no longer in the jaw after the carry (it slipped while moving)')
    if place.look:
        _correct_held(r, held, xy, place)
    z_in = float(r.tcp()[2])                          # the hand's height over the place, before the descent
    out = lower(r, held, np.r_[xy, place.z], speed=place.descent_speed, compliant=compliant or place.compliant,
                search_axis=search_axis)
    r.log('put', place=place.name, xy=np.round(xy, 4), seated=out.get('seated'))
    if wait:
        r.hold(wait)
    h = held.plan.info.get('height')
    tcp = r.tcp()
    # leave as high as the hand came in (clear of the place's walls and obstacles), and above the part's top
    z_up = max(tcp[2] + 0.03, z_in) if h is None else max(tcp[2] + 0.03, place.z + h + PAD_HALF_H + 0.02, z_in)
    open_to = None if place.open_to is None else max(place.open_to, r.gap() + OPEN_MIN_EXTRA)   # never less than it holds
    let_go(r, held, relax=relax, to=np.r_[tcp[:2], z_up], open_to=open_to)
    _moved(r, held.plan.info.get('part'), xy)
    return None


def check_in(r, kind, place, within=0.03, roi=VIEW):
    """Look again: is a part of `kind` within `within` m of the place's xy? Logs and returns dict(ok, offset_mm)."""
    within = _num(within, 'within', 0.0, 0.2, 'm', '0.01-0.05')
    sc = see(r, roi=roi, show=False)
    p = sc.find(kind, near=place.xy, within=within)
    out = dict(ok=p is not None, offset_mm=None if p is None else round(float(np.linalg.norm(p.center - place.xy)) * 1000, 1))
    r.log('check_in', kind=kind, **out)
    return out


# ---------------------------------------------------------------------- slot insertion (from programs/v2/slot.py)
GRIP_BELOW_TOP = 0.008             # slot: TCP this far below the held board's top edge
PAD_CLEAR = 0.009                  # slot: fixed pad this far from the board face before the centring close
SHIFT_MAX, SHIFT_N_MAX = 0.009, 0.012   # second look: larger offsets along A / along B are implausible
FAR_PCT, WINDOW_MARGIN = 96, 0.006
RELEASE_OPEN = 0.010               # open the jaw to the board's thickness + this before backing off
VERIFY_ROUNDS = 2


@dataclass
class SlotPlace:
    """Insert a board-like part whose slot opens at its bottom edge into a board whose slot opens at its top edge,
    crossing it at 90 degrees, its bottom edge down to the table (made by place_in_slot)."""
    board: Part                        # the board with the slot in its top edge (it stays put)
    thickness: float                   # the boards' thickness
    align: float                       # height of the held board's bottom above its seat when lined up, m
    profile: Optional[tuple] = None    # (s, h_over_h0) of the descent, or None (minimum jerk)
    T: Optional[float] = None          # descent duration, s (default: from the align height at 2 cm/s)
    verify: bool = True                # check the crossing after the release and straighten it
    verify_deg: float = 4.0
    name: str = 'in slot'

    @property
    def xy(self):
        return self.board.slot

    def _geom(self, B):
        A = self.board
        H = 0.5 * (A.top + B.top)                                     # board height (both stand on the table)
        return A, H

    def plan(self, r, B, attempt):
        """Grip B near its top edge, off centre (clear of A), jaws across its faces; every pose of the insertion
        reachable; a clear view of B's free half at the second look; a small turn and wrist roll."""
        A, H = self._geom(B)
        if B.kind != 'board':
            raise ValueError(f'place_in_slot: the part to insert is a {B.kind}, not a board')
        t, h_al = self.thickness, self.align
        off = min(0.024, 0.35 * B.length)
        best = None
        sides = (1, -1) if attempt % 2 == 0 else (-1, 1)
        for sg in (1, -1):
            for si in sides:
                ax_new = si * A.normal                                  # B's length axis once inserted
                turn = float(wrap(np.arctan2(ax_new[1], ax_new[0]) - np.arctan2(B.axis[1], B.axis[0])))

                def visible(plan, ax_new=ax_new, turn=turn):
                    tcp_al = plan.tcp_for(np.r_[A.slot, h_al], turn)[0]
                    grip_al = tcp_al[:2] + topdown_R(plan.az + turn)[:2, 0] * t / 2
                    side = -np.sign((grip_al - A.slot) @ ax_new)
                    pts = [np.r_[A.slot + ax_new * side * w, tcp_al[2] + GRIP_BELOW_TOP]
                           for w in np.linspace(0.006, B.length / 2 - 0.004, 6)]
                    vis = r.camera_sees(plan.later_q[1], pts)
                    return True, 3 * (1 - vis) + abs(turn), dict(vis=vis, turn=turn)

                nb = B.normal
                plan = plan_grasp(r, B.center + sg * off * B.axis, t, B.top, z=B.top - GRIP_BELOW_TOP,
                                  ref=np.r_[B.center, B.top - H],
                                  az=[np.arctan2(sc * nb[1], sc * nb[0]) for sc in (1, -1)],
                                  later=[pose(np.r_[B.center, B.top - H + h_al + 0.004]),
                                         pose(np.r_[A.slot, h_al], turn), pose(np.r_[A.slot, -0.001], turn),
                                         pose(np.r_[A.slot, 0.029], turn)],
                                  check=visible, clear=PAD_CLEAR, open_extra=0.008, roll_weight=0.3, first_ok=False)
                if best is None or plan.cost < best.cost:
                    best = plan
        best.info.setdefault('turn', 0.0)
        best.info.update(target=A.slot, B=B, H=H)
        r.log('pick_for', attempt=attempt, kind=B.kind, ok=best.ok, reason=best.reason, place='in slot',
              view=round(float(best.info.get('vis', 0)), 2), turn_deg=round(float(np.degrees(best.info['turn'])), 1))
        return best

    def _second_look(self, r, B, held, H):
        A, t = self.board, self.thickness
        p_now = r.tcp()
        R2 = held.R()
        b_top = p_now[2] + GRIP_BELOW_TOP
        grip_xy = p_now[:2] + R2[:2, 0] * t / 2
        rgb, P = r.look()
        uA = (P[:, :2] - A.slot) @ A.axis
        wA = (P[:, :2] - A.slot) @ A.normal
        w_grip = (grip_xy - A.slot) @ A.normal
        reach = 0.5 * B.length + SHIFT_N_MAX + WINDOW_MARGIN
        E = P[(wA * np.sign(w_grip) < -0.003) & (np.abs(wA) < reach) & (np.abs(uA) < 0.012)
              & (P[:, 2] > A.top + 0.006) & (P[:, 2] < b_top + 0.006)]
        shift, shift_n = 0.0, 0.0
        f = -np.sign(w_grip) * A.normal
        if len(E) > 20:
            E = E[E[:, 2] > np.percentile(E[:, 2], 97) - 0.003]
            u = (E[:, :2] - A.slot) @ A.axis
            shift = float((np.percentile(u, 5) + np.percentile(u, 95)) / 2)
            shift_n = float(np.percentile((E[:, :2] - A.slot) @ f, FAR_PCT) - B.length / 2)
            if abs(shift) > SHIFT_MAX or abs(shift_n) > SHIFT_N_MAX or len(E) < 10:
                shift, shift_n = 0.0, 0.0
        r.log('aligned', n_edge_pts=int(len(E)), shift_mm=round(shift * 1000, 2), shift_n_mm=round(shift_n * 1000, 2))
        return shift, shift_n, f

    def _crossing(self, P, H):
        A, t = self.board, self.thickness
        P = P[(P[:, 2] < 0.075) & (np.abs(P[:, 2] - H) < 0.004)]
        v = (P[:, :2] - A.slot) @ A.normal
        u = (P[:, :2] - A.slot) @ A.axis
        m = (np.abs(v) > t / 2 + 0.003) & (np.abs(v) < 0.08) & (np.abs(u) < 0.004 + np.abs(v) * np.tan(np.radians(20)))
        if m.sum() < 20:
            return None
        v, u = v[m], u[m]
        keep = np.ones(len(v), bool)
        for _ in range(3):
            b, a = np.polyfit(v[keep], u[keep], 1)
            keep = np.abs(u - (a + b * v)) < 0.0015
            if keep.sum() < 20:
                return None
        e1, e2 = A.normal, A.axis
        d = (e1 + b * e2) / np.hypot(1, b)
        psi = float(np.arctan2(e1[0] * d[1] - e1[1] * d[0], e1 @ d))
        return psi, A.slot + e2 * a, int(keep.sum())

    def _straighten(self, r, H, psi, c, effort):
        A, t = self.board, self.thickness
        e1 = A.normal
        dB = np.cos(psi) * e1 + np.sin(psi) * np.array([-e1[1], e1[0]])
        nB = np.array([-dB[1], dB[0]])
        for sg in (1, -1):
            plan = plan_grasp(r, c + sg * 0.024 * dB, t, H, z=H - GRIP_BELOW_TOP, ref=np.r_[c, 0.0],
                              az=[np.arctan2(sc * nB[1], sc * nB[0]) for sc in (1, -1)],
                              later=[pose(np.r_[c, 0.0], -psi), pose(np.r_[c, 0.035], -psi)], clear=PAD_CLEAR,
                              open_extra=0.008, roll_ok=np.inf)
            if not plan.ok:
                continue
            held = grab(r, plan, lift=0.0, lift_s=0.2, track_max=None)
            if not held.grasp.closed:
                r.open(plan.gap_open, 0.3)
                r.move_line(r.tcp() + [0, 0, 0.035], plan.R, 1.0)
                return False
            move_object(r, held, np.r_[c, 0.0], turn=-psi, T=max(0.8, abs(psi) / np.radians(10)))
            r.hold(0.2)
            r.log('straightened', turn_deg=round(float(np.degrees(-psi)), 2))
            held.effort = effort
            let_go(r, held, relax=True, open_to=t + RELEASE_OPEN, open_s=0.5, step_off=0.002, up=0.035, T_up=1.4,
                   w_rot=0.25, home=False)
            return True
        return False

    def insert(self, r, held):
        A, t = self.board, self.thickness
        B, H = held.plan.info['B'], held.plan.info['H']
        turn, h_al = held.plan.info['turn'], self.align
        p_up = held.where(r)
        move_object(r, held, np.r_[p_up[:2], B.top - H + h_al + 0.004], T=max(0.8, h_al / 0.05))
        p0 = held.where(r)
        move_object(r, held, np.r_[A.slot, h_al], turn=turn, T=max(1.5, np.linalg.norm(p0[:2] - A.slot) / V_CARRY))
        r.hold(0.3)
        if not check_holding(r, held)['ok']:
            return 'dropped'
        effort_free = r.servo_effort()
        shift, shift_n, f = self._second_look(r, B, held, H)
        seat_xy = A.slot - A.axis * shift - f * shift_n
        T = self.T if self.T is not None else max(1.0, h_al / 0.02)
        prof = None if self.profile is None else curve(self.profile[0], self.profile[1], lo=self.profile[1][-1],
                                                       hi=self.profile[1][0])
        res = lower(r, held, np.r_[seat_xy, -0.001], T=T, profile=prof, search_axis=A.axis,
                    settle=0.2 if (shift or shift_n) else 0.0)
        held.effort = effort_free
        r.hold(0.3)
        r.log('put', place=self.name, xy=np.round(seat_xy, 4), held_up=res.get('seated') is False,
              searches=len(res['search']))
        let_go(r, held, relax=True, open_to=t + RELEASE_OPEN, open_s=0.5, step_off=0.005, up=0.035, T_up=1.4,
               w_rot=0.25, home_s=1.6, settle=0.8)
        if self.verify:
            for k in range(VERIFY_ROUNDS + 1):
                rgb, P = r.look()
                m = self._crossing(P, H)
                r.log('crossing', round=k, cross_deg=None if m is None else round(float(np.degrees(m[0])), 2))
                if m is None or abs(m[0]) <= np.radians(self.verify_deg) or k == VERIFY_ROUNDS:
                    break
                done = self._straighten(r, H, m[0], m[1], effort_free)
                r.home(1.6, settle=0.8)
                if not done:
                    break
        return None


def place_in_slot(board, part, thickness=None, align=None, profile=None, T=None, verify=True):
    """A SlotPlace: `part` (a board whose slot opens at its bottom edge) goes into `board` (whose slot, seen in its
    top edge, is board.slot), crossing it at 90 degrees, until its bottom edge reaches the table.
    thickness: the boards' thickness (give the task's value; default: estimated from the camera, less accurate).
    align: how high the part's bottom edge is held above its seat, lined up, before going down (default: the
    board's height). profile: (s, h_over_h0) shape of the descent (e.g. from a video), T: its duration (s).
    verify: after the release, check the crossing with the camera and straighten it if it turned.
    Use with pick_for(r, part, sp) and put(r, held, sp). Raises ValueError if `board` has no slot seen."""
    if board.slot is None:
        raise ValueError('place_in_slot: no slot was seen in this board\'s top edge (board.slot is None); the board '
                         'to insert into is the one whose slot is seen')
    H = 0.5 * (board.top + part.top)
    t = float(thickness) if thickness is not None else float(np.clip(min(board.width, part.width) - 0.005, 0.004, 0.015))
    return SlotPlace(board, t, float(H if align is None else align), profile, T, verify)


# ---------------------------------------------------------------------- pouring (from programs/v2/pour.py)
FLOW_START = np.radians(40)        # below this tilt nothing pours
POUR_LIFT = 0.025                  # cup bottom this far above the table while carried to the pour


def _cup_points(tcp, R, lip_local, Hv, n=16, m=6):
    Rv = abs(lip_local[1])
    a = np.repeat(np.linspace(0, 2 * np.pi, n, endpoint=False), m)
    z = np.tile(np.linspace(lip_local[2] - Hv, lip_local[2], m), n)
    loc = np.c_[lip_local[0] + Rv * np.cos(a), Rv * np.sin(a), z]
    return tcp + loc @ R.T


def _plan_pour(r, q0, sc, lip_local, L0, L1, theta_fn, s_grid, Ht, Hv, ct, Rt):
    th = np.array([theta_fn(u) for u in s_grid])
    pour = th >= FLOW_START
    s_in = max(s_grid[np.argmax(pour)], 1e-3) if pour.any() else 0.5
    s_out = s_grid[len(pour) - 1 - np.argmax(pour[::-1])] if pour.any() else 0.5
    psi = np.arctan2(L0[1], L0[0])
    q = q0.copy()
    out, worst_p, worst_r = [], 0.0, 0.0
    for u, t in zip(s_grid, th):
        w = (min_jerk(u / s_in) if u <= s_in else 1.0 if u <= s_out else
             1.0 - min_jerk((u - s_out) / max(1.0 - s_out, 1e-3)))
        lip = L0 + w * (L1 - L0)
        for _ in range(4):
            tcp, R, psi = tilt_pose(lip, t, lip_local, sc, psi)
            q, ep, er = r.ik(tcp, R, q, iters=120)
            Bp = np.vstack([_cup_points(tcp, R, lip_local, Hv), r.hand_points(q)])
            over = np.linalg.norm(Bp[:, :2] - ct, axis=1) < Rt + 0.015
            deficit = (Ht + 0.008 - Bp[over, 2]).max() if over.any() else 0.0
            if deficit <= 1e-4:
                break
            lip = lip + [0, 0, deficit + 0.001]
        worst_p, worst_r = max(worst_p, ep), max(worst_r, er)
        out.append((u, tcp, psi, t, q.copy()))
    return out, worst_p, worst_r


MOUTH_CLEAR = 0.022                # embodiments change 6: free height wanted between a pouring cup's rim and the palm


def _clear_of_mouth(r, c, Rv, Hv):
    """TCP height for a cup to be poured: its middle (None: the default), or higher if the palm would cover its mouth."""
    z = grasp_z(Hv, 0.0)
    a = float(np.arctan2(c[1], c[0]) + np.pi / 2)
    at = np.r_[c - Rv * np.array([np.cos(a), np.sin(a)]), z]
    ok, q = r.reach(at, topdown_R(a), r.seed(at))
    if not ok:
        return None
    q = np.array(q, float)
    q[5] = r.jaw(2 * Rv)
    H = r.hand_points(q)
    X = np.abs((H[:, :2] - c) @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]))
    over = (X[:, 0] < 0.5 * Rv) & (X[:, 1] > 0.5 * Rv) & (X[:, 1] < 1.1 * Rv)       # where it pours out, between the fingers
    if not over.any():
        return None
    need = Hv + MOUTH_CLEAR - float(H[over, 2].min())
    if need <= 0:
        return None
    return float(min(z + need, Hv - PAD_HALF_H - 0.001))


@dataclass
class PourPlan:
    """Pour what a held cup holds into another cup (made by pour_plan)."""
    source: Part
    target: Part
    peak: Optional[float]              # rad; None: the first of 100, 98, ... 92 deg the arm can reach
    profile: tuple                     # (s, tilt_over_peak)
    T: float                           # duration of the tilt up, hold and back, s
    lip_above: float                   # the lip this far above the target's rim
    lip_out: float                     # the lip this far from the target's axis, in target radii (towards the base)
    name: str = 'pour'

    @property
    def xy(self):
        return self.target.center

    def plan(self, r, src, attempt):
        """Grasp the cup at mid-height, jaws closing tangentially, on the side and with the largest peak tilt (from
        the list) for which the whole pour is within the arm's reach."""
        if src.kind != 'cup' or self.target.kind != 'cup':
            raise ValueError(f'pour_plan: pours from a cup into a cup (got a {src.kind} into a {self.target.kind})')
        c, Rv, Hv = src.center, src.radius, src.top
        ct, Rt, Ht = self.target.center, self.target.radius, self.target.top
        prof = self.profile
        tilt = curve(prof[0], prof[1], lo=prof[1][0])
        s_grid = np.linspace(0, 1, 121)
        L1 = np.r_[ct + self.lip_out * Rt * radial(ct), Ht + self.lip_above]
        L0 = np.r_[c - Rv * radial(c), Hv + POUR_LIFT]
        peaks = [self.peak] if self.peak is not None else [np.radians(100 - k) for k in range(0, 9, 2)]
        best = None
        z_grip = _clear_of_mouth(r, c, Rv, Hv)
        for sc in ((1, -1) if attempt % 2 == 0 else (-1, 1)):
            for pk in peaks:
                theta_fn = lambda u, pk=pk: pk * tilt(u)

                def check(plan, sc=sc, theta_fn=theta_fn):
                    lip_local = plan.ref_local + [0, sc * Rv, Hv]
                    qh = plan.q_at.copy()
                    qh[5] = r.jaw(2 * Rv)
                    _, wp, wr = _plan_pour(r, qh, sc, lip_local, L0, L1, theta_fn, s_grid, Ht, Hv, ct, Rt)
                    return wp < 0.004 and wr < 0.06, wp * 100 + wr, dict(wp=wp, wr=wr)

                plan = plan_grasp(r, c, 2 * Rv, Hv, z=z_grip, az=np.arctan2(c[1], c[0]) + sc * np.pi / 2, check=check,
                                  roll_weight=0.0)
                plan.info.update(sc=sc, pk=pk, peak=pk, theta_fn=theta_fn, L1=L1, turn=0.0,
                                 target=np.asarray(c, float), src=src, height=float(Hv))
                if best is None or plan.cost < best.cost:
                    best = plan
                if plan.ok:
                    break
            if best.ok:
                break
        i = best.info
        r.log('pick_for', attempt=attempt, kind=src.kind, ok=best.ok, reason=best.reason, place='pour',
              peak_deg=round(float(np.degrees(i['pk'])), 1), worst_ik_mm=round(i.get('wp', 1) * 1000, 1))
        return best


def pour_plan(source, target, peak_deg=None, profile=None, T=None, lip_above=0.025, lip_out=0.6):
    """A PourPlan: pour from the `source` cup into the `target` cup. The lip goes over the target, near its rim on
    the arm's side, and the cup tilts about it: up to the peak, holds while it pours, and back upright.
    peak_deg: largest tilt (default: the largest of 100, 98, ... 92 deg the arm can reach; below about 90 deg
    some of the contents may stay in). profile: (s, tilt_over_peak), the tilt's shape over the pour (e.g. a video's;
    default: up in the first third, hold, back in the last third). T: its duration (s, default 5).
    lip_above: the lip this far above the target's rim (m). lip_out: the lip this far from the target's axis, in
    target radii (0 = over its centre). Use: held, why = pick_for(r, source, pp); why = pour_into(r, held, pp);
    then put the cup down with put(r, held, place_at(source.center))."""
    if profile is None:
        profile = ([0.0, 0.3, 0.7, 1.0], [0.0, 1.0, 1.0, 0.0])
    return PourPlan(source, target, None if peak_deg is None else np.radians(float(peak_deg)),
                    (list(profile[0]), list(profile[1])), 5.0 if T is None else float(T), float(lip_above),
                    float(lip_out))


def pour_into(r, held, pp):
    """Carry the held cup (picked with pick_for(r, source, pp)) to the pour and pour: the lip pivots over the target
    while the cup tilts with the plan's profile, then comes back upright, lifted to carry height. Returns None.
    The carry parts of the path go no faster than about 8 cm/s; the pouring part takes the profile's time."""
    i = held.plan.info
    sc, theta_fn, L1, src = i['sc'], i['theta_fn'], i['L1'], i['src']
    Rv, Hv = src.radius, src.top
    ct, Rt, Ht = pp.target.center, pp.target.radius, pp.target.top
    home_xy = held.where(r)[:2]
    lip_local = held.ref_local + [0, sc * Rv, Hv]
    move_object(r, held, np.r_[home_xy, POUR_LIFT], T=max(0.8, POUR_LIFT / 0.08))
    Rg = held.R()
    L0 = r.tcp() + Rg @ lip_local
    s_grid = np.linspace(0, 1, 121)
    path, wp, wr = _plan_pour(r, r.q, sc, lip_local, L0, L1, theta_fn, s_grid, Ht, Hv, ct, Rt)
    S = np.array([u for u, *_ in path])
    TCP = np.array([p for _, p, *_ in path])
    PSI = np.array([ps for _, _, ps, _, _ in path])
    TH = np.array([t for *_, t, _ in path])
    step_len = np.r_[0.0, np.linalg.norm(np.diff(TCP, axis=0), axis=1)]
    dt_prof = np.r_[0.0, np.diff(S)] * pp.T
    dt = np.where(TH < FLOW_START, np.maximum(dt_prof, step_len / V_CARRY), dt_prof)
    tau = np.cumsum(dt) / dt.sum()
    T_pour = float(dt.sum())
    warp = lambda u: np.interp(u, tau, S)
    _, worst = r.follow(lambda u: np.array([np.interp(warp(u), S, TCP[:, k]) for k in range(3)]),
                        lambda u: tilt_R(np.interp(warp(u), S, PSI), np.interp(warp(u), S, TH), sc), T_pour, w_rot=0.5)
    r.log('poured', peak_deg=round(float(np.degrees(TH.max())), 1), T=round(T_pour, 2),
          worst_ik_mm=round(worst * 1000, 1))
    move_object(r, held, np.r_[home_xy, POUR_LIFT], T=1.5)
    return None


# ====================================================================== v4: generic primitives (milestone 4)
# ---------------------------------------------------------------------- argument checks
class Why(str):
    """A failure label: compare it as a string (why == 'unreachable'); `.detail` says what failed and what to change."""

    def __new__(cls, label, detail=''):
        s_ = super().__new__(cls, label)
        s_.detail = str(detail)
        return s_


def _fmt(p):
    return '(' + ', '.join(f'{float(x):.3f}' for x in np.asarray(p, float).ravel()) + ')'


def _explain_grasp(r, plan, names=None):
    """What made a grasp plan fail, in words: the pose, where it is, how far the arm misses it."""
    try:
        if plan is None:
            return 'no grasp plan'
        why = plan.reason
        if why == 'too_wide':
            return (f'the jaws would close across {plan.width * 1000:.0f} mm of this part; they open at most '
                    f'{MAX_GRASP_WIDTH * 1000:.0f} mm. Is this the part you meant? (see() lists every part with its '
                    f'length and width)')
        if why == 'grasp_unreachable':
            return (f'the grasp itself is out of reach: the hand at {_fmt(plan.at)}, '
                    f'{np.hypot(*plan.at[:2]) * 100:.1f} cm from the base (the arm reaches about 12-30 cm at table '
                    f'height)')
        if why == 'later_unreachable':
            later = [x for x in plan.__dict__.get('_later', [])]
            for k, (p, turn, loose, tol) in enumerate(later):
                pt, Rt = plan.tcp_for(p, turn)
                q_ = plan.later_q[k - 1] if k > 0 and len(plan.later_q) >= k else plan.q_at
                _, ep, er = r.ik(pt, Rt, q_, iters=120)
                if ep > max(tol, 0.003) * 1.5 or (not loose and er > 0.05):
                    nm = names[k] if names and k < len(names) else f'pose {k + 1} of the place'
                    return (f'{nm} is out of reach with this grasp: the hand would have to be at {_fmt(pt)}, '
                            f'{np.hypot(*pt[:2]) * 100:.1f} cm from the base and {pt[2] * 100:.1f} cm high, and '
                            f'misses it by {ep * 1000:.0f} mm / {np.degrees(er):.0f} deg')
            return 'a pose of the place is out of reach with every grasp tried'
        if why == 'check_failed':
            return 'no grasp passed the place\'s own test (e.g. no free gap reachable with it)'
        return str(why)
    except Exception as e:                  # the explanation must never be the failure
        return f'{plan.reason} ({type(e).__name__} while explaining it)'


GRIP_AT = ('auto', 'mid', 'rim', 'top', 'high', 'edge')
GRAB_RANGES = dict(lift=(0.0, 0.15, '0.01-0.04'), close_s=(0.1, 3.0, '0.4-0.8'), lift_s=(0.1, 3.0, '0.4-0.8'),
                   set_down=(0.0, 0.05, '0.001-0.005'), back_up=(0.0, 0.1, '0.02-0.05'), settle=(0.0, 3.0, '0.2-0.6'))


def _angle(x, name='angle'):
    """An angle in rad (a number). A vector or a list is refused with what to pass instead."""
    if isinstance(x, (bool, np.bool_)):
        raise TypeError(f'{name} must be an angle in rad (a number), got {x!r}')
    a = np.asarray(x, float) if not isinstance(x, (int, float)) else None
    if a is not None and a.ndim > 0:
        if a.size == 2:
            raise TypeError(f'{name} must be an angle in rad (a number), not a vector {np.round(a, 4).tolist()}: for '
                            f'a direction v use np.arctan2(v[1], v[0])')
        raise TypeError(f'{name} must be an angle in rad (a number), got an array of shape {a.shape}')
    v = float(x)
    if abs(v) > 2 * np.pi + 0.01:
        raise ValueError(f'{name}={v:g} is in rad and is more than a full turn: this looks like degrees; use '
                         f'np.radians({v:g})')
    return v


def _num(x, name, lo=None, hi=None, unit='m', usual=None, hint=None):
    """A number in `unit` within [lo, hi]; else an error that names the unit, the usual values and the likely slip."""
    if x is None or isinstance(x, (bool, np.bool_, str)):
        raise TypeError(f'{name} must be a number in {unit}, got {x!r}')
    a = np.asarray(x, float)
    if a.size != 1:
        raise TypeError(f'{name} must be one number in {unit}, got an array of shape {a.shape}')
    v = float(a.reshape(()))
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        msg = (f'{name}={v:g} is outside its range: it is in {unit}, usually {usual or f"{lo:g} to {hi:g}"}, '
               f'and must be within {lo:g} to {hi:g}')
        if hint is None and unit == 'm' and hi is not None and v > hi and v >= 1:
            hint = 'did you give mm or cm? 2 cm is 0.02'
        if hint:
            msg += f'. {hint}'
        raise ValueError(msg)
    return v


def _xy(x, name='xy'):
    a = np.asarray(x, float).ravel()
    if a.size < 2:
        raise TypeError(f'{name} must be an xy point (2 numbers) or xyz (3), got {x!r}')
    return a[:2]


def _part(p, name='part'):
    if not isinstance(p, Part):
        what = 'a list' if isinstance(p, (list, tuple)) else type(p).__name__
        raise TypeError(f'{name} must be a Part (from see(r): scene.find(kind) or one of scene.all(kind)), '
                        f'got {what}')
    return p


# ---------------------------------------------------------------------- seeing without the robot
ARM_HOME = np.array([-1.9, -1.75, 0.9, 1.4, 0.0])     # the folded arm's joints (sim/pick_place.py HOME)
_ARM_KEYS = None


def _enc(k):
    k = k + 2048
    return (k[:, 0] * 4096 + k[:, 1]) * 4096 + k[:, 2]


def _arm_keys():
    """The folded arm's own voxels (measured once with nothing on the table, 12 camera draws: probes/arm_points.py),
    dilated by one voxel for the camera's calibration error."""
    global _ARM_KEYS
    if _ARM_KEYS is None:
        d = _json.load(open(_os.path.join(_os.path.dirname(__file__), 'arm_home_voxels.json')))
        cells = np.array(d['cells'], np.int64)
        offs = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)], np.int64)
        _ARM_KEYS = np.unique(_enc((cells[:, None, :] + offs[None]).reshape(-1, 3))), float(d['vox'])
    return _ARM_KEYS


def drop_robot(r, P):
    """(P without the robot's own points, how many were dropped). Only when the arm is folded at home (else P as
    it is): its points can join a part's and move that part's centre."""
    q = np.asarray(r.q, float)
    if np.max(np.abs(q[:5] - ARM_HOME)) > 0.05:
        return P, 0
    keys, vox = _arm_keys()
    own = np.isin(_enc(np.floor(P / vox).astype(np.int64)), keys)
    return P[~own], int(own.sum())


# ---------------------------------------------------------------------- geometric queries
def outline_circle(part_or_points, c0=None, n_bins=36):
    """The circle through a part's outline (the outermost point of each angular sector around its centre): Rec(center,
    radius, fit) where fit is the share of outline points within 5 mm of the circle (1.0: round). None if too few."""
    Q = part_or_points.P if isinstance(part_or_points, Part) else np.asarray(part_or_points, float)
    xy = Q[:, :2]
    c = np.median(xy, axis=0) if c0 is None else _xy(c0, 'c0')
    out = None
    for _ in range(2):
        v = xy - c
        ang = np.arctan2(v[:, 1], v[:, 0])
        d = np.linalg.norm(v, axis=1)
        k = ((ang + np.pi) / (2 * np.pi) * n_bins).astype(int) % n_bins
        pts = []
        for b in range(n_bins):
            m = k == b
            if m.sum() >= 3:
                pts.append(xy[np.nonzero(m)[0][np.argsort(d[m])[-2]]])      # second outermost: one stray is ignored
        pts = np.array(pts)
        if len(pts) < 8:
            return None
        A = np.c_[2 * pts, np.ones(len(pts))]
        sol = np.linalg.lstsq(A, (pts ** 2).sum(1), rcond=None)[0]
        c = sol[:2]
        R = float(np.sqrt(max(sol[2] + c @ c, 1e-9)))
        fit = float(np.mean(np.abs(np.linalg.norm(pts - c, axis=1) - R) < 0.005))
        out = Rec(center=c, radius=R, fit=fit)
    return out


DISC_TOP = 0.03                   # a disc's top is below this
DISC_D = (0.06, 0.17)             # its diameter range
DISC_FIT = 0.7                    # share of its outline on the circle


def _disc(o):
    """A flat round part: its outline circle, the inner edge of a brim (where its points stop: a well's floor can be
    below the camera's 6 mm cut), its top (the brim's height) and its height profile by radius."""
    if o['top'] >= DISC_TOP or not (DISC_D[0] < o['length'] < DISC_D[1] and DISC_D[0] < o['width'] < DISC_D[1]):
        return None
    if not 0.8 < o['length'] / max(o['width'], 1e-6) < 1.25:
        return None
    Q = o['P']
    oc = outline_circle(Q, o['center'])
    if oc is None or oc.fit < DISC_FIT or not DISC_D[0] / 2 < oc.radius < DISC_D[1] / 2:
        return None
    c, R = oc.center, oc.radius
    d = np.linalg.norm(Q[:, :2] - c, axis=1)
    edges = np.arange(0.0, R + 0.001, 0.001)
    k = np.digitize(d, edges) - 1
    prof = np.array([(edges[i] + 0.0005, float(np.median(Q[k == i, 2]))) for i in range(len(edges) - 1)
                     if (k == i).sum() >= 5]).reshape(-1, 2)
    rim = prof[(prof[:, 0] > R - 0.010) & (prof[:, 0] < R - 0.003)] if len(prof) else prof
    top = float(np.median(rim[:, 1])) if len(rim) >= 3 else float(np.percentile(Q[:, 2], 90))
    r_in = float(np.percentile(d, 3))
    return dict(center=c, radius=R, inner_radius=r_in, brim=R - r_in, top=top, profile=prof, fit=oc.fit)


def _wall_radius_at(disc, z):
    """Radius of a disc's well wall at height z: the outermost ring inside the brim whose median height is below z."""
    prof = np.asarray(disc['profile'])
    if len(prof) == 0:
        return disc['inner_radius']
    inner = prof[(prof[:, 1] < z) & (prof[:, 0] < disc['radius'] - 0.004)]
    return float(inner[:, 0].max()) if len(inner) else disc['inner_radius']


def _comb(qu, lo, hi, min_pitch, standing, bin_=0.001):
    """Evenly spaced thin walls along a line from the positions qu of points near their tops: the comb (spacing at
    least min_pitch) whose teeth sit on the most points, scored only away from parts already standing between them
    (each standing part between two teeth, one per gap). (teeth positions, pitch) or None."""
    e = np.arange(lo, hi + bin_, bin_)
    if len(e) < 12:
        return None
    H = np.convolve(np.histogram(qu, bins=e)[0], np.ones(3) / 3, mode='same')
    x = e[:-1] + bin_ / 2
    valid = np.ones(len(x), bool)
    for pl in standing:
        valid &= ~((x > pl['fin'] - 0.0105) & (x < pl['fin'] + 0.0105))
    if valid.sum() < 10 or H[valid].max() <= 0:
        return None
    Hn = H / H[valid].max()
    best = None
    for p in np.arange(min_pitch, 0.06, 0.0002):
        for ph in np.arange(0.0, p, 0.0005):
            t = np.arange(lo + ph, hi, p)
            i = np.clip(np.round((t - x[0]) / bin_).astype(int), 0, len(x) - 1)
            ok = valid[i]
            sc = float((Hn[i[ok]] - 0.35).sum())
            if standing and len(t) > 1:
                mid = (t[:-1] + t[1:]) / 2
                k = [int(np.argmin(np.abs(mid - pl['fin']))) for pl in standing]
                sc -= sum(1.0 for pl, k_ in zip(standing, k) if abs(mid[k_] - pl['fin']) > p / 2 - 0.0055)
                sc -= len(k) - len(set(k))
            if int((Hn[i[ok]] > 0.35).sum()) >= 2 and (best is None or sc > best[0]):
                best = (sc, p, t)
    if best is None:
        return None
    _, p, t = best
    k_, c_ = [], []
    for k, tk in enumerate(t):
        j = int(np.clip(round((tk - x[0]) / bin_), 0, len(x) - 1))
        if not valid[j] or Hn[j] <= 0.35 or any(abs(tk - pl['fin']) < 0.0135 for pl in standing):
            continue
        w = (np.abs(x - tk) < 0.0025) & valid
        if H[w].sum() > 0:
            k_.append(k)
            c_.append(float((x[w] * H[w]).sum() / H[w].sum()))
    if len(k_) >= 2:
        u0, p = np.linalg.lstsq(np.c_[np.ones(len(k_)), k_], np.array(c_), rcond=None)[0]
        t = u0 + p * np.arange(len(t))
    # contrast: points on the teeth against points midway between them (a flat histogram has none)
    it = np.clip(np.round((t - x[0]) / bin_).astype(int), 0, len(x) - 1)
    im = np.clip(np.round(((t[:-1] + t[1:]) / 2 - x[0]) / bin_).astype(int), 0, len(x) - 1)
    on, off = Hn[it[valid[it]]], Hn[im[valid[im]]]
    contrast = float(np.mean(on) - np.mean(off)) if len(on) and len(off) else 0.0
    return t, float(p), contrast


def _split_standing(tu, thick=0.015, bin_=0.002):
    """Parts standing between the walls, from where their lower points lie along the row (tu, sorted): one
    histogram peak each, two peaks only if a valley lies between them and they are farther apart than a part is
    thick (+4 mm)."""
    x = np.arange(tu[0] - 2 * bin_, tu[-1] + 3 * bin_, bin_)
    H = np.convolve(np.histogram(tu, np.r_[x, x[-1] + bin_])[0], [0.25, 0.5, 0.25], 'same')
    pk = [i for i in range(1, len(H) - 1) if H[i] >= 2 and H[i] >= H[i - 1] and H[i] > H[i + 1]]
    merged = True
    while merged and len(pk) > 1:
        merged = False
        for a, b in zip(pk[:-1], pk[1:]):
            if (x[b] - x[a]) < thick + 0.004 or H[a:b + 1].min() > 0.35 * min(H[a], H[b]):
                pk.remove(a if H[a] < H[b] else b)
                merged = True
                break
    cuts = [x[a + int(np.argmin(H[a:b + 1]))] + bin_ / 2 for a, b in zip(pk[:-1], pk[1:])]
    out = []
    for g in np.split(tu, np.searchsorted(tu, cuts)):
        for h in np.split(g, np.nonzero(np.diff(g) > 0.008)[0] + 1):
            if len(h) >= 8:
                out.append(float(np.median(h)))
    return out


RACK_TOP = 0.04                   # a rack's walls reach above this
RACK_MIN = 0.08                   # its footprint is at least this on its short side
RACK_CONTRAST = 0.4               # the walls' tops stand out from the gaps between them (share of the peak)
RACK_COVER = 0.5                  # each inner wall's points fill this share of the inside's width (dev: racks
                                  # 0.80-1.00, an open pot's round wall 0.15-0.27)


def _rack(o, min_pitch=0.02):
    """A base with a row of evenly spaced thin walls across it (a dish rack, a slotted holder): its outline rectangle,
    the row direction u (the rectangle side along which the walls repeat, pointing away from the arm's base),
    the outer walls' top, the floor, the inner walls (fins), the gaps between them (slots, xy of their middles)
    and which gaps hold a part already (points standing well above the walls). None if no such row is seen."""
    import cv2
    if o['top'] <= RACK_TOP or min(o['length'], o['width']) <= RACK_MIN:
        return None
    Q = o['P']
    low = Q[Q[:, 2] < 0.075]
    if len(low) < 100:
        return None
    (cx, cy), (w1, w2), ang = cv2.minAreaRect(low[:, :2].astype(np.float32))
    a = np.radians(ang)
    e1, e2 = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
    c = np.array([cx, cy])
    best = None
    for u, (Lu, Lv) in ((e1, (w1, w2)), (e2, (w2, w1))):     # the walls repeat along one of the two sides
        if u @ c < 0:
            u = -u
        v = np.array([-u[1], u[0]])
        qu, qv = (Q[:, :2] - c) @ u, (Q[:, :2] - c) @ v
        edge = (np.abs(qv) > Lv / 2 - 0.008) | (np.abs(qu) > Lu / 2 - 0.008)
        if (edge & (Q[:, 2] < 0.075)).sum() < 20:
            continue
        z_wall = float(np.percentile(Q[edge & (Q[:, 2] < 0.075), 2], 95))
        inner = (np.abs(qv) < Lv / 2 - 0.012) & (np.abs(qu) < Lu / 2 - 0.010)
        if inner.sum() < 30:
            continue
        floor = float(np.percentile(Q[inner, 2], 3))
        tall = inner & (Q[:, 2] > z_wall + 0.012)
        standing = []
        if tall.sum() > 20:
            sel = tall & (Q[:, 2] < z_wall + 0.04)
            sel = sel if sel.sum() > 10 else tall
            z_ref = float(np.median(Q[sel, 2]))
            lines = [(c0, 0.0) for c0 in _split_standing(np.sort(qu[sel]))]
            U, Z = qu[tall], Q[tall, 2] - z_ref
            for _ in range(3):
                if not lines:
                    break
                pred = np.array([a_ + b_ * Z for a_, b_ in lines]).reshape(len(lines), -1)
                lab = np.argmin(np.abs(U - pred), 0)
                for k, (a_, b_) in enumerate(lines):
                    m = (lab == k) & (np.abs(U - pred[k]) < 0.015)
                    if m.sum() >= 8 and np.ptp(Z[m]) > 0.02:
                        bb, aa = np.polyfit(Z[m], U[m], 1)
                        lines[k] = (float(aa), float(np.clip(bb, -0.6, 0.6)))
            standing = [dict(fin=a_ + b_ * (z_wall - 0.012 - z_ref), lean_deg=float(np.degrees(np.arctan(b_))))
                        for a_, b_ in lines]
        band = inner & (Q[:, 2] > z_wall - 0.022) & (Q[:, 2] < z_wall - 0.003)
        if band.sum() < 30:
            continue
        comb = _comb(qu[band], -Lu / 2 + 0.012, Lu / 2 - 0.012, min_pitch, standing)
        if comb is None or len(comb[0]) < 3 or comb[2] < RACK_CONTRAST:
            continue
        fins, pitch, contrast = comb
        # thin walls across the row: the points near each fin spread across most of the inside
        spans = [np.ptp(qv[band & (np.abs(qu - f) < 0.002)]) if (band & (np.abs(qu - f) < 0.002)).sum() > 5 else 0.0
                 for f in fins]
        if np.median(spans) < 0.5 * (Lv - 0.024):
            continue
        # straight walls across the inside: their points fill its width (a round wall meets a line at two points)
        vb = np.arange(-(Lv / 2 - 0.012), Lv / 2 - 0.012 + 1e-9, 0.005)
        cover = []
        for f in fins:
            m = band & (np.abs(qu - f) < 0.002)
            cover.append(float((np.histogram(qv[m], bins=vb)[0] > 0).mean()) if m.sum() >= 5 and len(vb) > 2 else 0.0)
        if np.median(cover) < RACK_COVER:
            continue
        score = contrast
        if best is None or score > best[0]:
            mids = (fins[:-1] + fins[1:]) / 2
            occ = [bool(any(abs(pl['fin'] - m) < pitch / 2 for pl in standing)) for m in mids]
            slots = [c + u * m for m in mids]
            free = sorted([i for i, x in enumerate(occ) if not x], key=lambda i: -float(np.linalg.norm(slots[i])))
            best = (score, dict(center=c, u=u, v=v, length=float(Lu), width=float(Lv), wall_top=z_wall, floor=floor,
                                fin_top=z_wall - 0.01, pitch=pitch, fins=[c + u * f for f in fins], slots=slots,
                                occupied=occ, free=free, standing=standing, contrast=round(contrast, 2),
                                cover=round(float(np.median(cover)), 2),
                                top=float(np.percentile(Q[:, 2], 99.5))))
    return None if best is None else best[1]


# ---------------------------------------------------------------------- turning the held part (5-axis arm)
def _tilt_R(psi, theta, a_rel):
    """Gripper orientation: a top-down grasp whose closing axis is at azimuth psi + a_rel, pitched by theta about the
    horizontal axis square to the arm's vertical plane at azimuth psi (the held part's top turns towards the base)."""
    t = np.array([-np.sin(psi), np.cos(psi), 0.0])
    return rot(t, -theta) @ topdown_R(psi + a_rel)


def _tilt_pose(at, theta, local, a_rel, psi0=None):
    """(TCP, R, psi) that puts the held point `local` (gripper frame) at the world point `at`, pitched by theta,
    with the wrist in the vertical plane through the base (psi solved, as v2's tilt_pose)."""
    at, local = np.asarray(at, float), np.asarray(local, float)

    def f(psi):
        R = _tilt_R(psi, theta, a_rel)
        tcp = at - R @ local
        return (tcp - R @ TCP_LOCAL) @ np.array([-np.sin(psi), np.cos(psi), 0.0]), tcp, R

    a = float(np.arctan2(at[1], at[0])) if psi0 is None else float(psi0)
    a, b = a - 0.05, a + 0.05
    fa, fb = f(a)[0], f(b)[0]
    for _ in range(30):
        if abs(fb - fa) < 1e-12:
            break
        c = b - fb * (b - a) / (fb - fa)
        a, fa = b, fb
        b, fb = c, f(c)[0]
        if abs(fb) < 1e-6:
            break
    _, tcp, R = f(b)
    return tcp, R, b


def _held_local(held):
    """The held part's points in the gripper frame (from the part as seen before the grasp, with its footprint on the
    table added as its underside), shifted by the in-hand offset measured at the grasp."""
    info = held.plan.info
    P = info.get('part_P')
    if P is None:
        return np.zeros((1, 3))
    R0 = held.plan.R
    p0 = held.plan.closed_at
    loc = (P - p0) @ R0
    shift = held.ref_local - (held.plan.ref - p0) @ R0
    return loc + shift


HOLD_MARGIN_MM = 1.5               # a part pivoting in the jaws lets the jaw creep in a little


def _holding(r, held):
    h = check_holding(r, held)
    return bool(h['ok'] or h['margin_mm'] > HOLD_MARGIN_MM)


_move_object = move_object
TURN_ROOM = 0.10                   # rad: a turn that brings a joint nearer to its end than this is also tried the other way round


def move_object(r, held, p, turn=None, T=None, speed=V_CARRY, w_rot=0.25):
    # embodiments change 5: which way round the wrist has room for depends on the arm: `turn` and `turn` -/+ a full circle end the same
    if turn is not None and abs(turn - held.turn) > 0.5 and getattr(r, 'room', None) is not None:
        p0, p1, t0 = held.where(r), point(p), held.turn

        def least_room(t1):
            q, room = np.array(r.q, float), np.inf
            for u in np.linspace(0, 1, max(8, int(abs(t1 - t0) / 0.12)))[1:]:
                pt, R = held.tcp_for(p0 + u * (p1 - p0), t0 + u * (t1 - t0))
                q, ep, er = r.ik(pt, R, q, iters=60)
                if ep > 0.004 or er > 0.06:
                    return -1.0
                room = min(room, r.room(q))
            return room
        here = least_room(float(turn))
        if here < TURN_ROOM:
            other = float(turn) - np.sign(turn - t0) * 2 * np.pi
            there = least_room(other)
            if there > here:
                r.log('other_way_round', turn_deg=round(float(np.degrees(other)), 1), room=[round(here, 2), round(there, 2)])
                turn = other
    return _move_object(r, held, p, turn=turn, T=T, speed=speed, w_rot=w_rot)


move_object.__doc__ = _move_object.__doc__
WRIST_FREE = 0.07                  # m: free height wanted under the hand and wrist at the end of a turn
SPIN_T = 5.0                       # s for a full turn in place


def _spun(r, tcp, R0, sign):
    """The arm's joints after turning the hand once round the vertical in place; None if it cannot."""
    q = np.array(r.q, float)
    for a in np.linspace(0, 2 * np.pi, 49)[1:]:
        q, ep, er = r.ik(tcp, rot([0, 0, 1], sign * a) @ R0, q, iters=60)
        if ep > 0.004 or er > 0.06:
            return None
    return q


def reorient(r, held, angle, pivot='grip', to=None, profile=None, T=None, arrive=1.0, keep_above=None, clear=(),
             tilt0=None):
    """Turn the held part about a horizontal axis: the gripper pitches by `angle` (rad; > 0: the part's top turns
    towards the arm's base), about the axis square to the arm's vertical plane, while the pivot moves.
    pivot: 'grip' (the TCP), 'lip' (the held part's top edge point nearest the base: where it pours or tips over
      when the angle is positive), or a world point (xyz) on the part.
    to: where the pivot goes (xyz; default where it is). It moves with the turn: it has arrived once the turn has
      reached `arrive` (0-1) of its largest value, and comes back if the profile turns back.
    profile: (s, fraction_of_angle) over the motion, e.g. ([0, .3, .7, 1], [0, 1, 1, 0]) = up, hold, back
      (default: a smooth one-way turn to `angle`). T: duration (s; default 1.2 s per 45 deg, at least 1.5 s). The
      parts where the pivot moves go no faster than V_CARRY.
    keep_above: the part's lowest point stays above this height (the turn waits for the lift). clear: obstacles
      [(xy, radius, top)] the part and the hand stay above (+8 mm). tilt0: the pitch now (default: as held).
    Ends where the profile ends. Returns None, 'unreachable' (nothing moved) or 'dropped'. Logs 'reorient'."""
    angle = _angle(angle, 'angle')
    if T is not None:
        T = float(T)
    loc_pts = _held_local(held)
    th0 = float(held.plan.info.get('tilt', 0.0) if tilt0 is None else tilt0)
    tcp0 = r.tcp()
    psi0 = float(np.arctan2(tcp0[1], tcp0[0]))
    a_rel = float(wrap(held.plan.az + held.turn - psi0))
    R0 = _tilt_R(psi0, th0, a_rel)
    if isinstance(pivot, str):
        if pivot == 'grip':
            local = np.zeros(3)
        elif pivot == 'lip':
            top = loc_pts[:, 2].max()                          # top-down grasp: the gripper's z axis points up
            rim = loc_pts[loc_pts[:, 2] > top - 0.004]
            world = tcp0 + rim @ R0.T
            local = rim[int(np.argmin(np.linalg.norm(world[:, :2], axis=1)))]
        else:
            raise ValueError(f"reorient: pivot={pivot!r}; use 'grip', 'lip' or a world point (x, y, z) on the part")
    else:
        local = R0.T @ (point(pivot, 'pivot') - tcp0)
    p0 = tcp0 + R0 @ local
    p1 = p0 if to is None else point(to, 'to')
    if profile is None:
        prof = lambda u: min_jerk(u)
        fmax = 1.0
    else:
        s, f = list(profile[0]), list(profile[1])
        cv = curve(s, f, lo=f[0])
        prof = lambda u: float(cv(u))
        fmax = max(max(f), 1e-6)
    if T is None:
        T = max(1.5, 1.2 * abs(angle - th0) / (np.pi / 4))
    arrive = float(np.clip(arrive, 1e-3, 1.0))
    s_grid = np.linspace(0, 1, 121)

    def turn_from(q, s_grid):
        path, worst_p, worst_r = [], 0.0, 0.0
        psi = psi0
        for u in s_grid:
            fu = prof(u) / fmax
            th = th0 + (angle - th0) * fu
            w = min(1.0, fu / arrive)
            at = p0 + w * (p1 - p0)
            for _ in range(6):
                tcp, R, psi = _tilt_pose(at, th, local, a_rel, psi)
                pts = tcp + loc_pts @ R.T
                low = float(pts[:, 2].min())
                if keep_above is not None and low < keep_above and th > th0 + 1e-3:
                    th = max(th0, th - 0.03)                       # hold the turn back until the lift allows it
                    continue
                deficit = 0.0
                if clear:
                    q_, _, _ = r.ik(tcp, R, q, iters=60)
                    B = np.vstack([pts, r.hand_points(q_)])
                    for oxy, orad, otop in clear:
                        over = np.linalg.norm(B[:, :2] - _xy(oxy, 'clear xy'), axis=1) < float(orad) + 0.015
                        if over.any():
                            deficit = max(deficit, float(otop) + 0.008 - B[over, 2].min())
                if deficit <= 1e-4:
                    break
                at = at + [0, 0, deficit + 0.001]
            q, ep, er = r.ik(tcp, R, q, iters=120)
            worst_p, worst_r = max(worst_p, ep), max(worst_r, er)
            path.append((u, tcp, psi, th, w, q.copy()))
        return path, worst_p, worst_r

    fine = lambda wp, wr: wp <= 0.004 and wr <= 0.06
    path, worst_p, worst_r = turn_from(r.q.copy(), s_grid)
    planned = None
    if getattr(r, 'postures', None) is not None:
        # embodiments change 4 (an arm with a spare joint): the turn may be possible, or end with more room between the wrist and the table (the
        # part is mostly lowered next), with the elbow elsewhere: the hand stays, the elbow goes first; or with the wrist wound the other
        # way: the part is spun once in place, level
        def low(q):
            return float(r.hand_points(q)[:, 2].min())

        def elbow(q=None, least=-1.0):
            """The way to the posture from which the turn works and ends highest; None if none ends above `least`."""
            best = None
            for q_, way in r.postures(q):
                pth, wp, wr = turn_from(q_.copy(), s_grid[::8])
                if fine(wp, wr) and low(pth[-1][5]) > max(least, -1.0 if best is None else best[0]):
                    pth, wp, wr = turn_from(q_.copy(), s_grid)
                    if fine(wp, wr) and low(pth[-1][5]) > least:
                        best = low(pth[-1][5]), way
                        if best[0] > WRIST_FREE:
                            break
            return best
        ok = fine(worst_p, worst_r)
        here = low(path[-1][5]) if ok else -1.0
        best = None
        if here < WRIST_FREE and abs(angle) > 1.2 and getattr(r, 'plan_turn', None) is not None and abs(path[-1][3] - (th0 + (angle - th0) * prof(1.0) / fmax)) < 0.05:
            # embodiments change 12: planned backwards from an end with the wrist high; driven as planned, not solved again on the way
            planned = r.plan_turn([x[1] for x in path], [_tilt_R(x[2], x[3], a_rel) for x in path], r.q, WRIST_FREE)
            if planned is not None:
                r.take_posture(planned[0])
                r.log('turn_planned', wrist_mm=[round(here * 1000), round(planned[2] * 1000)], elbow_rad=round(float(np.abs(planned[0][-1] - planned[0][0]).max()), 2))
                worst_p = worst_r = 0.0
        if planned is None and here < WRIST_FREE and abs(angle) > 1.2:
            best = elbow(least=here + 0.01 if ok else -1.0)
        if planned is None and best is None and th0 == 0 and (not ok or (here < WRIST_FREE / 2 and abs(angle) > 1.2)):
            ways = []
            for sign in (1, -1):
                q_ = _spun(r, tcp0, R0, sign)
                if q_ is None:
                    continue
                pth, wp, wr = turn_from(q_.copy(), s_grid[::4])
                e_ = elbow(q_)
                ends = ([low(pth[-1][5])] if fine(wp, wr) else []) + ([e_[0]] if e_ is not None else [])
                if ends and max(ends) > here + 0.02:
                    ways.append((max(ends), sign))
            if ways:
                sign = max(ways)[1]
                r.follow(lambda u: tcp0, lambda u: rot([0, 0, 1], sign * 2 * np.pi * min_jerk(u)) @ R0, SPIN_T)
                path, worst_p, worst_r = turn_from(r.q.copy(), s_grid)
                now = low(path[-1][5]) if fine(worst_p, worst_r) else -1.0
                r.log('spun', sign=sign, wrist_mm=[round(here * 1000), round(max(ways)[0] * 1000)])
                best = elbow(least=now + 0.01 if now > -1 else -1.0) if now < WRIST_FREE else None
        if best is not None:
            r.take_posture(best[1])
            r.log('elbow_first', steps=len(best[1]), wrist_mm=[round(here * 1000), round(best[0] * 1000)])
            path, worst_p, worst_r = turn_from(r.q.copy(), s_grid)
    th_end = th0 + (angle - th0) * prof(1.0) / fmax
    if abs(path[-1][3] - th_end) > 0.05:
        d_ = (f'the turn cannot finish at this height: it reaches {np.degrees(path[-1][3]):.0f} of '
              f'{np.degrees(th_end):.0f} deg with the part\'s lowest point kept above {keep_above * 100:.1f} cm; '
              f'raise `to` (the part higher) or turn less')
        r.log('reorient', ok=False, why=d_, end_deg=round(float(np.degrees(path[-1][3])), 1),
              goal_deg=round(float(np.degrees(th_end)), 1))
        return Why('unreachable', d_)
    if worst_p > 0.004 or worst_r > 0.06:
        d_ = (f'the arm cannot follow the turn of {np.degrees(angle):.0f} deg here: it misses the path by '
              f'{worst_p * 1000:.0f} mm / {np.degrees(worst_r):.0f} deg at worst (limits 4 mm / 3.4 deg); turn the part '
              f'nearer the arm\'s base (`to`), higher, or by less')
        r.log('reorient', ok=False, angle_deg=round(np.degrees(angle), 1), worst_ik_mm=round(worst_p * 1000, 1),
              worst_rot_deg=round(np.degrees(worst_r), 1), why=d_)
        return Why('unreachable', d_)
    path = [x[:5] for x in path]
    S = np.array([u for u, *_ in path])
    TCP = np.array([p for _, p, *_ in path])
    PSI = np.array([ps for _, _, ps, _, _ in path])
    TH = np.array([t for *_, t, _ in path])
    W = np.array([w_ for *_, w_ in path])
    step_len = np.r_[0.0, np.linalg.norm(np.diff(TCP, axis=0), axis=1)]
    dt_prof = np.r_[0.0, np.diff(S)] * T
    moving = np.r_[False, np.abs(np.diff(W)) > 1e-6]
    dt = np.where(moving, np.maximum(dt_prof, step_len / V_CARRY), dt_prof)
    tau = np.cumsum(dt) / max(dt.sum(), 1e-9)
    T_all = float(dt.sum())
    warp = lambda u: np.interp(u, tau, S)
    if planned is not None:
        r.play_turn(tau * T_all, planned[1])
        worst = 0.0
    else:
        _, worst = r.follow(lambda u: np.array([np.interp(warp(u), S, TCP[:, k]) for k in range(3)]),
                            lambda u: _tilt_R(np.interp(warp(u), S, PSI), np.interp(warp(u), S, TH), a_rel), T_all,
                            w_rot=0.5)
    held.plan.info['tilt'] = float(TH[-1])
    held.plan.info['a_rel'] = a_rel
    r.log('reorient', ok=True, angle_deg=round(float(np.degrees(TH.max() if angle >= th0 else TH.min())), 1),
          end_deg=round(float(np.degrees(TH[-1])), 1), T=round(T_all, 2), worst_track_mm=round(worst * 1000, 1))
    if not _holding(r, held):
        return 'dropped'
    return None


# ---------------------------------------------------------------------- looking at the held part
LOOK_BAND = 0.03                   # the held part's points at least this far below the TCP (the jaws are above)
VOX = 0.004


def _new_points(P, P_before, vox=VOX):
    """The points of P with no point of the earlier look P_before in their voxel or the 26 around it."""
    old = np.unique(_enc(np.floor(P_before / vox).astype(np.int64)))
    k = np.floor(P / vox).astype(np.int64)
    near = np.zeros(len(P), bool)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                near |= np.isin(_enc(k + [dx, dy, dz]), old)
    return P[~near]


def _fit_front(Q, c, u, v, tcp_z):
    qu, qv, z = (Q[:, :2] - c) @ u, (Q[:, :2] - c) @ v, Q[:, 2]
    z_low = float(np.percentile(z, 1))
    zs, fs = [], []
    edges = np.arange(z_low + 0.002, tcp_z - LOOK_BAND, 0.003)
    for a, b in zip(edges[:-1], edges[1:]):
        k = (z >= a) & (z < b)
        if k.sum() >= 4:
            zs.append((a + b) / 2)
            fs.append(float(np.percentile(qu[k], 5)))
    if len(zs) < 4:
        return None
    zs, fs = np.array(zs), np.array(fs)
    fit = np.polyfit(zs, fs, 1)
    ok = np.abs(np.polyval(fit, zs) - fs) < 0.003
    if ok.sum() >= 4:
        fit = np.polyfit(zs[ok], fs[ok], 1)
    bottom = z < z_low + 0.008
    return Rec(slope=float(fit[0]), front=float(fit[1]), z_low=z_low, across=float(np.median(qv[bottom])),
               lean=float(np.arctan(fit[0])), n=int(len(Q)), Q=Q)


ROUND_BAND = 0.016                 # embodiments change 3: the lowest part of the held part (m) used for its circle
ROUND_TOL = 0.0025                 # ... its points lie within this of the circle
ROUND_MIN = 30                     # ... at least this many
ROUND_SHARE = 0.85                 # ... and this share of them


def _round_centre(Q, c, u, v, radius, slope):
    """Embodiments change 3: the centre (along u, across) of a round part of known radius standing at Q, from whatever stretch of its
    near side is seen (the hand may cover the rest), at the height returned; None if Q does not look like that."""
    z0 = float(np.percentile(Q[:, 2], 1))
    B = Q[Q[:, 2] < z0 + ROUND_BAND]
    if len(B) < ROUND_MIN:
        return None
    zm = float(np.mean(B[:, 2]))
    X = np.c_[(B[:, :2] - c) @ u - slope * (B[:, 2] - zm), (B[:, :2] - c) @ v]
    if np.ptp(np.percentile(X[:, 1], [3, 97])) > 2 * radius + 0.004:
        return None                                              # wider than the grip: not the round part gripped
    start, best = np.array([np.percentile(X[:, 0], 5) + radius, np.median(X[:, 1])]), None
    for half, step in ((0.016, 0.002), (0.002, 0.0005)):
        o = start if best is None else best[1]
        g = np.arange(-half, half + 1e-9, step)
        for da in g:
            for db in g:
                m = o + [da, db]
                d = np.linalg.norm(X - m, axis=1) - radius
                back = X[:, 0] > m[0] + 0.3 * radius             # the camera sees the near side only
                cost = float(np.mean(np.minimum(np.abs(d) + 0.004 * back, 0.004) ** 2))
                if best is None or cost < best[0]:
                    best = cost, m
    m = best[1]
    if np.mean(np.abs(np.linalg.norm(X - m, axis=1) - radius) < ROUND_TOL) < ROUND_SHARE:
        return None
    return float(m[0]), float(m[1]), zm


def look_held(r, held, near, axis, before, box=(0.045, 0.075), z_min=0.0, roi=VIEW):
    """Look at the part hanging in the jaws: the points new since `before` (an earlier look's points, e.g.
    scene.P_all: the background) within `box` (along `axis`, across it; m) of `near` (xy), below the jaws and above
    z_min. Its face nearest the base along `axis` (a unit xy vector) is fitted as a line front + slope * z.
    Returns Rec(z_low (its lowest point), lean (rad: the face's tilt from vertical, > 0 leaning away along axis),
    front (along axis from near, at z = 0), slope, across (its bottom's centre across axis from near), n) or None
    if fewer than 40 points are seen. Logs 'look_held'."""
    c = _xy(near, 'near')
    u = _xy(axis, 'axis')
    u = u / np.linalg.norm(u)
    v = np.array([-u[1], u[0]])
    tcp = r.tcp()
    P = r.look(roi)[1]
    Q = P[(P[:, 2] > z_min) & (P[:, 2] < tcp[2] - LOOK_BAND)]
    qu, qv = (Q[:, :2] - c) @ u, (Q[:, :2] - c) @ v
    Q = Q[(np.abs(qu) < box[0]) & (np.abs(qv) < box[1])]
    Q = _new_points(Q, np.asarray(before, float)) if len(Q) else Q
    m = _fit_front(Q, c, u, v, tcp[2]) if len(Q) >= 40 else None
    # embodiments change 3: `across` is the middle of the points seen, which is off when the hand covers one side.
    # A round part is placed by a circle of the gripped width instead
    seen = None if m is None else m.across
    if m is not None and held is not None:
        rad = width_from_gap(held.grasp.gap) / 2
        o = _round_centre(m.Q, c, u, v, rad, m.slope)
        if o is not None:
            m.update(across=o[1], front=o[0] - rad - m.slope * o[2], round=True)
    r.log('look_held', found=m is not None, n=int(len(Q)),
          **({} if m is None else dict(lean_deg=round(float(np.degrees(m.lean)), 1),
                                        z_low_mm=round(m.z_low * 1000, 1), across_mm=round(m.across * 1000, 1), across_seen_mm=round(seen * 1000, 1),
                                        round=bool(m.get('round', False)))))
    return m


# ---------------------------------------------------------------------- a thin part into a gap between walls
HOOK = 0.002                       # edge pinch: the inner pad's bottom this far below the brim's top
HOOK_SHORT = 0.0035                # embodiments change 7: ... with pads under 2 cm tall, which lose 2 mm at the first slip
_hook = lambda: HOOK if PAD_HALF_H >= 0.010 else HOOK_SHORT
GRIP_DEEPER = 0.006                # the jaw target this far inside the brim's width
APPROACH_CLEAR = 0.010
TABLE_CLEAR = 0.015                # the part's lowest point at least this high while it is stood up
SEAT_ABOVE = 0.002                 # lowest point this far above the floor at the end of the descent
SEAT_ABOVE_SEEN = 0.004            # ... when the lowest point is measured
STEP_OFF = 0.004                   # after opening: the inner pad this far down off the part
BACK_OUT = 0.045                   # ... then this far back towards the base
HAND_CLEAR = 0.002                 # embodiments change 2: m between the hand and the rack when letting go
MAX_LEAN_FIX = 0.45                # rad: a larger measured lean is not trusted


def _edge_plan(r, p, attempt, check=None, later=(), toward=None):
    """Plan an edge pinch across a disc's brim: pointing down at the brim's point on the side away from the base
    (or `toward` xy), the inner pad inside the well against its wall HOOK below the brim's top, the moving pad
    outside the rim."""
    d = p.disc
    if d is None:
        raise ValueError(f"at='edge' pinches across a disc's brim (a plate, a saucer); this is a {p.kind}: "
                         f"use at='auto' or 'rim'")
    c, R, top = np.asarray(d['center'], float), float(d['radius']), float(d['top'])
    rad_ = radial(c) if toward is None else (_xy(toward, 'toward') - c) / max(np.linalg.norm(_xy(toward) - c), 1e-9)
    az = float(np.arctan2(rad_[1], rad_[0]))
    z_tcp = top - _hook() + PAD_HALF_H
    rho = _wall_radius_at(d, top - _hook())
    width = R - rho - GRIP_DEEPER
    centre = c + rad_ * (rho + width / 2)
    offs = (0, 8, -8, 15, -15) if attempt % 2 == 0 else (0, -8, 8, -15, 15)
    plan = plan_grasp(r, centre, width, top, z=z_tcp, ref=np.r_[c, top / 2], az=[az + np.radians(o) for o in offs],
                      check=check, later=later, first_ok=True, clear=APPROACH_CLEAR)
    r.log('edge_grasp', ok=plan.ok, reason=plan.reason, brim_mm=round((R - rho) * 1000, 1),
          az_deg=round(float(np.degrees(plan.az)), 1))
    return plan


# embodiments change 8: a flat part's second grip, for short pads
LEAN = np.radians(20)              # it is leant this far from upright on the rack's near wall
BUMP_N = 5.0                       # change 10: N in any direction at which the way in to the second grip stops
BUMP_TRIES = 4                     # ... and it goes in at another angle, this many times in all
WALL_N = 3.0                       # change 9: N at which a push towards the rack stops
CARRY_BACK = 0.022                 # change 9: carried to this far in front of that place, clear of the wall; the last bit is slow
LEAN_GAP = -0.012                  # ... set down this far in front of touching it (change 9: closer, it gives way against the wall)
LEAN_SLIP = np.radians(8)          # the rim pinch lets it turn about this much towards upright on the way (12 with 20 N, change 9)
SET_DEEPER = 0.004                 # embodiments change 9: the set-down looks for the table this far below where it should be
LEAN_PUSH = 0.010                  # ... then its top is pushed this far towards the rack
BRIM_T = 0.003                     # a brim is about this thick
BRIM_EDGE = 0.0025                 # the pads' middle this far inside the edge (their lower 11 mm hold the brim)
BRIM_OPEN = 0.009                  # each finger this far off the brim before closing
BRIM_OPEN_IN = 0.003               # ... and when letting go between the parts in the rack
HAND_FREE = 0.005                  # m between the hand and what stands under it
_short_pads = lambda: PAD_HALF_H < 0.010
_CELL = 0.004


def _heights(P):
    """The highest point seen in each 4 mm cell (and its neighbours) of the table: {cell: z}."""
    H = {}
    for (a, b), z in zip(np.floor(np.asarray(P)[:, :2] / _CELL).astype(int).tolist(), np.asarray(P)[:, 2].tolist()):
        if z > H.get((a, b), 0.0):
            H[(a, b)] = z
    return H


def _under(H, P):
    return np.array([H.get(c, 0.0) for c in map(tuple, np.floor(P[:, :2] / _CELL).astype(int).tolist())])


def _rot_of(w):
    n = float(np.linalg.norm(w))
    return np.eye(3) if n < 1e-9 else rot(np.asarray(w) / n, n)


def _rotvec_of(R):
    c = np.clip((np.trace(R) - 1) / 2, -1, 1)
    a = float(np.arccos(c))
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    return v * 0 if a < 1e-9 else v / max(2 * np.sin(a), 1e-9) * a


def _leaning(r, holder, p, roi=VIEW):
    """The flat part leaning on the holder's near end, from a look: Rec(center (of its brim's plane), normal (out of its well),
    up (in its plane, upwards), lean, n) or None. Its brim is the plane nearest the base with the most points; its place the circle of its radius."""
    k = holder.rack
    c, u, v = np.asarray(k['center'], float), np.asarray(k['u'], float), np.asarray(k['v'], float)
    P = r.look(roi)[1]
    qu, qv = (P[:, :2] - c) @ u + k['length'] / 2, (P[:, :2] - c) @ v
    Q = P[(qu > -0.08) & (qu < 0.05) & (np.abs(qv) < p.radius + 0.05) & (P[:, 2] > 0.01)]
    Q = _new_points(Q, np.asarray(_BACKGROUND[r], float)) if len(Q) else Q
    if len(Q) < 150:
        r.log('leaning', found=False, n=int(len(Q)))
        return None
    rng, best = np.random.default_rng(0), None
    for _ in range(400):
        A = Q[rng.choice(len(Q), 3, replace=False)]
        n = np.cross(A[1] - A[0], A[2] - A[0])
        if np.linalg.norm(n) < 1e-6:
            continue
        n = n / np.linalg.norm(n)
        n = n if n[:2] @ u < 0 else -n
        if n[:2] @ -u < 0.6 or not -0.2 < n[2] < 0.75:
            continue
        d = (Q - A[0]) @ n
        on = np.abs(d) < 0.0015
        score = on.sum() - 1.5 * (d > 0.003).sum()               # the brim is the part's front: little lies before it
        if best is None or score > best[0]:
            best = score, on
    if best is None or best[1].sum() < 80:
        r.log('leaning', found=False, n=int(len(Q)))
        return None
    B = Q[best[1]]
    m = B.mean(0)
    n = np.linalg.svd(B - m, full_matrices=False)[2][2]
    n = n if n[:2] @ u < 0 else -n
    up = np.array([0, 0, 1.0]) - n * n[2]
    up = up / np.linalg.norm(up)
    side = np.cross(up, n)
    X = np.c_[(B - m) @ side, (B - m) @ up]
    # the circle of the known radius that holds the points and touches the outermost ones
    o, rad = X.mean(0), float(p.radius)
    for step in (0.004, 0.001, 0.0003):
        grid = o + step * np.array([[i, j] for i in range(-8, 9) for j in range(-8, 9)])
        d = np.linalg.norm(X[None] - grid[:, None], axis=2)
        bins = ((np.arctan2(X[None, :, 1] - grid[:, None, 1], X[None, :, 0] - grid[:, None, 0]) + np.pi) / (2 * np.pi) * 24).astype(int) % 24
        cost = []
        for g in range(len(grid)):
            far = np.full(24, np.nan)
            for b in range(24):
                x = d[g][bins[g] == b]
                if len(x) > 4:
                    far[b] = np.sort(x)[-2]
            e = far[~np.isnan(far)] - rad
            cost.append(np.mean(np.minimum(np.abs(e), 0.008)) + 2 * np.mean(np.maximum(0, d[g] - rad)))
        o = grid[int(np.argmin(cost))]
    centre = m + side * o[0] + up * o[1]
    out = Rec(center=centre, normal=n, up=up, lean=float(np.arcsin(np.clip(n[2], -1, 1))), n=int(len(B)))
    r.log('leaning', found=True, n=out.n, center=np.round(centre, 4), lean_deg=round(np.degrees(out.lean), 1),
          yaw_deg=round(float(np.degrees(np.arccos(np.clip(-(n[:2] @ u) / np.linalg.norm(n[:2]), -1, 1)))), 1))
    return out


@dataclass
class GapPlace:
    """A thin part into a gap between two walls of a rack (made by place_in_gap)."""
    holder: Part
    index: Optional[int]
    enter_clear: float
    hover_clear: float
    descent_speed: float
    wait: float
    look: bool = True
    name: str = 'in gap'

    @property
    def xy(self):
        k = self.holder.rack
        return np.asarray(k['slots'][self.index if self.index is not None else k['free'][0]], float)

    def heights(self, p):
        """Part-centre heights: carried over the rack (its bottom over the walls by enter_clear diameters), at the
        start of the final descent (bottom over the fins by hover_clear diameters), seated."""
        k, D = self.holder.rack, 2 * p.radius
        carry = k['wall_top'] + self.enter_clear * D + D / 2
        hover = max(k['fin_top'] + 0.008, k['fin_top'] + self.hover_clear * D) + D / 2
        seat = k['floor'] + SEAT_ABOVE + D / 2
        return carry, hover, seat

    def _order(self):
        return [int(self.index)] if self.index is not None else list(self.holder.rack['free'])

    def _poses(self, i, ref_local, a_rel, p):
        sc = np.asarray(self.holder.rack['slots'][i], float)
        out = []
        for z in self.heights(p):
            tcp, R, _ = _tilt_pose(np.r_[sc, z], np.pi / 2, ref_local, a_rel)
            out.append((tcp, R))
        return out

    def plan(self, r, p, attempt):
        if p.disc is None:
            raise ValueError(f'place_in_gap: v4 stands a disc (a plate, a saucer) up into a gap; this is a {p.kind}. '
                             f'A board goes into a board\'s slot with place_in_slot')
        order = self._order()

        def check_lean(plan):                              # embodiments change 8
            a_rel = float(wrap(plan.az - np.arctan2(plan.closed_at[1], plan.closed_at[0])))
            q, ok = plan.q_at, True
            for at in self._lean_places(p):
                tcp, R, _ = _tilt_pose(at, np.pi / 2 - LEAN - LEAN_SLIP, plan.ref_local, a_rel)
                ok_i, q = r.reach(tcp, R, q)
                ok &= ok_i
            return ok, 0.0, dict(gap=self._roomy())

        def check(plan):
            # embodiments change 2: the farthest free gap the hand can reach *and* where, letting go at the seat, it
            # stays clear of the rack's walls and fins; if it is clear at none, the one with the most room
            best = None
            for i in order:
                ok, q = True, plan.q_at
                a_rel = float(wrap(plan.az - np.arctan2(plan.closed_at[1], plan.closed_at[0])))
                for tcp, R in self._poses(i, plan.ref_local, a_rel, p):
                    ok_i, q = r.reach(tcp, R, q)
                    ok &= ok_i
                if ok:
                    q = np.array(q, float)
                    q[5] = r.jaw(plan.gap_open)
                    room = self._room(r.hand_points(q))
                    if room >= HAND_CLEAR:
                        return True, 0.0, dict(gap=i, room_mm=round(room * 1000, 1))
                    if best is None or room > best['room']:
                        best = dict(gap=i, room=room, room_mm=round(room * 1000, 1))
            return best is not None, 0.0, dict(gap=None) if best is None else best

        plan = _edge_plan(r, p, attempt, check=check_lean if _short_pads() else check)
        plan.info.update(part_P=np.vstack([p.P, np.c_[p.P[:, :2], np.zeros(len(p.P))]]), turn=0.0, height=p.top,
                         target=self.xy)
        r.log('pick_for', attempt=attempt, kind=p.kind, ok=plan.ok, reason=plan.reason, place=self.name,
              gap=plan.info.get('gap'), room_mm=plan.info.get('room_mm'), az_deg=round(float(np.degrees(plan.az)), 1))
        if plan.ok:
            self._transit(r, plan)
        return plan

    def _room(self, H):
        """How far the hand's points H stay above the rack under them (m; 1.0 if none is over it)."""
        k = self.holder.rack
        d = H[:, :2] - np.asarray(k['center'], float)
        a, b = np.abs(d @ np.asarray(k['u'], float)), np.abs(d @ np.asarray(k['v'], float))
        L, W = k['length'] / 2, k['width'] / 2
        over = (a < L + 0.004) & (b < W + 0.004)
        if not over.any():
            return 1.0
        wall = (a > L - 0.010) | (b > W - 0.010)
        return float((H[over, 2] - np.where(wall[over], k['wall_top'], k['fin_top'])).min())

    def _transit(self, r, plan):
        """From home the pan swings across the rack's direction; swing first at a radius inside the rack's near
        edge, at the grasp's direction, then go out and down to the grasp (v2 rack: seed 1005)."""
        k = self.holder.rack
        c, u, v = np.asarray(k['center']), np.asarray(k['u']), np.asarray(k['v'])
        corners = [c + su * u * k['length'] / 2 + sv * v * k['width'] / 2 for su in (-1, 1) for sv in (-1, 1)]
        near = min(float(np.linalg.norm(x)) for x in corners)
        rad_ = radial(plan.above)
        dist = min(float(np.linalg.norm(plan.above[:2])), near - 0.05)
        for z in (0.10, 0.12, 0.08, 0.06):
            ok, q = r.reach(np.r_[rad_ * dist, max(z, plan.above[2])], plan.R, plan.q_pre)
            if ok:
                r.move_joints(q, 1.2)
                return

    # ------------------------------------------------ embodiments change 8: lean it on the rack, then hold it by its flat brim
    def _roomy(self):
        """The free gap with the fewest neighbours standing next to it (a finger goes down on each side), then the farthest."""
        k = self.holder.rack
        occ = k['occupied']
        free = self._order()
        side = lambda i: sum(bool(occ[j]) for j in (i - 1, i + 1) if 0 <= j < len(occ))
        return min(free, key=lambda i: (side(i), free.index(i)))

    def _lean_places(self, p):
        """The part's middle, standing in front of the rack's near end and leaning on it: carried there, and set down."""
        k = self.holder.rack
        c, u, v = np.asarray(k['center'], float), np.asarray(k['u'], float), np.asarray(k['v'], float)
        Rp, h, b = p.radius, p.top, LEAN
        up = (k['wall_top'] - Rp * np.cos(b) + h * np.sin(b)) / np.cos(b)             # where the wall's edge meets its foot
        out = h * np.cos(b) + up * np.sin(b) - h / 2 * np.cos(b)                   # its middle, in front of the wall
        xy = c - u * (k['length'] / 2 + out + LEAN_GAP)
        z = Rp * np.cos(b) + 0.003
        return [np.r_[xy - u * CARRY_BACK, z + 0.02], np.r_[xy, z]]

    def _lean_it(self, r, held):
        k, p, info = self.holder.rack, held.plan.info['part'], held.plan.info
        u = np.asarray(k['u'], float)
        th = np.pi / 2 - LEAN - LEAN_SLIP
        over, down = self._lean_places(p)
        # 1. stand it up beside where it lay, carry it in front of the rack, set it down leaning
        here, there = r.tcp()[:2], over[:2]
        for f_, z in ((0, 0.5), (0, 0.2), (0.4, 0.5), (0, 1.0), (0.4, 1.0), (0.8, 0.5)):      # where the arm can make the turn
            why = reorient(r, held, th, pivot='grip', to=np.r_[here + f_ * (there - here), over[2] + z * p.radius], T=2.0, keep_above=TABLE_CLEAR)
            if why != 'unreachable':
                break
        if why:
            return why
        a_rel = info['a_rel']
        pa = r.tcp()
        pb = _tilt_pose(over, th, held.ref_local, a_rel)[0]
        ra, rb_, ta, tb = np.hypot(*pa[:2]), np.hypot(*pb[:2]), np.arctan2(pa[1], pa[0]), np.arctan2(pb[1], pb[0])

        def p_sw(s_):
            m = min_jerk(s_)
            rr, tt = ra + m * (rb_ - ra), ta + m * (tb - ta)
            return np.r_[rr * np.cos(tt), rr * np.sin(tt), pa[2] + m * (pb[2] - pa[2])]
        T = max(1.2, np.linalg.norm(pb - pa) / V_CARRY)
        r.follow(p_sw, lambda s_: _tilt_R(np.arctan2(p_sw(s_)[1], p_sw(s_)[0]), th, a_rel), T, w_rot=0.5)
        if not _holding(r, held):
            return 'dropped'
        tcp, R, _ = _tilt_pose(down, th, held.ref_local, a_rel)
        if getattr(r, 'grip_limit', None) is not None:        # embodiments change 9: down until it is felt to stand, no push
            z0 = r.tcp()[2]
            r.hold(0.1)
            r.move_line(np.r_[tcp[:2] - 0.014 * u, z0], R, 0.6)
            r.descend_compliant(tcp[:2] - 0.014 * u, z0, tcp[2] - SET_DEEPER, 1.2, R, lambda s_: 1 - min_jerk(s_), admittance=False)
            r.push_until(np.r_[tcp[:2], r.tcp()[2] + 0.001], R, WALL_N)      # standing on the table: against the wall, until it is felt
        else:
            r.move_line(tcp, R, 0.8)
            r.move_line(tcp + np.r_[LEAN_PUSH * u, 0.0], R, 0.6)
        r.hold(0.2)
        r.open(held.plan.gap_open, 0.4)
        r.hold(0.2)
        r.log('lean', name='let go', at=np.round(down, 4))
        r.move_line(r.tcp() - np.r_[0.03 * u, 0.0] + R[:, 2] * 0.045, R, 1.0)     # both fingers well clear of it before the hand turns
        r.hold(0.6)
        r.move_line(r.tcp() + [0, 0, 0.09], R, 1.0, w_rot=0.1)
        r.hold(0.6)
        r.home()
        return None

    def _by_the_brim(self, r, held):
        k, p, info = self.holder.rack, held.plan.info['part'], held.plan.info
        u = np.asarray(k['u'], float)
        for attempt in range(3):
            why = self._lean_it(r, held)
            if why == 'dropped':                                # straight up first: the hand is low, next to the rack
                r.move_line(r.tcp() + [0, 0, 0.12], r.fk(r.q)[1], 1.2, w_rot=0.1)
                r.hold(0.6)
                r.home()
            # also after a drop: it mostly slips out where the rack stops it, and then leans there already
            f = None if why == 'unreachable' else _leaning(r, self.holder, p)
            if f is not None or why == 'unreachable' or attempt == 2:
                break
            r.home()                                            # it fell: look for it, pick it up and lean it again
            part = see(r).find('disc')
            plan = None if part is None else self.plan(r, part, attempt + 1)
            if plan is None or not plan.ok:
                break
            plan.info['part'], plan.info['gap'] = part, info['gap']
            r.log('lean', name='again', why=why)
            held = grab(r, plan)
            if not held.ok:
                break
        if f is None:
            return why or 'dropped'
        # 2. see how it leans, 3. grip the brim through its thickness from above
        felt, tried = getattr(r, 'push_until', None) is not None, set()
        for attempt in range(BUMP_TRIES if felt else 2):
            f = f if attempt == 0 else _leaning(r, self.holder, p)
            if f is None:
                return 'dropped'
            got, phi = self._grip_brim(r, f, p, info['gap'], tried)
            if got == 'ok':
                break
            if got == 'unreachable' or attempt == (BUMP_TRIES if felt else 2) - 1:
                return 'grasp_miss' if attempt else got
            r.home()
        # 4. up, upright, over the gap
        i = self._gap
        R0, p0 = r.fk(r.q)[1], r.tcp()
        seat, R1 = self._seat(p, i, phi)
        w = _rotvec_of(R1 @ R0.T)
        z_up = seat[2] + k['wall_top'] + 0.012 - k['floor']
        a = np.r_[p0[:2] - 0.01 * u, z_up]
        r.move_line(a, R0, max(0.8, (z_up - p0[2]) / 0.12))
        goal = np.r_[seat[:2], z_up]
        ok, worst = r.follow(lambda s_: a + min_jerk(s_) * (goal - a), lambda s_: _rot_of(min_jerk(s_) * w) @ R0,
                             max(1.2, np.linalg.norm(goal - a) / V_CARRY))
        if not ok:
            r.log('lean', name='over the gap', worst_mm=round(worst * 1000, 1))
        r.hold(0.3)
        if r.gap() < BRIM_T / 2:
            return 'dropped'
        z_to = seat[2]
        T_d = max(1.0, (z_up - z_to) / self.descent_speed)
        seated, dxy, worst, search = r.insert(goal[:2], z_up, z_to, T_d, R1, lambda s_: 1 - min_jerk(s_), search_axis=u)
        r.log('put', place=self.name, gap=int(i), held_up=not bool(seated), searches=len(search),
              offset_mm=np.round(np.asarray(dxy) * 1000, 1).tolist())
        r.hold(self.wait)
        r.open(BRIM_T + 2 * BRIM_OPEN_IN, 0.4)
        r.hold(0.2)
        r.move_line(r.tcp() + [0, 0, 0.06], R1, 1.0)
        r.home()
        return None

    def _seat(self, p, i, phi):
        """(TCP, R) with the part standing in gap i, held at its rim `phi` from the top (towards +v)."""
        k = self.holder.rack
        u, v = np.r_[np.asarray(k['u'], float), 0.0], np.r_[np.asarray(k['v'], float), 0.0]
        e = np.array([0, 0, np.cos(phi)]) + v * np.sin(phi)
        mid = np.r_[np.asarray(k['slots'][i], float), k['floor'] + 0.001 + p.radius]
        return mid - u * p.top / 2 + e * (p.radius - BRIM_EDGE), np.c_[u, np.cross(e, u), e]

    def _grip_brim(self, r, f, p, i, tried=()):
        """A finger on each side of the leaning part's brim, in along its face, close; from the top or from an upper side, wherever the
        hand is clear of what the camera saw, there and later at the gap. ('ok' | 'unreachable' | 'grasp_miss', angle from the top)."""
        k = self.holder.rack
        v = np.r_[np.asarray(k['v'], float), 0.0]
        side = v - f.normal * (v @ f.normal) - f.up * (v @ f.up)
        side = side / np.linalg.norm(side)
        H = _heights(_BACKGROUND[r])
        best = None
        tries = [(phi, off) for off in (0, 10, 20, 30) for phi in (0, 15, -15, 30, -30, 45, -45, 60, -60, 75, -75)]
        for phi, off in [t for t in tries if t not in tried]:      # off: the hand this much more upright than the part, which then gives way
            n, up = f.normal, f.up
            c_, s_ = np.cos(np.radians(off)), np.sin(np.radians(off))
            n, up = n * c_ - up * s_, up * c_ + n * s_
            if n[2] < 0 and off:
                continue
            key, x, phi = (phi, off), -n, np.radians(phi)                    # finger A stands on the well's side (towards the base)
            e = up * np.cos(phi) + side * np.sin(phi)
            R = np.c_[x, np.cross(e, x), e]
            mid = f.center + (f.up * np.cos(phi) + side * np.sin(phi)) * (p.radius - BRIM_EDGE) - f.normal * BRIM_T / 2
            closed = mid - x * BRIM_T / 2
            wide = BRIM_OPEN + 0.012 * s_                   # change 9: wider when the hand is not in line with the brim
            at = closed - x * wide
            ok1, q1 = r.reach(at + e * 0.05, R, r.seed(at))
            ok2, q2 = r.reach(at, R, q1)
            if not (ok1 and ok2):
                continue

            def room(q, gap):
                q = np.array(q, float)
                q[5] = r.jaw(gap)
                P = r.hand_points(q)
                return min(float((P[:, 2] - _under(H, P)).min()), float(P[:, 2].min()))
            there = room(q2, BRIM_T + 2 * wide)
            if best is not None and min(there, HAND_FREE) + HAND_FREE - 0.0007 * off <= best[0]:
                continue                                    # no gap can make this one the best
            seats = []                                      # change 10: which gap, too, depends on where the hand has room
            for j in self._order():
                tcp, Rs = self._seat(p, j, phi)
                ok3, q3 = r.reach(tcp, Rs, q2)
                if ok3:
                    seats.append((min(room(q3, BRIM_T + 2 * BRIM_OPEN_IN), HAND_FREE), j == i, j))
            if not seats:
                continue
            free = [there, max(seats)[0]]
            worth = min(there, HAND_FREE) + free[1] - 0.0007 * off
            if best is None or worth > best[0]:
                best = worth, phi, q1, at, closed, R, e, free, off, wide, key, max(seats)[2]
            if best[0] >= 2 * HAND_FREE:
                break
        if best is None:
            r.log('lean', name='brim out of reach')
            return 'unreachable', 0.0
        _, phi, q1, at, closed, R, e, free, off, wide, key, self._gap = best
        gap = BRIM_T + 2 * wide
        r.move_joints(q1, 1.6, jaw=r.jaw(gap))
        r.hold(0.2)
        if getattr(r, 'push_until', None) is not None:        # embodiments change 10: in until something is felt; then out the same way
            tried.add(key)
            high = r.tcp()
            hit, x_ = r.push_until(at - e * 0.0005, R, BUMP_N, speed=0.02, anywhere=True)
            if hit:
                r.log('lean', name='bumped', angle_deg=round(np.degrees(phi)), more_upright_deg=off, in_mm=round(x_ * 1000, 1), free_mm=np.round(np.array(free) * 1000, 1))
                r.move_line(high, R, 0.8)
                r.move_line(high + [0, 0, 0.06], R, 0.8, w_rot=0.1)
                r.hold(0.6)
                return 'bumped', phi
        else:
            r.move_line(at + e * 0.002, R, 1.0)
        r.hold(0.1)
        g = r.grasp(r.q, at, closed, R, BRIM_T, gap, close_s=0.6, lift=0.02, lift_s=0.6)
        r.log('lean', name='brim', held=bool(g.held), closed=bool(g.closed), gap_mm=round(g.gap * 1000, 1), angle_deg=round(np.degrees(phi)), more_upright_deg=off,
              free_mm=np.round(np.array(free) * 1000, 1))
        if not g.held and getattr(r, 'push_until', None) is not None:
            r.open(gap, 0.4)                                # embodiments change 10: out the way it came before folding home
            r.move_line(r.tcp() + e * 0.06, R, 0.8)
            r.move_line(r.tcp() + [0, 0, 0.06], R, 0.8, w_rot=0.1)
            r.hold(0.6)
        return ('ok' if g.held else 'grasp_miss'), phi

    def insert(self, r, held):
        k = self.holder.rack
        i = held.plan.info.get('gap')
        if i is None:
            return 'unreachable'
        if _short_pads():
            return self._by_the_brim(r, held)
        P_bg = r.look(VIEW)[1]                            # the rack and the parts in it, with nothing over them
        # embodiments change 1: a bulky arm hides part of the rack in this look (it stands over the table with the
        # part in its jaws); what it hides would later pass for the held part. Add the last look from home.
        P_bg = np.vstack([P_bg, _BACKGROUND.get(r, P_bg[:0])])
        p_part = held.plan.info['part']
        D = 2 * p_part.radius
        carry_z, hover_z, seat_z = self.heights(p_part)
        sc = np.asarray(k['slots'][i], float)
        u, v = np.asarray(k['u'], float), np.asarray(k['v'], float)
        # 1. stand the part up while lifting it (reorient about the grip, its lowest point kept off the table)
        a_rel = float(wrap(held.plan.az - np.arctan2(r.tcp()[1], r.tcp()[0])))
        z1 = _tilt_pose(np.r_[held.where(r)[:2], carry_z], np.pi / 2, held.ref_local, a_rel)[0][2]
        why = reorient(r, held, np.pi / 2, pivot='grip', to=np.r_[r.tcp()[:2], z1], T=2.4,
                       keep_above=TABLE_CLEAR)
        if why:
            return why
        a_rel = held.plan.info['a_rel']
        # 2. over the rack: an arc at carry height to above the gap
        pa = r.tcp()
        pb, _, _ = _tilt_pose(np.r_[sc, carry_z], np.pi / 2, held.ref_local, a_rel)
        ra, rb_ = np.hypot(*pa[:2]), np.hypot(*pb[:2])
        ta, tb = np.arctan2(pa[1], pa[0]), np.arctan2(pb[1], pb[0])
        T_sw = max(1.5, (abs(tb - ta) * (ra + rb_) / 2 + abs(rb_ - ra)) / V_CARRY)

        def p_sw(s_):
            m = min_jerk(s_)
            rr, tt = ra + m * (rb_ - ra), ta + m * (tb - ta)
            return np.r_[rr * np.cos(tt), rr * np.sin(tt), pa[2] + m * (pb[2] - pa[2])]
        r.follow(p_sw, lambda s_: _tilt_R(np.arctan2(p_sw(s_)[1], p_sw(s_)[0]), np.pi / 2, a_rel), T_sw, w_rot=0.5)
        if not _holding(r, held):
            return 'dropped'
        # 3. down to the hover height; look at the hanging part and correct its lean and offset (two looks)
        th = np.pi / 2
        ph, Rh, _ = _tilt_pose(np.r_[sc, hover_z], th, held.ref_local, a_rel)
        r.move_line(ph, Rh, max(0.8, (pb[2] - ph[2]) / 0.05))
        r.hold(0.3)
        z_low = None
        for look_i in range(2 if self.look else 0):
            m = look_held(r, held, sc, u, P_bg, box=(0.045, p_part.radius + 0.015), z_min=k['fin_top'] - 0.005)
            if m is None:
                break
            d_th = float(np.clip(m.lean, -MAX_LEAN_FIX, MAX_LEAN_FIX))
            t_ax = np.array([-np.sin(np.arctan2(ph[1], ph[0])), np.cos(np.arctan2(ph[1], ph[0])), 0.0])
            Q2 = r.tcp() + (m.Q - r.tcp()) @ rot(t_ax, -d_th).T          # what the change of pitch does to it
            m2 = _fit_front(Q2, sc, u, v, r.tcp()[2]) or m
            z_mid = m2.z_low + min(0.02, D / 4)
            du = -(m2.front + m2.slope * z_mid + p_part.top / 2)
            dv = -m2.across
            dv = float(np.clip(dv, -0.02, 0.02)) if abs(dv) > 0.003 else 0.0
            if look_i == 1 and abs(du) < 0.0015 and abs(np.degrees(d_th)) < 2.0:
                z_low = m.z_low - r.tcp()[2]
                break
            lift = max(0.0, k['fin_top'] + 0.006 - m2.z_low)
            ph_new = r.tcp() + np.r_[u * du + v * dv, lift]
            Rn = _tilt_R(np.arctan2(ph_new[1], ph_new[0]), th + d_th, a_rel)
            ok_r, _ = r.reach(ph_new, Rn, r.q)
            if not ok_r:
                break
            r.move_line(ph_new, Rn, 0.8)
            r.hold(0.3)
            th, ph, z_low = th + d_th, ph_new, m2.z_low + lift - r.tcp()[2]
        r.log('gap_step', name='looked', tilt_deg=round(float(np.degrees(th)), 1),
              z_low_mm=None if z_low is None else round(z_low * 1000, 1), floor_mm=round(k['floor'] * 1000, 1))
        # 4. down into the gap, giving way sideways and searching along the row if held up
        Ru = _tilt_R(np.arctan2(ph[1], ph[0]), th, a_rel)
        if z_low is not None:
            pz = np.r_[ph[:2], k['floor'] + SEAT_ABOVE_SEEN - z_low]
        else:
            pz = _tilt_pose(np.r_[sc, seat_z], th, held.ref_local, a_rel)[0]
        effort = r.servo_effort()
        T_d = max(1.0, (ph[2] - pz[2]) / self.descent_speed)
        seated, off, worst, search = r.insert(ph[:2], ph[2], pz[2], T_d, Ru, lambda s_: 1 - min_jerk(s_),
                                              search_axis=u)
        r.log('put', place=self.name, gap=int(i), held_up=not bool(seated), searches=len(search),
              offset_mm=np.round(np.asarray(off) * 1000, 1).tolist())
        r.hold(self.wait)
        r.log('gap_step', name='seated')
        # 5. let go: relax, open, step the inner pad off, back out towards the base, up, fold away
        r.relax(Ru, effort)
        r.log('gap_step', name='relaxed')
        r.open(held.plan.gap_open, 0.4)
        r.hold(0.2)
        r.log('gap_step', name='opened', gap_mm=round(r.gap() * 1000, 1))
        p = r.tcp()
        r.move_line(p - [0, 0, STEP_OFF], Ru, 0.4)
        r.move_line(p - [0, 0, STEP_OFF] + Ru[:, 2] * BACK_OUT, Ru, 1.0)
        r.log('gap_step', name='backed_out')
        r.move_line(r.tcp() + [0, 0, 0.04], Ru, 0.6, w_rot=0.1)
        r.home()
        return None


def place_in_gap(holder, part, index=None, enter_clear=0.53, hover_clear=0.114, descent_speed=None, wait=None,
                 look=True):
    """A GapPlace: `part` (a disc lying flat: a plate, a saucer) stood up on its edge into a gap between two walls of
    `holder` (a rack part), its face across the row.
    index: which gap (holder.rack.slots[index]); default None: the farthest free gap the arm can reach with the
      grasp (the gripper then never reaches over a part already standing there).
    enter_clear, hover_clear: the part's bottom above the rack's walls when it comes over the rack, and above the
      fins before the final descent, in part diameters (defaults: people putting dishes in a rack).
    descent_speed: m/s of the final descent (default 0.067 / TIME_SCALE); wait: s before letting go (default
      0.55 * TIME_SCALE); look: measure the hanging part and correct its lean and offset before the descent.
    Use: held, why = pick_for(r, part, gp); why = put(r, held, gp)."""
    _part(holder, 'holder')
    _part(part, 'part')
    D = 2 * float(part.radius)
    enter_clear = _num(enter_clear, 'enter_clear', 0.25, 2.5, 'part diameters', '0.4-1.0 (default 0.53)',
                       hint=f'it is a ratio, not metres: {float(enter_clear):g} diameters of this '
                            f'{D * 100:.0f} cm part is {float(enter_clear) * D * 100:.1f} cm. Did you multiply by the '
                            f'diameter? Pass the ratio itself')
    hover_clear = _num(hover_clear, 'hover_clear', 0.05, 1.0, 'part diameters', '0.08-0.3 (default 0.114)',
                       hint=f'it is a ratio, not metres: {float(hover_clear):g} diameters of this '
                            f'{D * 100:.0f} cm part is {float(hover_clear) * D * 100:.1f} cm. Did you multiply by the '
                            f'diameter? Pass the ratio itself')
    if descent_speed is not None:
        descent_speed = _num(descent_speed, 'descent_speed', 0.005, 0.2, 'm/s', '0.02-0.07')
    if wait is not None:
        wait = _num(wait, 'wait', 0.0, 5.0, 's', '0.5-1.5')
    if holder.rack is None:
        raise ValueError(f'place_in_gap: the holder must be a rack (a row of walls with gaps), this is a {holder.kind}')
    k = holder.rack
    if index is not None:
        index = int(index)
        if not 0 <= index < len(k['slots']):
            raise ValueError(f'place_in_gap: index {index} is not a gap of this rack (it has {len(k["slots"])}: '
                             f'0 = nearest the base)')
        if k['occupied'][index]:
            raise ValueError(f'place_in_gap: gap {index} already holds a part; free gaps: {list(k["free"])}')
    if not k['free']:
        raise ValueError('place_in_gap: this rack has no free gap seen')
    return GapPlace(holder, index, float(enter_clear), float(hover_clear),
                    0.067 / TIME_SCALE if descent_speed is None else float(descent_speed),
                    0.55 * TIME_SCALE if wait is None else float(wait), bool(look))


# ---------------------------------------------------------------------- v5: openings, protrusions, slide
OPEN_CELL = 0.002                   # grid cell for a top face's holes (m)
OPEN_GROW = 0.0016                  # a round hole's diameter from its cells' area misses about this much
OPEN_ROUND_RATIO = 1.3              # calibration (sorter, 20 scenes): round holes 1.05-1.24, square 1.51-1.91
OPEN_RECT_FILL = 0.65               # ... else square or rect if its cells fill this much of their rectangle (seen: square
                                    # holes 0.74-0.99, the corners lost to depth smear; a triangle's would be 0.5)
OPEN_SQUARE_TOL = 0.15              # a hole's sides within this fraction (and 4 mm): square (the near bevel is
                                    # seen less: holes look up to 4 mm longer towards the camera)


def _grid_components(mask):
    """4-connected components of True cells: list of (k x 2 int array of cells, touches the border)."""
    H, W = mask.shape
    seen = np.zeros_like(mask, bool)
    out = []
    for i0, j0 in zip(*np.nonzero(mask)):
        if seen[i0, j0]:
            continue
        stack, cells, border = [(i0, j0)], [], False
        seen[i0, j0] = True
        while stack:
            i, j = stack.pop()
            cells.append((i, j))
            border |= i == 0 or j == 0 or i == H - 1 or j == W - 1
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if 0 <= a < H and 0 <= b < W and mask[a, b] and not seen[a, b]:
                    seen[a, b] = True
                    stack.append((a, b))
        out.append((np.array(cells), border))
    return out


def openings(part, min_size=0.008):
    """Holes in the part's top face (a shape sorter's lid, a box with a slot, a pegboard): every region inside the
    top face where the camera sees no top surface. Returns a list of Recs, largest first (empty if none):
      center (xy), xyz (center at the top's height), shape ('round' | 'square' | 'rect' | 'other'),
      size ((length, width) in m; a round's is (d, d)), width (the most that passes: a round's diameter, a
      square's side, a rect's short side), yaw (rad: a side's direction; 0 for round), sym_deg (90 square,
      180 rect, 0 round), area (m^2), floor (height seen inside it, or None).
    min_size: smaller holes (equivalent diameter, m) are noise. Use fits(part, opening) and place_in_opening."""
    _part(part, 'part')
    min_size = _num(min_size, 'min_size', 0.002, 0.1, 'm', '0.005-0.015')
    band, zt = _top_band(part.P, TOP_BAND)
    if len(band) < 40:
        return []
    th, (a0, a1, b0, b1), _ = _rect_fit(band[:, :2])
    u = np.array([np.cos(th), np.sin(th)])
    v = np.array([-u[1], u[0]])
    A, B = band[:, :2] @ u, band[:, :2] @ v
    ia = np.floor((A - a0) / OPEN_CELL).astype(int)
    ib = np.floor((B - b0) / OPEN_CELL).astype(int)
    keep = (ia >= 0) & (ib >= 0) & (ia <= int((a1 - a0) / OPEN_CELL)) & (ib <= int((b1 - b0) / OPEN_CELL))
    H, W = int((a1 - a0) / OPEN_CELL) + 1, int((b1 - b0) / OPEN_CELL) + 1
    filled = np.zeros((H, W), bool)
    filled[ia[keep], ib[keep]] = True
    out = []
    for cells, border in _grid_components(~filled):
        if border:
            continue
        area = len(cells) * OPEN_CELL ** 2
        if 2 * np.sqrt(area / np.pi) < min_size:
            continue
        ca = a0 + (cells[:, 0] + 0.5) * OPEN_CELL
        cb = b0 + (cells[:, 1] + 0.5) * OPEN_CELL
        Q = np.c_[ca, cb] @ np.vstack([u, v])                    # cell centres, world xy
        c = Q.mean(axis=0)
        if len(cells) >= 12:
            th2, (p0, p1, q0, q1), ratio = _rect_fit(Q - c, step_deg=1.0, q=0.0)
        else:
            th2, (p0, p1, q0, q1), ratio = 0.0, (Q[:, 0].min() - c[0], Q[:, 0].max() - c[0],
                                                 Q[:, 1].min() - c[1], Q[:, 1].max() - c[1]), 1.0
        la, lb = p1 - p0 + OPEN_CELL, q1 - q0 + OPEN_CELL           # cell-edge extents
        uu = np.array([np.cos(th2), np.sin(th2)])
        if lb > la:
            la, lb, uu = lb, la, np.array([-uu[1], uu[0]])
        fill = area / max(1e-9, la * lb)
        if ratio < OPEN_ROUND_RATIO and fill > 0.6:
            d = float(np.sqrt(4 * area / np.pi)) + OPEN_GROW
            shape, size, yaw, sym, width = 'round', (d, d), 0.0, 0, d
        elif fill > OPEN_RECT_FILL:
            square = la - lb < max(0.004, OPEN_SQUARE_TOL * lb)
            shape, sym = ('square', 90) if square else ('rect', 180)
            per = np.radians(sym)
            yaw = float((np.arctan2(uu[1], uu[0]) + per / 2) % per - per / 2)
            size, width = (float(la), float(lb)), float(lb)
        else:
            shape, sym, yaw = 'other', 0, 0.0
            size, width = (float(la), float(lb)), float(lb)
        inside = part.P[np.linalg.norm(part.P[:, :2] - c, axis=1) < 0.35 * width]
        low = inside[inside[:, 2] < zt - 0.006]
        out.append(Rec(center=c, xyz=np.r_[c, zt], shape=shape, size=np.asarray(size), width=float(width), yaw=yaw,
                       sym_deg=sym, area=float(area), floor=float(np.median(low[:, 2])) if len(low) >= 5 else None,
                       fill=round(float(fill), 3), ratio=round(float(ratio), 3)))
    return sorted(out, key=lambda o: -o.area)


def _across(part):
    """The most of the part that must pass through an opening, falling straight down: (shape, size)."""
    b = part.box
    if b is None:
        return 'round', 2 * float(part.radius)
    return b['shape'], float(b['size'][1])


def fits(part, opening, margin=0.001):
    """True if `part` (standing as it is) can pass straight down through `opening` (from openings()), turned to
    line up with it if it has sides: a round part through a round or square hole by its diameter, a square-topped
    part through a square hole by its side (turned) or through a round hole by its diagonal."""
    _part(part, 'part')
    shape, w = _across(part)
    if opening.shape == 'round':
        need = w * np.sqrt(2) if shape == 'square' else (np.hypot(*part.box['size']) if shape == 'rect' else w)
        return bool(need + margin < opening.width)
    if opening.shape in ('square', 'rect'):
        if shape == 'rect' and part.box is not None:
            return bool(part.box['size'][0] + margin < opening.size[0] and part.box['size'][1] + margin < opening.size[1])
        return bool(w + margin < opening.width)
    return bool(w + margin < opening.width)


HELD_LOOKS = 2                      # looks at the hanging part over an opening
HELD_DONE = 0.0008                  # ... stop correcting when it is within this of the target (m)
HELD_MAX = 0.008                    # ... a measured offset larger than this is not trusted


def _outline_dist(Q, part, turn):
    """Distance (m) of points Q (k x 2, relative to the part's centre) to the outline of its top face."""
    b = part.box
    if b is None or b['shape'] == 'round':
        R = (float(b['size'][0]) if b is not None else 2 * float(part.radius)) / 2 + 0.0008
        return np.abs(np.linalg.norm(Q, axis=1) - R)
    a = float(b['yaw']) + float(turn)
    u = np.array([np.cos(a), np.sin(a)])
    v = np.array([-u[1], u[0]])
    x, y = np.abs(Q @ u) - b['size'][0] / 2, np.abs(Q @ v) - b['size'][1] / 2
    out = np.hypot(np.maximum(x, 0), np.maximum(y, 0))
    return np.where((x < 0) & (y < 0), -np.maximum(x, y), out)


def _held_xy(r, held, part, pads_above):
    """Where the hanging part's middle is (xy), from one look: its side below the pads (no gripper there), fitted
    with the outline of its top face (the camera sees the near sides only). None if too few points."""
    now = held.where(r)
    zb = float(now[2])
    _, P = r.look(VIEW)
    rad = 0.8 * float(np.hypot(part.length, part.width)) + 0.006
    k = (np.linalg.norm(P[:, :2] - now[:2], axis=1) < rad) & (P[:, 2] > zb + 0.0015) & \
        (P[:, 2] < zb + max(0.004, pads_above - 0.002))
    Q = P[k, :2]
    if len(Q) < 25:
        return None, len(Q)
    best = None
    for step_ in (0.001, 0.00025):
        c0 = now[:2] if best is None else best[1]
        g = np.arange(-6, 6.01, 1.0) * step_ if best is None else np.arange(-4, 4.01, 1.0) * step_
        for dx in g:
            for dy in g:
                c = c0 + [dx, dy]
                cost = float(np.mean(np.minimum(_outline_dist(Q - c, part, held.turn), 0.004) ** 2))
                if best is None or cost < best[0]:
                    best = (cost, c)
    return best[1], len(Q)


def _correct_held(r, held, xy, place):
    """Over the place: look at the hanging part and move it so its middle is over xy (up to HELD_LOOKS times)."""
    part = held.plan.info.get('part')
    if part is None:
        return
    pads = place.pads_above if place.pads_above is not None else 0.012
    for i in range(HELD_LOOKS):
        c, n = _held_xy(r, held, part, pads)
        if c is None:
            r.log('held_look', i=i, ok=False, points=n)
            return
        err = np.asarray(xy, float)[:2] - c
        r.log('held_look', i=i, ok=True, points=n, err_mm=np.round(err * 1000, 1).tolist())
        if np.linalg.norm(err) < HELD_DONE or np.linalg.norm(err) > HELD_MAX:
            return
        now = held.where(r)
        off = np.r_[c - now[:2], 0.0]                 # where the part is, against where the grasp put it
        held.ref_local = held.ref_local + held.R().T @ off    # later moves (lower) use the measured position
        move_object(r, held, np.r_[xy[:2], now[2]], T=0.6)
        r.hold(0.3)


def place_in_opening(holder, opening, part, depth=0.009, hover=0.008, descent_speed=0.02, look=True):
    """A Place that puts `part` down into `opening` (from openings(holder)): carried over the holder, its bottom
    `hover` m above the holder's top, turned to line up with a square or rect hole, lowered until its bottom is
    `depth` m below the holder's top (giving way sideways at the hole's edge), then let go (it drops in).
    look: over the opening, look at the hanging part (its side below the pads) and move it over the opening's
    middle (twice at most) before the descent.
    pick_for(r, part, place) then grips the part high enough that the pads stay above the hole's rim.
    Raises ValueError if the part does not fit through the opening (see fits)."""
    _part(holder, 'holder')
    _part(part, 'part')
    if not isinstance(opening, dict) or 'shape' not in opening:
        raise TypeError('place_in_opening: opening must be one of openings(holder)')
    depth = _num(depth, 'depth', 0.0, 0.05, 'm', '0.005-0.015 (how far the part goes in before letting go)')
    hover = _num(hover, 'hover', 0.002, 0.08, 'm', '0.005-0.02 (the part\'s bottom above the holder\'s top)')
    descent_speed = _num(descent_speed, 'descent_speed', 0.002, 0.2, 'm/s', '0.01-0.03')
    if not fits(part, opening):
        shape, w = _across(part)
        raise ValueError(f'place_in_opening: this {shape} part ({w * 1000:.0f} mm across) does not pass through this '
                         f'{opening.shape} opening ({opening.width * 1000:.0f} mm): try another opening (fits(part, o))')
    top = float(holder.box['top']) if holder.box is not None else float(holder.top)
    orient = None
    if part.box is not None and part.box['shape'] in ('square', 'rect') and opening.shape in ('square', 'rect'):
        orient = ('faces', float(opening.yaw))
    xy = np.asarray(opening.center, float)
    rad = float(np.hypot(holder.length, holder.width)) / 2 + 0.01
    pl = Place(xy, top - depth, top + hover, [(np.asarray(holder.center, float), rad, top)], orient, False,
               descent_speed, f'in {opening.shape} opening', compliant=True, pads_above=depth + 0.006,
               look=bool(look))
    return pl


PROT_OUT = 0.003                    # protrusion: points this far outside the top face's outline (m) ...
PROT_LOW = 0.006                    # ... and this far above the table


def protrusions(part, min_reach=0.006):
    """Things sticking out of the part's sides below its top (a drawer's knob, a handle, a tab): clusters of its
    points outside the outline of its top face. Returns a list of Recs, largest first (empty if none):
      center (xy of the middle of what sticks out), base (xy where it leaves the face), normal (xy unit vector out
      of that face), az (of normal), reach (how far it sticks out, m), width (along the face, m), top and bottom
      (heights seen), z (its middle's height: top - width / 2, for a round knob), xyz (center at z), n (points).
    Needs a part with a box fit (a block). Use slide(r, part, feature, distance) to pull or push it."""
    _part(part, 'part')
    min_reach = _num(min_reach, 'min_reach', 0.001, 0.1, 'm', '0.004-0.01')
    b = part.box
    if b is None:
        raise ValueError(f'protrusions: this {part.kind} has no straight-sided top face seen (part.box is None)')
    u, v, c = np.asarray(b['u']), np.asarray(b['v']), np.asarray(b['center'])
    L, W = float(b['size'][0]), float(b['size'][1])
    P = part.P[part.P[:, 2] > PROT_LOW]
    a, bb = (P[:, :2] - c) @ u, (P[:, :2] - c) @ v
    out_a, out_b = np.abs(a) - L / 2, np.abs(bb) - W / 2
    sel = (np.maximum(out_a, out_b) > PROT_OUT) & (P[:, 2] < b['top'] - 0.004)
    Q = P[sel]
    if len(Q) < 10:
        return []
    cell = 0.003
    ij = np.floor(Q[:, :2] / cell).astype(int)
    ij0 = ij.min(axis=0)
    G = np.zeros(tuple(ij.max(axis=0) - ij0 + 1), bool)
    G[ij[:, 0] - ij0[0], ij[:, 1] - ij0[1]] = True
    lab = -np.ones(G.shape, int)
    comps = _grid_components(G)
    for k, (cells, _) in enumerate(comps):
        lab[cells[:, 0], cells[:, 1]] = k
    pl = lab[ij[:, 0] - ij0[0], ij[:, 1] - ij0[1]]
    res = []
    for k in range(len(comps)):
        X = Q[pl == k]
        if len(X) < 12:
            continue
        xa, xb = (X[:, :2] - c) @ u, (X[:, :2] - c) @ v
        oa, ob = np.median(np.abs(xa)) - L / 2, np.median(np.abs(xb)) - W / 2
        if oa >= ob:
            n = u * np.sign(np.median(xa))
            half, along = L / 2, xb
            t = v
        else:
            n = v * np.sign(np.median(xb))
            half, along = W / 2, xa
            t = u
        d_out = (X[:, :2] - c) @ n - half
        reach = float(np.percentile(d_out, 98))
        if reach < min_reach:
            continue
        a_lo, a_hi = np.percentile(along, [2, 98])
        width = float(a_hi - a_lo)
        mid = float((a_lo + a_hi) / 2)
        base_xy = c + n * half + t * mid
        top, bottom = float(np.percentile(X[:, 2], 98)), float(np.percentile(X[:, 2], 2))
        z = max(bottom, top - width / 2)
        cen = base_xy + n * reach / 2
        res.append(Rec(center=cen, base=base_xy, normal=n, az=float(np.arctan2(n[1], n[0])), reach=reach,
                       width=width, top=top, bottom=bottom, z=z, xyz=np.r_[cen, z], n=int(len(X))))
    return sorted(res, key=lambda f: -f.n)


SLIDE_STEP = 0.004                  # m per step of a slide
SLIDE_ADAPT = 0.0                   # slide: weight of the hand's measured motion in a pull direction update. Off:
                                    # this arm is stiff (position-controlled), so its motion follows the command,
                                    # not the rail; 0.3 turned pulls 7-10 deg off and dragged cabinets 13-20 mm
SLIDE_LAG = 0.003                   # the hand this far behind the command ...
SLIDE_ADV = 0.4                     # ... and its last step advanced less than this part of the step: an end stop
                                    # (breaking loose on the first step lags 2-4 mm but still advances 1-2.4 mm)
PAD_HALF_W = 0.008                  # the fixed pad's half width across the closing direction (kit: sim/scene.py)
SLIDE_FACE_GAP = 0.001              # grip a protrusion with the pad's back edge at least this far off the face ...
SLIDE_OVERHANG = 0.004              # ... and its centre at most this far past the tip: centred between the two, an
                                    # error of +-7 mm along an 18-22 mm knob is taken (a pad over the face lands
                                    # on its top edge: an open drawer was pushed shut, 3 of 20)
SLIDE_CLEAR = 0.012                 # after a slide: the pads rise this far above the part's top before folding home
SLIDE_STEP_OFF = 0.010              # ... after stepping the fixed pad this far off the feature
SLIDE_REFIND = 0.05                 # before the grasp, look for the feature this far along its axis from where given


def slide(r, part, feature, distance, speed=0.03, stop_lag=SLIDE_LAG, look=True, roi=VIEW):
    """Grasp `feature` (one of protrusions(part): a drawer's knob, a handle) with the jaws closing along the face it
    sticks out of, move it `distance` m along the feature's normal (> 0: pull it out, < 0: push it in) at `speed`
    m/s, in 4 mm steps, let go and fold away. After each step the direction is re-estimated from how the hand
    actually moved (a drawer runs on its own rail), and the slide stops early if the hand lags the command by more
    than stop_lag m (an end stop, or something blocking). look: see() again afterwards and measure how far the
    part's far side (away from the feature) moved (a drawer's cabinet should not move).
    Returns (Rec(moved (m along the pull direction, + = out: where the feature is seen after letting go, or, if not
    seen or look=False, how far the hand moved), hand_moved (m), stopped ('distance' | 'resistance'), direction (xy),
    part_shift (m, or None), scene (the new look, or None), feature (the feature where it is now: moved by `moved`;
    pass it to the next slide), part (the part in the new look, or None)), None) or (None, Why label)."""
    _part(part, 'part')
    if not isinstance(feature, dict) or 'normal' not in feature:
        raise TypeError('slide: feature must be one of protrusions(part)')
    distance = _num(distance, 'distance', -0.2, 0.2, 'm', '-0.1 to 0.1 (+ pulls out, - pushes in)')
    speed = _num(speed, 'speed', 0.005, 0.1, 'm/s', '0.02-0.05')
    stop_lag = _num(stop_lag, 'stop_lag', 0.0005, 0.02, 'm', '0.002-0.005')
    n = np.asarray(feature['normal'], float)
    t = np.array([-n[1], n[0]])
    # look again first: the feature may have moved since it was seen (a drawer bumped while something was put in)
    _, P0 = r.look(roi)
    pre = _track_feature(P0, feature, n, search=SLIDE_REFIND)
    if pre is not None:
        feature = Rec(**{k: v for k, v in feature.items()})
        off0 = n * pre.along + t * pre.side
        for key in ('center', 'base'):
            feature[key] = np.asarray(feature[key], float) + off0
        feature['xyz'] = np.r_[feature['center'], float(feature['z'])]
    r.log('slide_refind', seen=pre is not None, along_mm=None if pre is None else round(pre.along * 1000, 1),
          side_mm=None if pre is None else round(pre.side * 1000, 1))
    reach_ = float(feature['reach'])
    grip_xy = np.asarray(feature['base'], float) + n * (PAD_HALF_W + SLIDE_FACE_GAP + reach_ + SLIDE_OVERHANG) / 2
    k = np.r_[grip_xy, float(feature['z'])]
    yaw = float(np.arctan2(t[1], t[0]))
    top = float(part.box['top'] if part.box is not None else part.top)
    w = float(min(feature['width'], 2 * (feature['top'] - feature['z']) + 1e-3, MAX_GRASP_WIDTH))
    far0 = _far_side(part, n)

    def find(attempt):
        plan = plan_grasp(r, k[:2], w, top + 0.005, z=k[2], floor=k[2] - w / 2, ref=k, az=[yaw, yaw + np.pi],
                          later=[pose(k + np.r_[n * distance, 0.0])], first_ok=False, flip=attempt % 2 == 1)
        _via_above(r, plan, part, own_top=True)           # come in from above, not through the part
        return plan

    held, why = pick(r, find, retries=2, tag='slide_grasp', lift=0.0, track_max=None)
    if held is None:
        r.log('refusal', what='slide', label=str(why), detail='the grasp of the feature failed')
        return None, Why(why, f'slide: the grasp of the {feature["width"] * 1000:.0f} mm feature failed ({why})')
    R = held.R()
    d = n * np.sign(distance)
    p0 = r.tcp().copy()
    m0 = r.tcp_measured().copy()
    cmd = p0.copy()
    m_prev = m0.copy()
    stopped, n_steps = 'distance', int(np.ceil(abs(distance) / SLIDE_STEP))
    lag, lags, adv = 0.0, [], []
    for i in range(n_steps):
        stp = min(SLIDE_STEP, abs(distance) - i * SLIDE_STEP)
        cmd = cmd + np.r_[d * stp, 0.0]
        r.move_line(cmd, R, max(0.08, stp / speed))
        m = r.tcp_measured()
        lag = float(np.linalg.norm((cmd - m)[:2]))
        dm = (m - m_prev)[:2]
        lags.append(round(lag * 1000, 1))
        adv.append(round(float(dm @ d) * 1000, 1))
        if SLIDE_ADAPT > 0 and i >= 1 and np.linalg.norm(dm) > 0.001 and dm @ d > 0:
            d_new = (1 - SLIDE_ADAPT) * d + SLIDE_ADAPT * dm / np.linalg.norm(dm)   # the rail's direction, from the hand's motion
            d = d_new / np.linalg.norm(d_new)
        m_prev = m
        if i >= 1 and lag > stop_lag and adv[-1] < SLIDE_ADV * stp * 1000:   # lagging and no longer advancing
            stopped = 'resistance'
            back = np.r_[m[:2], cmd[2]]
            r.move_line(back, R, 0.3)                                # stop pushing: go to where the hand is
            break
    r.hold(0.2)
    moved = float((r.tcp_measured() - m0)[:2] @ n)
    r.log('slide', distance_mm=round(distance * 1000, 1), moved_mm=round(moved * 1000, 1), stopped=stopped,
          lag_mm=round(lag * 1000, 1), lags=lags, adv=adv, dir_change_deg=round(float(np.degrees(np.arccos(np.clip(abs(d @ n), -1, 1)))), 1))
    # step the fixed pad off the feature (only the moving jaw opens: rising with the fixed pad still on a knob
    # shoved a closed cabinet 16-24 mm sideways), up until the pads are clear above the part's top (a drawer's
    # panel stands as tall as its cabinet), then home
    off_ = min(SLIDE_STEP_OFF, 0.5 * (held.plan.gap_open - w))
    let_go(r, held, open_to=held.plan.gap_open, step_off=off_,
           up=max(0.03, top + PAD_HALF_H + SLIDE_CLEAR - r.tcp()[2]))
    off = np.r_[n * moved, 0.0][:2]
    feat = Rec(**{k: v for k, v in feature.items()})
    for key in ('center', 'base'):
        feat[key] = np.asarray(feature[key], float) + off
    feat['xyz'] = np.r_[feat['center'], float(feature['z'])]
    shift, sc, p2, hand = None, None, None, moved
    if look:
        sc = see(r, roi=roi, show=False)
        p2 = sc.get(part) or sc.find(None, near=part.center, within=0.08)
        if p2 is not None:
            far1 = _far_side(p2, n)
            shift = None if far0 is None or far1 is None else round(float(far1 - far0), 4)
        # letting go and leaving can move it again (a drawer by up to 1 cm): find the feature where it is now
        seen = _track_feature(sc.P, feat, n)                  # round where the hand's motion put it
        npts = None if seen is None else seen.points
        if seen is not None:
            moved = hand + seen.along
            off = n * moved + np.array([-n[1], n[0]]) * seen.side
            for key in ('center', 'base'):
                feat[key] = np.asarray(feature[key], float) + off
            feat['xyz'] = np.r_[feat['center'], float(feature['z'])]
        r.log('slide_look', part_found=p2 is not None, far_side_shift_mm=None if shift is None else round(shift * 1000, 1),
              feature_seen=seen is not None, points=npts, hand_mm=round(hand * 1000, 1), moved_mm=round(moved * 1000, 1),
              feature_base=np.round(feat['base'], 4).tolist())
    return Rec(moved=moved, stopped=stopped, direction=d, part_shift=shift, scene=sc, feature=feat, part=p2,
               hand_moved=hand), None


TRACK_HALF = 0.03                   # re-finding a feature: this far to either side of its predicted line (m)


def _track_feature(P, feature, n, search=0.035):
    """Find `feature` (a protrusion) again in the points P of a later look, near where it is predicted (it moved
    with its part along n, e.g. a drawer's knob): within TRACK_HALF to either side of its line and `search` m along
    n, at its own height, its tip is the front-most point (98th percentile along n); its side position is the middle
    of the 2-98 % spread of its outer half. Returns Rec(along (m: the tip's shift along n), side (m), points) or None."""
    base = np.asarray(feature['base'], float)
    t = np.array([-n[1], n[0]])
    reach, top, bot = float(feature['reach']), float(feature['top']), float(feature['bottom'])
    rel = P[:, :2] - base
    s_, l_ = rel @ n, rel @ t
    k = (np.abs(l_) < TRACK_HALF) & (s_ > -search) & (s_ < reach + search) & (P[:, 2] > bot + 0.001) & \
        (P[:, 2] < top + 0.002)
    if k.sum() < 15:
        return None
    tip = float(np.percentile(s_[k], 98))
    outer = k & (s_ > tip - 0.5 * reach)
    if outer.sum() < 8:
        return None
    lo, hi = np.percentile(l_[outer], [2, 98])                  # its sides (a round knob shows one side more)
    return Rec(along=tip - reach, side=float((lo + hi) / 2), points=int(outer.sum()))


def _far_side(part, n):
    """Position (m, along n) of the part's side facing away from n (its back): the 3rd percentile of its points."""
    P = part.P[part.P[:, 2] > PROT_LOW]
    return None if len(P) < 20 else float(np.percentile(P[:, :2] @ n, 3))


__all__ = list(_V2_ALL) + ['np', 'VIEW', 'Z_CUT', 'Part', 'Scene', 'see', 'turn_to', 'Place', 'place_in', 'place_at',
                           'place_on', 'place_aside', 'Rec', 'across', 'SlotPlace', 'place_in_slot', 'PourPlan',
                           'pour_plan', 'pour_into', 'pick_for', 'put', 'check_in', 'point', 'drop_robot',
                           'outline_circle', 'reorient', 'look_held', 'GapPlace', 'place_in_gap',
                           'Why', 'KINDS', 'openings', 'fits', 'place_in_opening', 'protrusions', 'slide']
