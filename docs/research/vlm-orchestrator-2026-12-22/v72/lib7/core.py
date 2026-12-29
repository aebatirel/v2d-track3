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

v6 (milestone 7, grown on the eight dev tasks and on toybox, bridge, stove and corner): what earlier looks saw is
remembered (a part's outline goes with it when it is put down), so parts that touch afterwards are still told apart;
free spots are measured from the held part's own outline (`place_aside`, `place_beside`, `place_across`), a spot that
is taken is refused by name; the hand's fingers keep clear of the neighbours at the grasp and at the release; parts
have a colour; an open box is a 'tray' with straight sides, a square lid has faces; things on a flat top are parts
(`on`); `turn` (a knob) and `push` (a part too wide to grasp); the hanging part's look and the rack's gaps corrected.

v6.1 (milestone 8): a part that did not land where it was meant to (it slid, it leans on another) is looked for and found; points that
belong to no part become a part or are logged; a carry that is out of reach at the height asked for goes lower; `push` always
comes down from above; `scene.get` and `exclude=` take a part's id too.

v7 (milestone 9): a cube standing on a flat disc, a long round part lying on its side and a part inside an open box are told apart; a part
knows the height of what it stands on (`base`); carries and free moves go round what they cannot go over; the calls a model gets wrong are
accepted or answered. paths.py adds the general step: a part moved along its path (a hinge, a track), a long part stood up on its end.

Everything from actions2 (and v1) stays available. See API_v7.md (or, without the general step, API_v7x.md).

    from lib7 import *
"""
import json as _json
import os as _os
import weakref as _weakref

from dataclasses import dataclass, field, replace as _replace
from typing import Optional

import numpy as np

from actions2 import *                       # noqa: F401,F403
from actions2 import __all__ as _V2_ALL
from actions2.skills import OPEN_EXTRA, _as_pose, point
from actions2.watch import step as _step2
from sim.control import min_jerk
from actions.robot import TCP_LOCAL
from scipy.spatial import ConvexHull as _Hull, cKDTree as _Tree
from sim.pick_place import CAM_NOMINAL as _CAM
from sim.tasks_common import RCAL as _CAM_R       # the camera's calibrated pose (what r.look itself uses)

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
        if k in ('length', 'width') and 'size' in self:                 # v7: a box or a hole: its longer and its shorter side
            return float(max(self['size']) if k == 'length' else min(self['size']))
        try:
            return self[k]
        except KeyError:
            raise AttributeError(f"this record has no field '{k}'; its fields are: {', '.join(sorted(self))}") from None


def _rec(d):
    return None if d is None else Rec(d)


PART_FIELDS = ('kind', 'color', 'center', 'top', 'length', 'width', 'axis', 'az', 'normal', 'radius', 'n', 'P', 'rim', 'handle',
               'knob', 'board', 'inside', 'disc', 'rack', 'slot', 'gap', 'box', 'on', 'pointer', 'grip', 'rod', 'base', 'open', 'id', 'xyz')
KINDS = ('board', 'rack', 'cup', 'lid', 'disc', 'tray', 'block', 'knob', 'mark', 'wall')


@dataclass(eq=False)
class Part:
    """One thing on the table, as the camera sees it. Lengths in m, angles in rad, xy in the robot's frame."""
    kind: str                       # 'board' | 'rack' | 'cup' | 'lid' | 'disc' | 'tray' | 'block'; v6, on a flat top:
                                    # 'knob' (a small raised grip) | 'mark' (a flat patch of another colour);
                                    # 'wall' (one straight piece of a fence of several)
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
    color: Optional[str] = None     # v6: its colour's name (COLORS), of its top as the camera sees it
    rgb: Optional[tuple] = None     # v6: ... and its red, green, blue (0-255)
    pointer: Optional[dict] = None  # v6: a knob's nose: az (direction from its middle), seen (False: hidden behind
                                    # the grip, so on the far side)
    grip: Optional[dict] = None     # v6: a knob's grip bar: az (of the bar), length, thickness, top, base (its foot)

    rod: Optional[dict] = None      # v7: a long round part lying on its side: ends a and b (xy; b the narrower), u (a -> b), radius, ...
    base: float = 0.0               # v7: the height of its underside (0: it stands on the table)
    open: Optional[float] = None    # v7: a lid that was swung up: how far (rad; 0: shut)

    def __post_init__(self):
        for k in ('rim', 'handle', 'knob', 'board', 'inside', 'disc', 'rack', 'box', 'pointer', 'grip', 'rod'):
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
        d = object.__getattribute__(self, '__dict__')
        if not k.startswith('_') and 'kind' in d:
            k_ = 'base_top' if k == 'plate_top' else k                  # v7: lid.base_top, block.corners, tray.floor: a field of its one record that has it
            got = [rec[k_] for f in ('knob', 'box', 'inside', 'rim', 'disc', 'board', 'rack', 'rod') for rec in [d.get(f)] if rec is not None and k_ in rec]
            if len(got) == 1:
                return got[0]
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
        s = dict(id=self.id, kind=self.kind, color=self.color, center=np.round(self.center, 4), top=round(self.top, 4),
                 length=round(self.length, 4), width=round(self.width, 4), n=self.n)
        if self.on is not None:
            s['on'] = self.on.id
        if self.base > 0.003:
            s['base'] = round(float(self.base), 4)
        if self.rod is not None:
            s.update(end_a=np.round(self.rod['a'], 4), end_b=np.round(self.rod['b'], 4), rod_r=round(float(self.rod['radius']), 4),
                     narrow_r=None if self.rod['narrow'] is None else round(float(self.rod['narrow']), 4))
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
        if self.pointer is not None:
            s['pointer_deg'] = round(float(np.degrees(self.pointer['az'])), 1)
        if self.grip is not None:
            s['grip_deg'] = round(float(np.degrees(self.grip['az'])), 1)
        if self.box is not None:
            s.update(shape=self.box['shape'], face_deg=round(float(np.degrees(self.box['yaw'])), 1),
                     sym_deg=int(self.box['sym_deg']))
        return s


def _ids(exclude):
    """The ids of `exclude`: a Part, an id, or a list of them (None: nothing)."""
    ex = set()
    for e in [exclude] if isinstance(exclude, (Part, int, np.integer)) or exclude is None else exclude:
        if e is None:                         # v6: a part that was not found: nothing to exclude
            continue
        if isinstance(e, (int, np.integer)):              # v6.1: an id
            ex.add(int(e))
        elif isinstance(e, Part):
            ex.add(e.id)
        else:
            raise TypeError(f'exclude: a Part or a list of Parts, got a {type(e).__name__} in it')
    return ex


_NOTE_TAKEN = ('name', 'phase', 'dt', 'failed', 'error', 'tcp', 'track_mm', 'gap_mm', 'ev', 't')


class step(_step2):
    """actions2's step; v7: s.note('a text') is taken too, and names the log uses itself (tcp, dt, ...) get a '_' behind them."""

    def note(self, *texts, **values):
        for x in texts:
            self.notes[f'note_{len(self.notes)}'] = str(x)
        super().note(**{k + '_' if k in _NOTE_TAKEN else k: v for k, v in values.items()})

    def fail(self, label, *texts, **values):
        out = super().fail(label)
        self.note(*texts, **values)
        if isinstance(label, Why):
            self.notes.setdefault('detail', label.detail)
            return label
        return out


class Scene:
    """What one look saw: `parts` (largest first), the raw points `P` and the image `rgb`."""

    def __init__(self, parts, P, rgb):
        self.parts, self.P, self.rgb = parts, P, rgb

    def all(self, kind=None, color=None, exclude=()):
        if color is not None and color not in COLORS:
            raise ValueError(f"color {color!r} is not a name see() gives; names: {', '.join(COLORS)}")
        if kind is not None and kind not in KINDS:
            raise ValueError(f"kind {kind!r} is not a kind see() gives; kinds: {', '.join(KINDS)} (see() names "
                             f"parts by shape only: a cube, a cabinet or a marker is a 'block')")
        ex = _ids(exclude)
        return [p for p in self.parts if (kind is None or p.kind == kind) and (color is None or p.color == color) and p.id not in ex]

    def find(self, kind=None, near=None, within=None, exclude=(), color=None):
        """The largest part of that kind (any kind if None), or the nearest one to `near` (xy, or a Part) within
        `within` m. None if there is none. exclude: parts (of this look or an earlier one: a part keeps its id while
        it stays where it was) not to return."""
        ex = _ids(exclude)
        c = [p for p in self.all(kind, color) if p.id not in ex]
        if near is not None:
            near = np.asarray(near.center, float) if isinstance(near, Part) else _xy(near, 'near')
            if within is not None:
                within = _num(within, 'within', 0.0, 0.5, 'm', '0.01-0.1')
            c = [p for p in c if within is None or np.linalg.norm(p.center - near) <= within]
            c.sort(key=lambda p: np.linalg.norm(p.center - near))
        return c[0] if c else None

    def get(self, part):
        """The same thing as `part` (a Part from an earlier look, or its id) in this look, or None (moved, or not seen)."""
        pid = part if isinstance(part, (int, np.integer)) and not isinstance(part, bool) else _part(part, 'part').id
        return next((p for p in self.parts if p.id == pid), None)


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


def _box(P, band=None, zt=None):
    """The top face of a block: a rectangle (or a circle) fitted to the points of its top. None if too few."""
    if band is None:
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
    if p.kind in ('lid', 'cup', 'block') and depth < 3:             # v7
        sp = _block_on_plate(o)
        if sp is not None:
            upper, lower = _classify_all(r, sp[0], boards, depth + 1), [_classify(r, sp[1], boards)]
            if lower[0].kind == 'cup':                               # what the thing on it hides reads as a hollow
                lower = [_as_block(sp[1])]
            upper[-1].on = lower[0]
            return upper + lower
    if p.kind != 'block' or depth >= 3:
        return [p]
    sp = _split_stack(o)
    if sp is None:
        return [p]
    upper = _classify_all(r, sp[0], boards, depth + 1)
    lower = _classify_all(r, sp[1], boards, depth + 1, under=True)
    upper[-1].on = lower[0]
    return upper + lower


# ---------------------------------------------------------------------- v7: lying round parts, a block on a flat disc, things in an open box
ROD_LONG = 1.6            # a lying round part is at least this many times its diameter long
ROD_R = (0.0075, 0.03)     # m: its radius (a lying board 8 mm thick fitted 6.5 mm)
ROD_FIT, ROD_SHARE = 0.0015, 0.7     # m: median distance of its points from the round surface, and the share within 2.5 mm


def _rod(o):
    """A long round part lying on its side (a bottle, a pen): the level line at height r whose distance to the points is r. dict: a, b (xy of
    its two ends, b the narrower one), u (unit xy, a -> b), radius, length, body (length of its thick part, from a), narrow (radius of the
    thin part at b, or None); or None: something else."""
    P = o['P']
    if o['length'] < ROD_LONG * o['width'] * 0.8 or not 2 * ROD_R[0] < o['top'] < 2 * ROD_R[1] + 0.004 or len(P) < 150:
        return None
    c = np.median(P[:, :2], axis=0)
    u = np.linalg.eigh(np.cov((P[:, :2] - c).T))[1][:, 1]
    s = (P[:, :2] - c) @ u
    e = np.arange(np.percentile(s, 0.5), np.percentile(s, 99.5) + 0.003, 0.003)
    tops = np.array([np.percentile(P[k, 2], 95) if k.sum() > 5 else np.nan for k in ((s >= a) & (s < a + 0.003) for a in e)])
    if np.isfinite(tops).sum() < 6:
        return None
    n, high = len(tops), float(np.nanpercentile(tops, 75))
    m = max(n // 6, 2)
    if not np.isfinite(tops[:m]).any() or not np.isfinite(tops[-m:]).any():
        return None                                                   # a gap at one end: not one long part
    if np.nanmean(tops[:m]) < np.nanmean(tops[-m:]):                  # the low end is the thin one: call it b
        u, s, tops, e = -u, -s, tops[::-1], -(e[::-1] + 0.003)
    low = [i for i in range(n // 2, n) if tops[i] < high - max(0.003, 0.12 * high)]
    thin = len(low) >= 3 and len(low) >= 0.8 * (n - low[0])
    s_end = e[low[0]] - 0.002 if thin else np.inf
    B = P[(s < s_end) & (P[:, 2] > 0.006)]
    if len(B) < 100:
        return None
    a, off, r0 = float(np.arctan2(u[1], u[0])), 0.0, high / 2
    rb, c0 = r0, B[:, :2].mean(0)
    for _ in range(25):
        nrm, dirn = np.array([-np.sin(a), np.cos(a)]), np.array([np.cos(a), np.sin(a)])
        t, l, h = (B[:, :2] - c0) @ nrm - off, (B[:, :2] - c0) @ dirn, B[:, 2] - rb
        dist = np.maximum(np.hypot(t, h), 1e-6)
        err = dist - rb
        k = (np.abs(err) < 0.004) & (h > -0.6 * rb)
        if k.sum() < 60:
            return None
        w = 0.5 * np.sqrt(k.sum())
        J = np.vstack([np.stack([-t / dist * l, -t / dist, -h / dist - 1], 1)[k], [0, 0, w]])
        x = -np.linalg.lstsq(J, np.r_[err[k], w * (rb - r0)], rcond=None)[0]
        a, off, rb = a + float(np.clip(x[0], -0.1, 0.1)), off + float(x[1]), float(np.clip(rb + x[2], 0.85 * r0, 1.15 * r0))
    dirn, nrm = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
    t, h = (B[:, :2] - c0) @ nrm - off, B[:, 2] - rb
    err = np.abs(np.hypot(t, h) - rb)
    side = np.abs(t) > 0.6 * rb                                       # a flat top has no points that fall off at the sides
    if np.median(err) > ROD_FIT or np.mean(err < 0.0025) < ROD_SHARE or side.sum() < 0.05 * len(t) or not ROD_R[0] <= rb <= ROD_R[1]:
        return None
    lb = (B[:, :2] - c0) @ dirn
    l0, l1 = float(np.percentile(lb, 1.0)), float(np.percentile(lb, 99.5))
    narrow, end = None, l1
    if thin:
        N = P[(s > s_end + 0.004) & (P[:, 2] > 0.006)]
        ln = (N[:, :2] - c0) @ dirn
        l1 = float((c + u * (s_end + 0.002) - c0) @ dirn)
        end = float(np.percentile(ln, 99))
        narrow = float(np.clip(np.median(np.percentile(N[:, 2], 95)) - rb, 0.003, rb))
    if end - l0 < ROD_LONG * 2 * rb:
        return None
    p0 = c0 + nrm * off
    return dict(a=p0 + dirn * l0, b=p0 + dirn * end, u=dirn, radius=rb, length=end - l0, body=l1 - l0, narrow=narrow,
                fit=round(float(np.median(err)), 5))


def _rod_part(o, q):
    return Part('block', center=(q['a'] + q['b']) / 2, top=2 * q['radius'], length=q['length'], width=2 * q['radius'], axis=q['u'],
                n=int(len(o['P'])), P=o['P'], rod=q)


CORNERS = 0.02            # share of a straight-sided top's points that lie in its four corners (square: 0.06, round: 0)


def _block_on_plate(o):
    """A thing with straight sides standing on a wide plate or disc (a cube on a coaster; a round one is a lid's knob): (blob of the
    thing, blob of the plate), or None."""
    k = top_feature(o['P'], min_rise=0.008, r_range=(0.006, 0.04))
    if k is None or k['base_radius'] < 1.5 * k['radius']:
        return None
    P = o['P']
    near = np.linalg.norm(P[:, :2] - k['center'], axis=1) < k['radius'] + 0.006
    up = near & (P[:, 2] > k['base_top'] + 0.003)
    K = P[up]
    if len(K) < 60 or (~up).sum() < 60:
        return None
    bx = _box(K)
    if bx is None or bx['shape'] == 'round' or min(bx['size']) < 0.016:
        return None
    T = K[np.abs(K[:, 2] - bx['top']) < BOX_BAND]                     # a square has points in its corners, a round top or a ball has none
    x, y = np.abs((T[:, :2] - bx['center']) @ bx['u']) / (bx['size'][0] / 2), np.abs((T[:, :2] - bx['center']) @ bx['v']) / (bx['size'][1] / 2)
    if np.mean((x > 0.75) & (y > 0.75)) < CORNERS:
        return None
    low = K[K[:, 2] < k['top'] - 0.004]                               # its sides fall straight down from its top's outline
    if len(low) >= 20:
        d = np.maximum(np.abs((low[:, :2] - bx['center']) @ bx['u']) - bx['size'][0] / 2, np.abs((low[:, :2] - bx['center']) @ bx['v']) - bx['size'][1] / 2)
        if np.percentile(np.abs(d), 60) > 0.003:
            return None
    return _blob(K), _blob(P[~up])


OPEN_AREA = 0.0019        # m2: an opening in a box's top at least this large, ...
OPEN_WIDTH = 0.030        # ... this wide ...
OPEN_DEEP = 0.010         # ... and this deep makes it an open box: a tray
HOLLOW = 0.35             # share of a remembered lid's outline that must now be seen to be hollow: the lid was opened


def _things_in(r, box, boards):
    """What lies in an open box (the tray `box`): points that stand clear above its floor, away from its walls and below 3 cm over its rim."""
    i, P = box.inside, box.P
    q = P[:, :2] - i['center']
    a, b = q @ i['u'], q @ i['v']
    fl = 0.004 if i['floor'] is None else float(i['floor'])
    k = (np.abs(a) < i['size'][0] / 2 - 0.004) & (np.abs(b) < i['size'][1] / 2 - 0.004) & (P[:, 2] > fl + 0.008) & (P[:, 2] < box.top + 0.03)
    if k.sum() < 40:
        return []
    out, taken = [], np.zeros(len(P), bool)
    for c in clusters(P[k], cell=0.003, min_pts=40):
        o = _blob(c)
        if o['width'] < 0.008 or o['length'] < 0.010 or o['top'] < fl + 0.010:
            continue
        ps = _classify_all(r, o, boards)
        ps[-1].on, ps[-1].base = box, fl
        out += ps
        taken |= k & (_Tree(c).query(P)[0] < 0.004)
    if out:
        box.P = P[~taken]
    return out


def _big_hole(p):
    """The largest region of a box's outline without points at its top's height: Rec(center, size (along the box's u, v), floor), or None.
    Small gaps in the walls (the camera's noise) are closed first."""
    from scipy import ndimage
    c, u, v = (np.asarray(p.box[k], float) for k in ('center', 'u', 'v'))
    L, W = np.asarray(p.box['size'], float) / 2
    q = p.P[:, :2] - c
    a, b, at = q @ u, q @ v, np.abs(p.P[:, 2] - p.top) < TOP_BAND
    k = at & (np.abs(a) < L) & (np.abs(b) < W)
    n = (int(2 * L / OPEN_CELL) + 1, int(2 * W / OPEN_CELL) + 1)
    F = np.zeros((n[0] + 4, n[1] + 4), bool)
    F[2 + ((a[k] + L) / OPEN_CELL).astype(int), 2 + ((b[k] + W) / OPEN_CELL).astype(int)] = True
    F = ndimage.binary_closing(F, np.ones((3, 3)))[2:-2, 2:-2]
    lab, m = ndimage.label(~F)
    if not m:
        return None
    i = 1 + int(np.argmax(ndimage.sum(~F, lab, range(1, m + 1))))
    I, J = np.nonzero(lab == i)
    if len(I) * OPEN_CELL ** 2 < OPEN_AREA:
        return None
    edge = (I == 0).sum() + (I == n[0] - 1).sum() + (J == 0).sum() + (J == n[1] - 1).sum()
    a0, a1 = (np.percentile(I, [1, 99]) + [0, 1]) * OPEN_CELL - L
    b0, b1 = (np.percentile(J, [1, 99]) + [0, 1]) * OPEN_CELL - W
    size = np.array([a1 - a0, b1 - b0])
    if edge > 0.15 * 2 * size.sum() / OPEN_CELL or min(size) < OPEN_WIDTH or len(I) * OPEN_CELL ** 2 < 0.75 * size[0] * size[1]:
        return None
    xc, yc = (a0 + a1) / 2, (b0 + b1) / 2
    low = p.P[(np.abs(a - xc) < size[0] / 2 - 0.006) & (np.abs(b - yc) < size[1] / 2 - 0.006) & (p.P[:, 2] < p.top - OPEN_DEEP)]
    if len(low) < 20:
        return None
    return Rec(center=c + u * xc + v * yc, size=size, u=u, v=v, floor=min(float(np.percentile(low[:, 2], 30)), 0.006))


def _hollow(r, p, boards):
    """A block whose top has a large opening is an open box: (the same Part as a tray, what lies in it), or (p, [])."""
    if p.kind != 'block' or p.box is None or p.box['shape'] == 'round' or min(p.box['size']) < OPEN_BOX_MIN or p.top < 0.018:
        return p, []
    w = _big_hole(p)
    if w is None:
        return p, []
    t = _replace(p, kind='tray', inside=dict(center=w.center, size=w.size, u=w.u, v=w.v, floor=w.floor))
    return t, _things_in(r, t, boards)


def _opened(r, o, boards, seen, swung=False):
    """The lid of an earlier look was swung up or is half off: what was under it is an open box now. Parts [the leaning lid, the box, what
    lies in it], or None. The box's outline is the lid's own plate, as remembered. seen: all points of this look.
    swung (v7.1): only lids that move_along swung open, by how they looked when they were shut."""
    st = _state(r)
    if st is None or float(r.t) < st['t']:
        return None
    P = o['P']
    for pid, k in ([(i, dict(part=q)) for i, q in st.get('shut', {}).items()] if swung else list(st.get('known', {}).items())):
        w = k.get('part')
        if w is None or w.kind != 'lid' or w.knob is None or w.box is None or w.box['shape'] == 'round' or w.knob['base_top'] < 0.03 or k.get('put'):
            continue
        c, u, v = (np.asarray(w.box[x], float) for x in ('center', 'u', 'v'))
        L, W = np.asarray(w.box['size'], float) / 2
        zt = float(w.knob['base_top']) - LID_T
        a, b = (P[:, :2] - c) @ u, (P[:, :2] - c) @ v
        if (np.abs(a) < L).sum() < 60 or (np.abs(b) < W).sum() < 60:
            continue
        sa, sb = (seen[:, :2] - c) @ u, (seen[:, :2] - c) @ v
        shut = (np.abs(sa) < L - RING_IN) & (np.abs(sb) < W - RING_IN) & (np.abs(seen[:, 2] - zt - LID_T) < 0.005)
        if len(set(zip(np.floor(sa[shut] / RING_CELL).astype(int).tolist(), np.floor(sb[shut] / RING_CELL).astype(int).tolist()))) \
                > 0.3 * (2 * L - 2 * RING_IN) * (2 * W - 2 * RING_IN) / RING_CELL ** 2:
            continue                                                  # its plate is still there
        inside = (np.abs(a) < L - RING_IN) & (np.abs(b) < W - RING_IN)
        cell = lambda m: set(zip(np.floor(a[m] / RING_CELL).astype(int).tolist(), np.floor(b[m] / RING_CELL).astype(int).tolist()))
        n = (2 * L - 2 * RING_IN) * (2 * W - 2 * RING_IN) / RING_CELL ** 2
        cover = inside & (P[:, 2] > zt - 0.004)
        rim = (np.abs(P[:, 2] - zt) < 0.004) & (np.abs(a) < L + 0.004) & (np.abs(b) < W + 0.004)
        if len(cell(cover)) > (1 - HOLLOW) * n or rim.sum() < 60:
            continue
        lid = (P[:, 2] > zt + 0.005) & (np.abs(a) < L + 0.06) & (np.abs(b) < W + 0.06)
        box = (np.abs(a) < L + 0.004) & (np.abs(b) < W + 0.004) & (P[:, 2] <= zt + 0.005)
        if lid.sum() < 60:                                            # taken away altogether: an ordinary open box
            continue
        # the side the lid leans from, and how far it hides the inside
        T = P[lid]
        ta, tb = (T[:, :2] - c) @ u, (T[:, :2] - c) @ v
        far = max(((float(np.median(x)) * sg / h, x, sg, d, h, g, e) for x, d, h, g, e in ((ta, u, L, W, v), (tb, v, W, L, u)) for sg in (1, -1)),
                  key=lambda y: y[0])
        _, x, sg, d, h, g, e = far
        d = d * sg                                                    # unit xy towards the hinge side
        x = x * sg
        near_wall = np.sort((P[rim][:, :2] - c) @ d)
        front = max(-h, float(np.percentile(near_wall, 2)))           # its outer front face
        edge = min(h, float(np.percentile(x, 3)))                     # up to here it is open from above
        side = np.abs((P[rim][:, :2] - c) @ e)
        half = min(g, float(np.percentile(side, 95)))
        t_ = 0.005                                                    # a wall and the camera's error
        i0, i1 = front + t_, max(edge - 0.001, front + t_ + 0.02)
        in_c = c + d * (i0 + i1) / 2
        low = P[box & inside & (P[:, 2] < zt - 0.010)]
        fl = min(float(np.percentile(low[:, 2], 30)), 0.006) if len(low) > 30 else None
        bx = Rec(**{q: w.box[q] for q in w.box})
        bx['top'] = zt
        tray = Part('tray', center=c, top=zt, length=2 * max(L, W), width=2 * min(L, W), axis=u if L >= W else v, n=int(box.sum()), P=P[box],
                    box=bx, inside=dict(center=in_c, size=np.array([i1 - i0, 2 * (half - t_)]), u=d, v=e, floor=fl))
        # how far the lid is open: the slope of its plate
        s_, z_ = np.sort(x), None
        far_out = P[(~lid) & (~box)]
        plate = T[np.abs((T[:, :2] - c) @ e) > 0.012] if (np.abs((T[:, :2] - c) @ e) > 0.012).sum() > 40 else T
        X = np.c_[(plate[:, :2] - c) @ d, plate[:, 2]]
        m = X.mean(0)
        vec = np.linalg.eigh(np.cov((X - m).T))[1][:, 1]
        vec = vec if vec[1] > 0 else -vec
        ang = float(np.arctan2(vec[1], -vec[0]))                      # 0: shut, pi/2: upright, more: leaning back
        leaning = Part('lid', center=T[:, :2].mean(0), top=float(np.percentile(T[:, 2], 98)), length=2 * g, width=float(np.ptp(np.percentile(x, [2, 98]))),
                       axis=e, n=int(lid.sum()), P=T, open=ang)
        leaning.knob, leaning.id, tray.on = None, pid, None
        r.log('lid_open', lid=pid, open_deg=round(float(np.degrees(ang)), 1), open_part_mm=np.round(tray.inside['size'] * 1000, 1))
        rest = [q for q in (objects(far_out) if len(far_out) > 150 else []) if len(q['P']) > 150 and q['width'] > 0.012]
        return [leaning, tray] + _things_in(r, tray, boards) + [q for b_ in rest for q in _classify_all(r, b_, boards)]
    return None


def _as_block(o):
    base = dict(center=np.asarray(o['center'], float), top=float(o['top']), length=float(o['length']),
                width=float(o['width']), axis=np.asarray(o['axis'], float), n=int(o['n']), P=o['P'])
    bx = _box(o['P'])
    if bx is not None:
        base.update(center=np.asarray(bx['center'], float), top=float(bx['top']), length=float(bx['size'][0]),
                    width=float(bx['size'][1]), axis=np.asarray(bx['u'], float))
    return Part('block', box=bx, **base)


def _solid(o):
    """Its top face is closed: most of the area between its sides is at the top's height."""
    band, zt = _top_band(o['P'], TOP_BAND)
    if len(band) < 60:
        return False
    th, (a0, a1, b0, b1), _ = _rect_fit(band[:, :2])
    u = np.array([np.cos(th), np.sin(th)])
    a, b = band[:, :2] @ u, band[:, :2] @ np.array([-u[1], u[0]])
    m = RING_IN
    if a1 - a0 < 3 * m or b1 - b0 < 3 * m:
        return False
    k = (a > a0 + m) & (a < a1 - m) & (b > b0 + m) & (b < b1 - m)
    cells = set(zip((a[k] / RING_CELL).astype(int).tolist(), (b[k] / RING_CELL).astype(int).tolist()))
    return len(cells) > 0.6 * (a1 - a0 - 2 * m) * (b1 - b0 - 2 * m) / RING_CELL ** 2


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
    if rk is not None and not _box_with_things(o) and not _was_shut(r, base['center']):
        base['center'] = np.asarray(rk['center'], float)
        base['top'] = float(rk['wall_top'])
        base['axis'] = np.asarray(rk['u'], float)
        base['length'], base['width'] = float(rk['length']), float(rk['width'])
        return Part('rack', rack=rk, **base)
    rim = _rim(r, o['P'])
    if rim is not None and rim['circ'] >= RIM_CIRC and not _square_rim(o['P'], rim):
        inner = o['P'][np.linalg.norm(o['P'][:, :2] - rim['center'], axis=1) < 0.6 * rim['radius']]
        if len(inner) < 10 or np.median(inner[:, 2]) < rim['height'] - 0.01:     # hollow: a cup, bowl or pot
            base['center'] = np.asarray(rim['center'], float)
            base['top'] = float(rim['height'])
            return Part('cup', rim=rim, handle=_handle(o, rim), **base)
    k = top_feature(o['P'], min_rise=0.008, r_range=(0.006, 0.02))
    if k is not None and k['base_radius'] > 2 * k['radius']:
        base['center'] = np.asarray(k['center'], float)
        pb = _plate_box(o['P'], k)
        if pb is not None and pb['shape'] != 'round':
            base['axis'] = np.asarray(pb['u'], float)
        return Part('lid', knob=k, box=pb, **base)
    ob = _open_box(o)
    if ob is not None:
        base.update(center=np.asarray(ob['center'], float), top=float(ob['top']), length=float(ob['size'][0]),
                    width=float(ob['size'][1]), axis=np.asarray(ob['u'], float))
        return Part('tray', box=ob, inside=dict(center=np.asarray(ob['center'], float), size=ob['inner'],
                                                 floor=ob['floor']), **base)
    dk = _disc(o)
    if dk is not None:
        base['center'] = np.asarray(dk['center'], float)
        base['top'] = float(dk['top'])
        return Part('disc', disc=dk, **base)
    if base['top'] < TRAY_MAX_TOP and base['length'] > TRAY_MIN_LEN and base['width'] > TRAY_MIN_W:
        if _solid(o):
            return _as_block(o)                           # v6: closed on top: a box, not a container
        band = o['P'][o['P'][:, 2] > base['top'] - 0.006]
        lo, hi = np.percentile(band[:, :2], 2, axis=0), np.percentile(band[:, :2], 98, axis=0)
        base['center'] = (lo + hi) / 2
        return Part('tray', inside=dict(center=(lo + hi) / 2, size=hi - lo), **base)
    return _as_block(o)                               # v5: a block's top face (its sides, its true size)


# ---------------------------------------------------------------------- v6: colours
COLORS = ('black', 'grey', 'white', 'red', 'orange', 'yellow', 'green', 'blue', 'purple', 'pink', 'brown', 'beige')
CAM_FOVY = 55.0           # the camera's vertical field of view (deg): its data sheet


def _pixels(P, shape):
    """Image (row, column) of each point of a look, by the camera's calibrated pose."""
    H, W = shape[:2]
    f_ = 0.5 * H / np.tan(np.radians(CAM_FOVY) / 2)
    pc = (np.atleast_2d(P) - np.asarray(_CAM['pos'], float)) @ np.asarray(_CAM_R)
    z = -pc[:, 2]
    c = np.clip((W / 2 + f_ * pc[:, 0] / z).astype(int), 0, W - 1)
    r_ = np.clip((H / 2 - f_ * pc[:, 1] / z).astype(int), 0, H - 1)
    return r_, c


def _rgb_at(P, rgb):
    r_, c = _pixels(P, rgb.shape)
    return rgb[r_, c].astype(float)


def color_name(rgb):
    """The name (one of COLORS) of a red, green, blue triple (0-255)."""
    R, G, B = [float(x) / 255 for x in rgb]
    mx, mn = max(R, G, B), min(R, G, B)
    v, d = mx, mx - mn
    sat = 0.0 if mx <= 0 else d / mx
    if v < 0.2:
        return 'black'
    if d < 1e-6:
        h = 0.0
    elif mx == R:
        h = 60 * (((G - B) / d) % 6)
    elif mx == G:
        h = 60 * ((B - R) / d + 2)
    else:
        h = 60 * ((R - G) / d + 4)
    if sat < 0.15:
        return 'white' if v > 0.8 else 'grey'
    if h < 14 or h >= 345:
        return 'pink' if sat < 0.55 and v > 0.7 else 'red'
    if h < 42:
        if sat < 0.42:
            return 'beige' if v > 0.55 else 'brown'
        return 'orange' if v > 0.75 and sat > 0.6 else 'brown'
    if h < 68:
        return 'beige' if sat < 0.42 else 'yellow'
    if h < 170:
        return 'green'
    if h < 255:
        return 'blue'
    if h < 300:
        return 'purple'
    return 'pink'


def _paint(parts, rgb):
    """Give each part the colour of its top face (a lid: of its plate)."""
    for p in parts:
        z = float(p.knob['base_top']) if p.knob is not None else None
        band = _top_band(p.P, TOP_BAND)[0] if z is None else p.P[np.abs(p.P[:, 2] - z) < TOP_BAND]
        if len(band) < 5:
            band = p.P
        c = np.median(_rgb_at(band, rgb), axis=0)
        p.rgb = tuple(int(x) for x in c)
        p.color = color_name(c)


# ---------------------------------------------------------------------- v6: an open box
OPEN_BOX_MIN = 0.045      # an open box is at least this wide outside (m)
RING_IN = 0.010           # its inside starts this far from its outline (walls up to 8 mm)
RING_CELL = 0.003


def _corners_seen(band, bx):
    """At how many of the fitted rectangle's corners points of the top band lie (a round rim has none there)."""
    return sum(int((np.linalg.norm(band[:, :2] - c, axis=1) < 0.008).sum() >= 4) for c in bx['corners'])


def _open_box(o):
    """A box without a lid: straight walls all round, no top face between them. dict like _box plus inner (inside
    length, width), floor (its inside floor's height, None if not seen); or None."""
    band, zt = _top_band(o['P'], TOP_BAND)
    if len(band) < 60 or zt < 0.012:
        return None
    bx = _box(o['P'])
    if bx is None or bx['shape'] == 'round' or min(bx['size']) < OPEN_BOX_MIN:
        return None
    a, b = (band[:, :2] - bx['center']) @ bx['u'], (band[:, :2] - bx['center']) @ bx['v']
    L, W = bx['size'] / 2
    ia, ib = np.floor(a / RING_CELL).astype(int), np.floor(b / RING_CELL).astype(int)
    inner = (np.abs(a) < L - RING_IN) & (np.abs(b) < W - RING_IN)
    n_in = max(1.0, (2 * L - 2 * RING_IN) * (2 * W - 2 * RING_IN) / RING_CELL ** 2)
    if len(set(zip(ia[inner].tolist(), ib[inner].tolist()))) / n_in > 0.15:
        return None
    for out_, along, half in ((L - a, ib, W), (L + a, ib, W), (W - b, ia, L), (W + b, ia, L)):
        near = out_ < RING_IN * 0.7
        if len(set(along[near].tolist())) < 0.6 * 2 * half / RING_CELL:
            return None
    if _corners_seen(band, bx) < 3:
        return None
    edge = np.minimum(L - np.abs(a), W - np.abs(b))
    wall = float(np.clip(np.percentile(edge[edge < RING_IN], 95), 0.002, RING_IN))
    Q = o['P']
    qa, qb = (Q[:, :2] - bx['center']) @ bx['u'], (Q[:, :2] - bx['center']) @ bx['v']
    low = Q[(np.abs(qa) < L - RING_IN) & (np.abs(qb) < W - RING_IN) & (Q[:, 2] < zt - 0.010)]
    cov = 0.0 if not len(low) else len(set(map(tuple, np.floor(low[:, :2] / RING_CELL).astype(int).tolist()))) / n_in
    bx.update(inner=np.asarray(bx['size']) - 2 * wall, wall=wall,
              floor=float(np.percentile(low[:, 2], 30)) if cov > 0.5 else None)
    return bx


def _was_shut(r, xy):
    """v7.1: a lid was slid off the thing that stands here: it is a box, however its walls and what lies in it look this time, and no rack."""
    return any(np.linalg.norm(np.asarray(xy, float)[:2] - c) < 0.04 for c in (_state(r) or {}).get('boxes', ()))


def _box_with_things(o):
    """v6.1: an open box whose inside holds only small things: nothing near the walls' height runs from side to side, as a rack's walls do."""
    ob = _open_box(o)
    if ob is None:
        return False
    q = o['P'][:, :2] - ob['center']
    a, b = q @ ob['u'], q @ ob['v']
    La, Lb = np.asarray(ob['size']) / 2 - 0.010
    k = (np.abs(a) < La) & (np.abs(b) < Lb) & (o['P'][:, 2] > ob['top'] - 0.015)
    if k.sum() < 20:
        return True
    span = max(np.ptp(np.percentile(a[k], [3, 97])) / (2 * La), np.ptp(np.percentile(b[k], [3, 97])) / (2 * Lb))
    return bool(span < 0.7)


def _square_rim(P, rim):
    """The top ring is a square's, not a circle's."""
    return _open_box(dict(P=P)) is not None


def _plate_box(P, k):
    """The outline of a lid's plate (a square lid has faces, a round one none)."""
    band = P[np.abs(P[:, 2] - float(k['base_top'])) < BOX_BAND]
    return None if len(band) < 40 else _box(P, band=band, zt=float(k['base_top']))


# ---------------------------------------------------------------------- v6: things on a flat top
SURF_MIN, SURF_TOP = 0.07, 0.07     # m: a flat top at least this wide both ways, at most this high, is searched
SURF_SHARE = 0.55         # ... if at least this share of its outline is at one height
SURF_CELL = 0.002
SURF_WALLED = 0.35        # raised share of the outer 8 mm: more is a wall round it
RAISED = 0.0045           # m above the top: a raised thing (averaged over 3 x 3 cells); lower ones are flat patches
MARK_MIN = 12             # cells (of 4 mm2 / 1): the smallest patch or raised thing
KNOB_R, KNOB_RISE = 0.024, 0.028    # m: a knob is at most this big
NOSE_UP, NOSE_DOWN = 2.2, 1.0   # evidence (log-likelihood) per raised / flat point just beyond the rim: nose, no nose
NOSE_SURE, NOSE_MAX = 3.0, 15.0 # the least evidence to name the end the nose is at; the most one look or memory counts


def _near_components(m, gap=2):
    """Connected cells of m, pieces up to 2 * gap cells apart taken together (a grip hides part of its own foot)."""
    from scipy import ndimage
    lab, n = ndimage.label(ndimage.binary_dilation(m, np.ones((3, 3)), iterations=gap), np.ones((3, 3)))
    return [np.argwhere(m & (lab == i)) for i in range(1, n + 1)]


def _smooth(A, W):
    """3 x 3 mean of A with weights W."""
    from scipy import ndimage
    k = np.ones((3, 3))
    n = ndimage.convolve(W, k, mode='constant')
    return np.where(n > 0, ndimage.convolve(A * W, k, mode='constant') / np.maximum(n, 1e-9), np.nan)


def _surface(o, rgb):
    """A flat top with things on it: (the slab's Part, [Parts on it]), or None. Raised things and patches of another
    colour, each with on = the slab."""
    P = o['P']
    if o['length'] < SURF_MIN or o['width'] < SURF_MIN or len(P) < 800:
        return None
    if _rack(o) is not None or _open_box(o) is not None:     # the floor between walls is no table top
        return None
    h, e = np.histogram(P[:, 2], bins=np.arange(0.006, 0.2, 0.001))
    h = np.convolve(h, np.ones(3), 'same')
    h0 = float(e[int(np.argmax(h))] + 0.0005)
    for _ in range(3):
        h0 = float(np.median(P[np.abs(P[:, 2] - h0) < 0.003, 2]))
    if h0 > SURF_TOP:
        return None
    face = P[np.abs(P[:, 2] - h0) < BOX_BAND]
    bx = _box(P, band=face, zt=h0)
    if bx is None or bx['shape'] == 'round' or min(bx['size']) < SURF_MIN:
        return None
    a, b = (P[:, :2] - bx['center']) @ bx['u'], (P[:, :2] - bx['center']) @ bx['v']
    L, W = np.asarray(bx['size'], float) / 2
    inside = (np.abs(a) < L - 0.003) & (np.abs(b) < W - 0.003) & (P[:, 2] > h0 - 0.006)
    n = (int(2 * L / SURF_CELL) + 1, int(2 * W / SURF_CELL) + 1)
    ia = np.clip(((a + L) / SURF_CELL).astype(int), 0, n[0] - 1)
    ib = np.clip(((b + W) / SURF_CELL).astype(int), 0, n[1] - 1)
    cnt = np.zeros(n)
    np.add.at(cnt, (ia[inside], ib[inside]), 1)
    if (cnt > 0).mean() < SURF_SHARE:
        return None
    def grid(v):
        G = np.zeros(n)
        np.add.at(G, (ia[inside], ib[inside]), v[inside])
        return G / np.maximum(cnt, 1)
    Z = _smooth(grid(P[:, 2]), cnt)
    C = _rgb_at(P, rgb)
    RGB = np.stack([_smooth(grid(C[:, k]), cnt) for k in range(3)], axis=2)
    flat = inside & (np.abs(P[:, 2] - h0) < BOX_BAND)
    base = np.median(C[flat], axis=0)
    bright = RGB.sum(axis=2) / max(1.0, base.sum())
    chroma = np.linalg.norm(RGB / np.maximum(RGB.sum(axis=2, keepdims=True), 30.0) - base / max(base.sum(), 30.0), axis=2)
    other = ((bright < 0.45) | (chroma > 0.10)) & (cnt > 0)
    up = (Z - h0 > RAISED) & (cnt > 0)
    edge = np.ones(n, bool)
    edge[4:-4, 4:-4] = False
    if up[edge].sum() > SURF_WALLED * edge.sum():        # walls round it: a container
        return None
    vivid = up & (chroma > 0.10)                 # a coloured spot against a knob: a patch, unless it is the thing itself
    big = [c for c in _near_components(up) if len(c) >= MARK_MIN]
    out, taken = [], np.zeros(n, bool)
    slab = Part('block', center=np.asarray(bx['center'], float), top=h0, length=float(bx['size'][0]),
                width=float(bx['size'][1]), axis=np.asarray(bx['u'], float), n=int(len(P)), P=P, box=bx)
    slab.rgb, slab.color = tuple(int(x) for x in base), color_name(base)
    raised = []
    for c in big:
        m = np.zeros(n, bool)
        m[c[:, 0], c[:, 1]] = True
        if (m & vivid).sum() < 0.4 * m.sum():
            m &= ~vivid
        taken |= m
        raised.append(m)
    for m in raised:
        k = inside & m[ia, ib] & (P[:, 2] > h0 + 0.002)
        if k.sum() < 25:
            continue
        q = _knob(P[k], P[inside], h0)
        out.append(q if q is not None else ('blob', _blob(P[k])))
    for c, _ in _grid_components(other & ~taken):
        if len(c) < 4:
            continue
        m = np.zeros(n, bool)
        m[c[:, 0], c[:, 1]] = True
        near = _dilate(taken)
        if (m & near).sum() > 0.5 * m.sum() and np.nanmedian(chroma[m]) < 0.10:   # the shadow or foot of a raised thing
            continue
        k = inside & m[ia, ib]
        if k.sum() < 8 or np.median(P[k, 2]) < h0 - 0.0015:                    # (below the top: the wall of a hole)
            continue
        Q = P[k]
        b_ = _blob(Q)
        lo, hi = np.percentile(Q[:, :2], 1, axis=0), np.percentile(Q[:, :2], 99, axis=0)
        A = len(c) * SURF_CELL ** 2
        d = float(2 * np.sqrt(A / np.pi))
        round_ = b_['length'] < 1.3 * max(b_['width'], 1e-6)
        out.append(Part('mark', center=(Q[:, :2].mean(axis=0) if round_ else (lo + hi) / 2), top=float(np.median(Q[:, 2])),
                        length=d if round_ else b_['length'], width=d if round_ else b_['width'], axis=b_['axis'],
                        n=int(k.sum()), P=Q))
    return slab, out


EDGE_STRIP = 0.004        # m: a patch whose middle is this near to the top's edge can be mixed pixels
WALL_T = 0.022            # m: a fence's wall is at most this thick, ...
WALL_L = 0.045            # ... at least this long, ...
WALL_SHARE = 0.88         # ... and this share of the blob's top lies on its two or three walls


def _walls(o):
    """A low fence of 2-3 straight thin walls that meet at corners (an L, a U, a T): one Part of kind 'wall' for each,
    or None. (Four walls that close are an open box.)"""
    band, zt = _top_band(o['P'], TOP_BAND)
    if len(band) < 120 or o['length'] < WALL_L or o['width'] < WALL_L or o['top'] > 0.10:
        return None
    Q, rest, out = band[:, :2], np.ones(len(band), bool), []
    for _ in range(4):
        X = Q[rest]
        if len(X) < max(30, 0.05 * len(band)):
            break
        best = None
        for th in np.radians(np.arange(0, 180, 1.0)):
            b = X @ np.array([-np.sin(th), np.cos(th)])
            h, e = np.histogram(b, bins=np.arange(b.min() - 0.002, b.max() + 0.0141, 0.002))
            w = np.convolve(h, np.ones(6), 'valid') if len(h) >= 6 else np.array([h.sum()])   # a strip 12 mm wide
            i = int(np.argmax(w))
            if best is None or w[i] > best[0]:
                best = (int(w[i]), th, e[i] + 0.006)
        _, th, b0 = best
        u, v = np.array([np.cos(th), np.sin(th)]), np.array([-np.sin(th), np.cos(th)])
        on = np.abs(X @ v - b0) < 0.009
        b0 = float(np.median(X[on] @ v))
        on = np.abs(X @ v - b0) < 0.009
        a = np.sort(X[on] @ u)
        k = np.r_[0, np.flatnonzero(np.diff(a) > 0.012) + 1, len(a)]             # the longest unbroken run
        i = int(np.argmax(np.diff(k)))
        a0, a1 = a[k[i]], a[k[i + 1] - 1]
        if a1 - a0 < WALL_L:
            return None
        pick_ = np.flatnonzero(rest)[on & (X @ u >= a0) & (X @ u <= a1)]
        out.append((th, b0, float(a0), float(a1), pick_))
        rest[pick_] = False
    if not 2 <= len(out) <= 3 or rest.sum() > (1 - WALL_SHARE) * len(band):
        return None
    parts, P = [], o['P']
    lines = [(np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)]), b, a0, a1) for t, b, a0, a1, _ in out]
    D = []
    for u, v, b, a0, a1 in lines:                            # every point goes to the wall it is nearest
        x, y = P[:, :2] @ u, np.abs(P[:, :2] @ v - b)
        D.append(np.hypot(np.maximum(0, np.maximum(a0 - x, x - a1)), y))
    own = np.argmin(D, axis=0)
    for i, (u, v, b, a0, a1) in enumerate(lines):
        Q_ = P[own == i]
        T = Q_[Q_[:, 2] > zt - TOP_BAND]
        if len(T) < 25:
            return None
        lo, hi = np.percentile(T[:, :2] @ v, [2, 98])
        t_ = float(hi - lo)
        if t_ > WALL_T:
            return None
        c = u * (a0 + a1) / 2 + v * (lo + hi) / 2
        size = np.array([a1 - a0, t_])
        corners = np.array([c + su * u * size[0] / 2 + sv * v * t_ / 2 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        bx = dict(center=c, yaw=float(wrap(2 * np.arctan2(u[1], u[0])) / 2), size=size, sym_deg=180, shape='rect',
                  top=float(zt), u=u, v=v, corners=corners, n_top=int(len(T)))
        parts.append(Part('wall', center=c, top=float(zt), length=float(size[0]), width=t_, axis=u, n=int(len(Q_)), P=Q_,
                          box=bx))
    return parts


def _is_lid(top_, o, r=None):
    """One raised thing in the middle of the top, alone: a lid with its knob, or a box with another on it. A strip of
    another colour along the edge does not count (mixed pixels), nor does any colour on a part seen as a lid before."""
    slab, on_it = top_
    up = [q for q in on_it if not isinstance(q, Part) or q.kind == 'knob']
    if len(up) != 1:
        return False
    st = None if r is None else _state(r)
    cells = _cells(o['P'])
    was = any(k.get('part') is not None and k['part'].kind == 'lid' and len(k['cells'] & cells) > 0.6 * max(len(k['cells']), len(cells))
              for k in ({} if st is None or float(r.t) < st['t'] else st.get('known', {})).values())
    u, v = np.asarray(slab.box['u'], float), np.asarray(slab.box['v'], float)
    for q in on_it:
        if q is up[0] or was:
            continue
        d = np.asarray(q.center, float)[:2] - slab.center
        if min(slab.length / 2 - abs(d @ u), slab.width / 2 - abs(d @ v)) > EDGE_STRIP:
            return False
    c = up[0].center if isinstance(up[0], Part) else up[0][1]['center']
    return bool(np.linalg.norm(np.asarray(c) - slab.center) < 0.15 * min(slab.length, slab.width))


def _dilate(m):
    from scipy import ndimage
    return ndimage.binary_dilation(m, np.ones((3, 3)), iterations=2)


def _foot_radius(S, c, u, h0):
    """The radius at which a knob's foot ends: the first ring round c with mostly flat points (away from the bar's
    ends, where the nose is)."""
    D = S[:, :2] - c
    d = np.linalg.norm(D, axis=1)
    k = np.abs(D @ u) < 0.87 * np.maximum(d, 1e-9)
    up_ = S[:, 2] > h0 + 0.0032
    for r_ in np.arange(0.006, KNOB_R + 0.006, 0.0005):
        m = k & (d >= r_) & (d < r_ + 0.002)
        if m.sum() >= 6 and up_[m].mean() < 0.5:
            return float(r_ + 0.001)
    return None


def _point_knobs(r, parts):
    """Which way each knob points: the nose seen now, and what earlier looks (and the hand's own turns) say. A knob does
    not turn by itself."""
    st = _state(r) or {}
    mem = st.setdefault('noses', {})
    for p in parts:
        if p.kind != 'knob' or p.pointer is None:
            continue
        a, lead, ups = float(p.grip['az']), p.pointer['lead'], p.pointer['up']
        total = lead
        if p.id in mem:
            az0, w = mem[p.id]
            total += w * float(np.cos(a - az0))              # for this end if it faces where the nose was
        total = float(np.clip(total, -NOSE_MAX, NOSE_MAX))
        if abs(total) < NOSE_SURE:
            p.pointer = None
            continue
        i = 0 if total > 0 else 1
        az = a if i == 0 else float(wrap(a + np.pi))
        p.pointer = dict(az=az, seen=bool(ups[i] >= 3), reach=0.005)
        mem[p.id] = (az, abs(total))


def _knob(K, S, h0):
    """A small raised grip on a top of height h0 (a stove's or a radio's knob): its middle (of the grip bar's top), the
    bar's direction, the foot's height and radius, and the nose that shows where it points. None: something else."""
    top = float(np.percentile(K[:, 2], 97))
    if top - h0 > KNOB_RISE or top - h0 < 0.006:
        return None
    T = K[K[:, 2] > top - 0.004]
    if len(T) < 12:
        return None
    th, (a0, a1, b0, b1), _ = _rect_fit(T[:, :2], step_deg=1.0, q=2.0)
    u = np.array([np.cos(th), np.sin(th)])
    v = np.array([-u[1], u[0]])
    c = u * (a0 + a1) / 2 + v * (b0 + b1) / 2
    la, lb = (a1 - a0), (b1 - b0)
    if lb > la:
        la, lb, u, v = lb, la, v, -u
    d = np.linalg.norm(K[:, :2] - c, axis=1)
    low = K[(K[:, 2] < top - 0.006)]
    R = _foot_radius(S, c, u, h0)
    if R is None:
        R = float(np.percentile(d, 90))
    if R > KNOB_R or len(low) < 12:                       # as wide on top as below: a block, not a knob
        return None
    foot = float(np.median(low[:, 2]))
    bar = la > 1.6 * lb
    ptr = None
    if bar:
        x, y = (S[:, :2] - c) @ u, np.abs((S[:, :2] - c) @ v)
        ev, ups = [], []
        for sg in (1, -1):                                # is there a nose beyond the rim at this end of the bar?
            z = S[(sg * x > R + 0.001) & (sg * x < R + 0.0055) & (y < 0.0028), 2]
            up_, down = int((z > h0 + 0.0032).sum()), int((np.abs(z - h0) <= 0.0032).sum())
            ev.append(up_ * NOSE_UP - down * NOSE_DOWN)
            ups.append(up_)
        lead = float(np.clip(ev[0] - ev[1], -NOSE_MAX, NOSE_MAX))
        ptr = dict(lead=lead, up=ups, reach=0.005)
    return Part('knob', center=c, top=top, length=2 * R, width=2 * R, axis=u, n=int(len(K)), P=K, pointer=ptr,
                grip=dict(az=float(np.arctan2(u[1], u[0])), length=float(la), thickness=float(max(lb, 0.004)), top=top,
                          base=foot, bar=bool(bar)))


# ---------------------------------------------------------------------- v6: memory of outlines, neighbours
KNOWN_IN = 0.6            # a remembered part is in a blob if this share of its footprint cells is
SPLIT_NEAR = 0.005        # m: a point this near a remembered part's outline is that part's
SPLIT_REST = 0.008        # m: points farther than this from every remembered part are something else ...
SPLIT_MIN_W = 0.012       # ... if they are at least this wide


def _state(r):
    try:
        return _SEEN.get(r)
    except TypeError:
        return None


def _columns(P, dz=0.005):
    """The points with the space under them filled in (what stands on the table reaches down to it)."""
    cells = np.floor(P[:, :2] / 0.003).astype(np.int64)
    key, inv = np.unique(cells, axis=0, return_inverse=True)
    top = np.full(len(key), -1.0)
    np.maximum.at(top, inv.ravel(), P[:, 2])
    out = [P]
    for z in np.arange(0.0, float(top.max()) if len(top) else 0.0, dz):
        k = top > z
        out.append(np.c_[(key[k] + 0.5) * 0.003, np.full(int(k.sum()), z)])
    return np.vstack(out)


SAME_SIZE = 1.12          # a blob at most this much longer and wider than a part known there is that part


LANDED = 0.05             # m: v6.1: a part put down is looked for within this of where it was meant to land ...
LANDED_FIT = 0.0025       # ... and found there if its known surface lies on what is seen (mean distance, m; each at most 1 cm)


def _landed(P, tree):
    """v6.1: where a part put down lies in what is seen: its known surface P (as if it lay where it was meant to), moved by up to
    LANDED, turned by up to 15 deg and lifted by up to 1 cm, to fit the points of `tree`. Returns (P there, mean distance, mean
    distance unmoved, (dx, dy, dz, turn))."""
    Q = P[np.linspace(0, len(P) - 1, min(len(P), 160)).astype(int)]
    c = np.r_[(P[:, :2].min(axis=0) + P[:, :2].max(axis=0)) / 2, 0.0]

    def at(X, x):
        return (X - c) @ rot([0, 0, 1], x[3]).T + c + x[:3]

    def cost(xs):
        d = tree.query(np.vstack([at(Q, x) for x in xs]), distance_upper_bound=0.010)[0]
        return np.minimum(d, 0.010).reshape(len(xs), -1).mean(axis=1)

    zero = np.zeros(4)
    was = float(cost([zero])[0])
    best, x0 = was, zero
    for step, turns, lifts in ((0.007, (-0.2, 0.0, 0.2), (0.0, 0.007)), (0.0035, (-0.1, 0.0, 0.1), (-0.003, 0.0, 0.003)),
                               (0.0015, (-0.04, 0.0, 0.04), (-0.0015, 0.0, 0.0015)), (0.0007, (-0.015, 0.0, 0.015), (0.0,))):
        n = int(LANDED / step) if step == 0.007 else 2
        g = step * np.arange(-n, n + 1)
        xs = [x0 + np.array([a, b, z, w]) for a in g for b in g if np.hypot(x0[0] + a, x0[1] + b) <= LANDED for z in lifts for w in turns]
        k = cost(xs)
        if k.min() < best:
            best, x0 = float(k.min()), xs[int(np.argmin(k))]
    return at(P, x0), best, was, x0


def _find_landed(r, objs):
    """v6.1: every part put down since the last look: its remembered outline moved to where it really lies (it may have slid off
    its place, against another part)."""
    st = _state(r)
    if st is None or float(r.t) < st['t'] or not objs:
        return
    seen = np.vstack([o['P'] for o in objs])
    tree = _Tree(seen)
    for pid, k in st.get('known', {}).items():
        if not k.pop('put', False):
            continue
        P, fit, was, x = _landed(k['P'], tree)
        if fit < LANDED_FIT and fit < was - 0.0007:
            k['P'], k['cells'] = P, _cells(P)
            mv = st.get('moved')
            if mv is not None and mv[0] == pid:
                st['moved'] = (pid, mv[1] + x[:2])
            r.log('landed_off', part=pid, off_mm=np.round(x[:3] * 1000, 1), turned_deg=round(float(np.degrees(x[3])), 1), fit_mm=round(fit * 1000, 2))


def _split_known(r, o, log=None):
    """A blob that holds parts told apart in an earlier look (or put down since): one blob for each of them, and one
    for what is left over. Parts that stood on or in one another then stay together."""
    st = _state(r)
    known = {} if st is None or float(r.t) < st['t'] else st.get('known', {})
    if not known:
        return [o]
    cells = _cells(o['P'])
    cand = []
    for pid, k in known.items():
        kc = k['cells']
        if len(kc) >= 6 and len(kc & cells) >= KNOWN_IN * len(kc):
            cand.append((pid, k))
    if not cand:
        return [o]
    groups = []                                        # overlapping footprints (one on or in the other) are one
    for pid, k in sorted(cand, key=lambda x: -len(x[1]['cells'])):
        for g in groups:
            if len(k['cells'] & g['cells']) > 0.3 * len(k['cells']):
                g['ids'].append(pid)
                g['cells'] = g['cells'] | k['cells']
                g['P'].append(k['P'])
                break
        else:
            groups.append(dict(ids=[pid], cells=set(k['cells']), P=[k['P']]))
    P = o['P']
    if len(groups) == 1:                                 # as big as the one thing known here: it has moved a little
        was = _blob(np.vstack(groups[0]['P']))
        if o['length'] < SAME_SIZE * was['length'] and o['width'] < SAME_SIZE * was['width']:
            return [o]
    D = np.stack([_Tree(_columns(np.vstack(g['P']))).query(P)[0] for g in groups], axis=1)
    own = np.argmin(D, axis=1)
    far = D.min(axis=1) > SPLIT_NEAR
    out = []
    if (D.min(axis=1) > SPLIT_REST).sum() >= 80:
        b = _blob(P[far])
        if b['width'] >= SPLIT_MIN_W and b['length'] >= SPLIT_MIN_W and far.sum() >= 80:
            out.append(b)
            own = np.where(far, -1, own)
    if len(groups) + len(out) < 2:
        return [o]
    for i in range(len(groups)):
        k = own == i
        if k.sum() < 40:
            return [o]
        b = _blob(P[k])
        w = known[groups[i]['ids'][0]].get('part') if len(groups[i]['ids']) == 1 else None
        if w is not None and w.kind == 'wall':               # a wall does not move: the part as it was first seen
            b['same'] = w
        out.append(b)
    r.log('split_known', known=[g['ids'] for g in groups], others=len(out) - len(groups), points=[b['n'] for b in out])
    return sorted(out, key=lambda b: -b['n'])


def _now(r, part=None):
    """What stands on the table now, as far as known (the last look, and what was put down since), without `part`:
    a list of (Part, points)."""
    st = _state(r)
    if st is None:
        return []
    drop = set()
    if part is not None:
        drop.add(part.id)
        for q, _ in st.get('now', {}).values():           # what stands on the part goes with it
            if q.on is not None and q.on.id == part.id:
                drop.add(q.id)
    return [(q, P) for i, (q, P) in st.get('now', {}).items() if i not in drop]


def _label(p):
    c = '' if p.color is None else p.color + ' '
    return f'the {c}{p.kind} (id {p.id}) at ({p.center[0]:.3f}, {p.center[1]:.3f})'


def _foot(part):
    """The part's outline from above (hull points, xy) round its centre, and the height of its reference point."""
    ref = float(_grip(part, 'auto')[4][2])
    P = part.P[part.P[:, 2] > ref - 0.002]
    P = (P if len(P) >= 10 else part.P)[:, :2] - np.asarray(part.center, float)[:2]
    try:
        return P[_Hull(P).vertices], ref
    except Exception:                                     # degenerate: a line of points
        return P, ref


def _hull_gap(F, X):
    """Signed distance (m) of each point of X (xy) from the convex outline F: < 0 inside it."""
    if len(X) == 0:
        return np.zeros(0)
    try:
        eq = _Hull(F).equations
    except Exception:
        return np.min(np.linalg.norm(X[:, None] - F[None], axis=2), axis=1)
    return np.max(X @ eq[:, :2].T + eq[:, 2], axis=1)


def _spot_room(r, part, xy, turn=0.0, z=0.0, foot=None, others=None):
    """(room, who): how far the part, set down at xy (turned) on a surface of height z, stays from everything
    that stands higher than its underside there (m, < 0: it would hit), and the nearest such Part."""
    F, ref = _foot(part) if foot is None else foot
    F = F @ rot([0, 0, 1], turn)[:2, :2].T + np.asarray(xy, float)[:2]
    best, who = 1.0, None
    for q, P in (_now(r, part) if others is None else others):
        X = P[P[:, 2] > z + 0.005][:, :2]
        if len(X):
            g = np.sort(_hull_gap(F, X))
            d = float(g[min(len(g) - 1, 5)])              # the 6th nearest point: not a stray one
            if d < best:
                best, who = d, q
    return best, who


def _under(part):
    """What the part stands on (a box under its lid): its own outline at the height of its underside, or None."""
    ref = float(_grip(part, 'auto')[4][2])
    if ref < 0.012:
        return None
    return part, np.c_[part.P[:, :2], np.full(len(part.P), ref + 0.001)]


FINGER_T = 0.013          # m: a finger is this thick behind its pad ...
FINGER_W = 0.011          # ... and reaches this far to each side of the pad's middle (half width + 3 mm)
TIP = PAD_HALF_H          # m: the fingertips are this far below the TCP


def _jaw_out(gap):
    """How far (m) from the fixed pad the moving jaw's outer side reaches at its tip when open by `gap`: it swings, so the tip leans out."""
    return max(gap + FINGER_T, 1.14 * gap + 0.0115)


def _room_inside(tray, xy, az, width):
    """(room behind the fixed finger, room behind the moving one) in m, when the jaws open along az round a part `width` wide at xy in the tray:
    how much wider than the part they can stand before the fingers' outer sides touch its walls."""
    i = tray.inside
    c, n = np.array([np.cos(az), np.sin(az)]), np.array([-np.sin(az), np.cos(az)])
    u, v = np.asarray(i['u'], float)[:2], np.asarray(i['v'], float)[:2]
    H = np.asarray(i['size'], float) / 2
    d = []
    for g in (-1, 1):
        far = 1.0
        for off in (-0.009, 0.009):
            p = np.asarray(xy, float)[:2] + n * off - np.asarray(i['center'], float)[:2]
            for ax, h in ((u, H[0]), (v, H[1])):
                e = float(c @ ax) * g
                if abs(e) > 1e-6:
                    far = min(far, (h - np.sign(e) * float(p @ ax)) / abs(e))
        d.append(far - width / 2)
    return d[0] - 0.009, (d[1] + width - 0.0115) / 1.14 - width


def _finger_hit(az, tcp, near, far, others):
    """How deep (m, 0: clear) something standing on the table reaches into the space of one finger: behind the fixed
    pad (from `near` - FINGER_T to near) or the moving one (far to far + FINGER_T), along the closing direction from
    the TCP, above the fingertips."""
    c, n = np.array([np.cos(az), np.sin(az)]), np.array([-np.sin(az), np.cos(az)])
    worst = 0.0
    for q, P in others:
        X = P[P[:, 2] > tcp[2] - TIP + 0.002][:, :2]
        if not len(X):
            continue
        a, b = (X - tcp[:2]) @ c, np.abs((X - tcp[:2]) @ n)
        for lo, hi in ((near - FINGER_T, near), (far, _jaw_out(far))):
            k = (a > lo) & (a < hi) & (b < FINGER_W)
            if k.sum() >= 4:
                worst = max(worst, float(np.percentile(np.minimum(a[k] - lo, hi - a[k]), 80)) + 0.002)
    return worst


def _free_opening(az, tcp, width, others, most):
    """How far (m, up to `most`) the jaw can open round a part `width` wide before the moving finger hits something."""
    c, n = np.array([np.cos(az), np.sin(az)]), np.array([-np.sin(az), np.cos(az)])
    out = most
    for q, P in others:
        X = P[P[:, 2] > tcp[2] - TIP + 0.002][:, :2]
        if len(X):
            a, b = (X - tcp[:2]) @ c, np.abs((X - tcp[:2]) @ n)
            k = (b < FINGER_W) & (a > width)
            if k.sum() >= 4:
                out = min(out, float(np.sort(a[k])[3]) - FINGER_T, (float(np.sort(a[k])[3]) - 0.0115) / 1.14)
    return out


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
    if _hidden(r, P_all):                                # v6: the arm still covers something seen before
        r.hold(0.6)
        rgb, P = r.look(roi)
        P, n_robot = drop_robot(r, P)
        P_all = P
        r.log('look_again', still_hidden=_hidden(r, P_all, forget=True))
    P = P[P[:, 2] < z_cut]
    boards = find_boards(P) or []
    objs = objects(P)
    standing = [o for o in objs if np.percentile(o['P'][:, 2], 2) < STANDS]
    _find_landed(r, standing)                            # v6.1: parts put down that slid off their place
    parts, rest = [], []
    for o in standing:                                   # v7.1: a lid swung open by move_along, first: with its box it is one blob, in every look
        up_ = _opened(r, o, boards, P, swung=True)
        if up_ is None:
            rest.append(o)
        else:
            parts += up_
    standing = [b for o in rest for b in _split_known(r, o)]        # v6: parts that touch, told apart by memory
    for o in standing:
        if o.get('same') is not None:
            parts.append(_replace(o['same'], n=int(o['n'])))
            continue
        rod = _rod(o)                                    # v7: a bottle, a pen lying on its side
        if rod is not None:
            parts.append(_rod_part(o, rod))
            continue
        up_ = _opened(r, o, boards, P)                      # v7: a lid seen before that leans open now
        if up_ is not None:
            parts += up_
            continue
        top_ = _surface(o, rgb)                          # v6: a flat top with things on it
        if top_ is None or _is_lid(top_, o, r) or not top_[1]:
            ws = _walls(o)                               # v6: a fence: its straight pieces, one part each
            parts += _with_rest(r, _classify_all(r, o, boards), boards) if ws is None else ws
            continue
        slab, on_it = top_
        parts.append(slab)
        for q in on_it:
            qs = [q] if isinstance(q, Part) else _classify_all(r, q[1], boards)
            qs[-1].on = slab
            parts += qs
    full = []
    for p in parts:                                      # v7: a box with a large opening, and what lies in it
        q, things = _hollow(r, p, boards)
        if q is not p:
            for x in parts:
                x.on = q if x.on is p else x.on
        full += [q] + things
    parts = full
    for p in reversed(parts):                            # v7: the height each part stands on
        if p.on is not None and p.base == 0.0 and p.kind not in ('knob', 'mark'):
            p.base = float(p.on.top)
    _paint([p for p in parts if p.rgb is None], rgb)
    _match_ids(r, parts)
    _point_knobs(r, parts)
    try:
        _BACKGROUND[r] = P_all              # the scene with the arm out of the view (for look_held)
    except TypeError:
        pass
    r.log('see', n=len(parts), parts=[p.summary() for p in parts], skipped_hanging=len(objs) - len(standing),
          robot_points_dropped=n_robot)
    if show:
        polys, texts = [], []
        for p in parts:
            rad = p.rim['outer'] if p.rim is not None else (p.knob['radius'] if p.knob is not None else 0.01)
            polys.append((circle_pts(p.center, rad, p.top), (0, 255, 0), True))
            texts.append(f'{p.color} {p.kind} at ({p.center[0]:.3f}, {p.center[1]:.3f})')
        r.show(rgb, polys=polys, texts=texts)
    sc = Scene(parts, P, rgb)
    sc.P_all = P_all
    return sc


HIDDEN_R = 0.006          # m round a small part's middle ...
HIDDEN_N = 6              # ... fewer points than this there: something stands before it


REST_OUT = 0.006          # m: v6.1: points this far outside a part's own outline are not that part's ...
REST_N, REST_W = 150, 0.018      # ... and are a part of their own if there are this many, this wide, reaching the table


def _with_rest(r, ps, boards):
    """v6.1: a blob's parts, and the points none of them explains: another part that touches it, never dropped silently."""
    out = []
    for p in ps:
        out.append(p)
        if p.box is None or p.box['shape'] == 'round' or p.kind not in ('tray', 'block', 'lid') or p.P is None:
            continue
        q = p.P[:, :2] - np.asarray(p.box['center'], float)[:2]
        a, b = np.abs(q @ np.asarray(p.box['u'], float)[:2]), np.abs(q @ np.asarray(p.box['v'], float)[:2])
        L, W = np.asarray(p.box['size'], float) / 2
        far = (a > L + REST_OUT) | (b > W + REST_OUT)
        if far.sum() < REST_N:
            continue
        o = max(objects(p.P[far]) or [dict(P=p.P[:0])], key=lambda o_: len(o_['P']))
        if len(o['P']) < REST_N:
            continue
        o = _blob(o['P'])
        if o['width'] < REST_W or np.percentile(o['P'][:, 2], 2) >= STANDS:
            r.log('unexplained_points', part=_label(p), n=int(len(o['P'])), at=np.round(o['center'], 3).tolist())
            continue
        p.P = p.P[~far]
        p.n = int(len(p.P))
        more = _classify_all(r, o, boards)
        r.log('rest_is_a_part', beside=_label(p), found=[_label(m) for m in more])
        out += more
    return out


def _hidden(r, P, forget=False):
    """How many small parts of earlier looks (a mark, a knob) have no points where they lay. forget: those that stay
    hidden with the arm away (behind another part) are not waited for again."""
    st = _state(r)
    if st is None:                                       # the first look
        return 0
    who = st.get('who', {})
    skip = st.setdefault('behind', set())
    out = [pid for pid, (_, xy) in who.items() if pid not in skip
           and (np.linalg.norm(P[:, :2] - xy, axis=1) < HIDDEN_R).sum() < HIDDEN_N]
    if forget:
        skip.update(out)
    return len(out)


_BACKGROUND = _weakref.WeakKeyDictionary()   # robot -> points of the last see()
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
        near = [i for i, p in enumerate(parts) if np.linalg.norm(np.asarray(p.center) - xy) < 0.03 and p.open is None
                and not (p.kind == 'tray' and any(q.open is not None for q in parts))]      # v7.1: not the open lid over it, nor its box
        if near:
            i = max(near, key=lambda i: parts[i].top)
            parts[i].id = pid
            used_i.add(i)
            used_id.add(pid)
        st['prev'] = [x for x in st['prev'] if x[0] != pid]          # its old place is empty
    for i, p in enumerate(parts):            # v7: a lid that was opened, known already
        if p.id and i not in used_i and p.id not in used_id and p.open is not None:
            used_i.add(i)
            used_id.add(p.id)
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
    who = st.setdefault('who', {})          # v6: small parts (a mark, a knob) by their kind and place
    for i, p in enumerate(parts):
        if i in used_i or p.length > 0.045:
            continue
        near = [(float(np.linalg.norm(np.asarray(p.center, float)[:2] - xy)), pid) for pid, (kind, xy) in who.items()
                if kind == p.kind and pid not in used_id]
        if near and min(near)[0] < 0.010:
            p.id = min(near)[1]
            used_i.add(i)
            used_id.add(p.id)
    for i, p in enumerate(parts):
        if i not in used_i:
            p.id = st['next']
            st['next'] += 1
    now = {p.id for p in parts}
    st['prev'] = [(p.id, cs) for p, cs in zip(parts, cells)] + [x for x in st['prev'] if x[0] not in now]
    st['tops'] = [(p.id, np.asarray(p.center, float)[:2].copy(), float(p.top)) for p in parts]
    known = st.setdefault('known', {})     # v6: the outline of every part told apart so far, where it is now
    for p, cs in zip(parts, cells):
        known[p.id] = dict(P=p.P, cells=cs, part=p)
    st['now'] = {p.id: (p, p.P) for p in parts}
    for p in parts:
        who[p.id] = (p.kind, np.asarray(p.center, float)[:2].copy())
    st['t'] = t
    try:
        _SEEN[r] = st
    except TypeError:
        pass


CARRY_LOW = 0.005                   # v6.1: a carry that is out of reach is lowered to no less than this above what it passes over
OPEN_MIN_EXTRA = 0.004              # put(): open at least this much wider than the jaws hold the part now
VIA_CLEAR = 0.035                   # come in from above: the via point's TCP this far above the tallest part near
VIA_MIN_Z = 0.088                   # ... and at least this high (the tower oracle's via height)


# ---------------------------------------------------------------------- v7: ways round what stands there
HAND_SKIN = 0.008         # m: the hand's surface stays this far from things on a free move
FOLDS = (0.0, 0.15, 0.3, 0.45)       # how far the arm reaches out while the base turns past what is tall (0: folded, 1: as at the end)
TALL = 0.045              # m: what is lower is passed over by every move


def _obstacles(r, skip=(), low=0.0):
    """A tree of the points of everything known to stand on the table (with the space under it; a leaning lid without), or None."""
    st = _state(r)
    if st is None:
        return None
    P = [Q if q.open is not None else _columns(Q) for i, (q, Q) in st.get('now', {}).items() if i not in skip and len(Q)]
    P = np.vstack(P) if P else np.zeros((0, 3))
    P = P[P[:, 2] >= low]
    return _Tree(P) if len(P) else None


def _room(r, tree, Q):
    """The least distance of the hand from the things in `tree` over the joint vectors Q."""
    return 1.0 if tree is None else min(float(tree.query(r.hand_points(q)[::2])[0].min()) for q in Q)


def _between(q0, q1, n=14):
    q0, q1 = np.asarray(q0, float), np.asarray(q1, float)
    return [np.r_[q0[:5] + u * (q1[:5] - q0[:5]), q0[5] if len(q0) > 5 else 0.0] for u in np.linspace(0, 1, n)]


def _way_past(r, q1, tree):
    """Joint vectors to pass between where the arm is and q1 without touching what stands there: [] (go straight, or nothing better), a list."""
    q0, q1 = np.r_[np.asarray(r.q, float)[:5], 0.0], np.r_[np.asarray(q1, float)[:5], 0.0]
    d0 = _room(r, tree, _between(q0, q1))
    if d0 > HAND_SKIN:
        return []
    best = (d0 + 0.002, [])                                           # a way has to be better than the straight one
    for lam in FOLDS:                                                 # the arm drawn in (folded, or nearly), the base turned, and out again
        shape = lambda q: ARM_HOME[1:5] + lam * (q[1:5] - ARM_HOME[1:5])
        Q = [np.r_[q0[0], shape(q1), 0.0], np.r_[q1[0], shape(q1), 0.0]]
        if np.abs(Q[0][:5] - q0[:5]).max() < 0.05:
            Q = Q[1:]
        K = [q0] + Q + [q1]
        d = min(_room(r, tree, _between(a, b, 10)) for a, b in zip(K[:-1], K[1:]) if np.abs(a - b).max() > 0.02)
        if d > best[0]:
            best = (d, Q)
        if d > HAND_SKIN:
            break
    return best[1]


def fold(r):
    """Fold the arm home (out of the camera's view), round what it would hit on the way (a lid that stands open)."""
    st = _state(r)
    tall = st is not None and any(t > TALL + 0.02 for _, _, t in st.get('tops', []))
    if tall:
        tree = _obstacles(r, low=TALL)
        Q = _way_past(r, ARM_HOME, tree)
        if Q:
            r.log('fold_round', points=len(Q))
            _run_joints(r, Q)
    r.home()


def _run_joints(r, Q):
    """Through joint vectors, one after the other (each move straight in the joints)."""
    for q in Q:
        r.move_joints(np.asarray(q, float)[:5], 1.4)


def _via_above(r, plan, part, own_top=False):
    """Before the grasp: if a part of the last look other than `part` (or, own_top, `part` itself: a grasp on its
    side) stands taller than the pre-grasp height, go first to above the pre-grasp at a safe height, so the swing
    from the folded arm does not sweep low over it (a two-block stack knocked down in 2 of 20 tower trials; an
    opened drawer pushed back in by the swing to its knob). v7: what is too tall to pass over is passed in front."""
    if not plan.ok:
        return
    st = _state(r)
    tops = [] if st is None else [t for pid, xy, t in st.get('tops', []) if pid != part.id]
    if own_top:
        tops.append(float(part.box['top'] if part.box is not None and part.knob is None else part.top))
    if not tops or max(tops) < plan.above[2] - 0.03:
        return
    z = max(VIA_MIN_Z, max(tops) + VIA_CLEAR, float(plan.above[2]))
    ok, q = r.reach(np.r_[plan.above[:2], z], plan.R, plan.q_pre)
    if max(tops) > TALL + 0.02:
        tree = _obstacles(r, skip=() if own_top else (part.id,), low=TALL - 0.01)
        d = _room(r, tree, _between(r.q, q) + _between(q, plan.q_pre, 6)) if ok else -1.0
        if d <= HAND_SKIN:
            Q = _way_past(r, plan.q_pre, tree)
            if Q:
                r.log('way_past', points=len(Q), room_mm=round(1000 * _room(r, tree, Q), 1))
                _run_joints(r, Q)
                return
            r.log('way_past', points=0, room_mm=round(1000 * _room(r, tree, _between(r.q, plan.q_pre)), 1), note='no way with more room')
            if not ok:
                return
    if ok:
        r.move_joints(q, 1.4, jaw=r.jaw(plan.gap_open))
        r.log('via_above', z_mm=round(z * 1000, 1), tallest_mm=round(max(tops) * 1000, 1))


GRID_A, GRID_R = np.radians(np.arange(-105, 106, 3.0)), np.arange(0.09, 0.2651, 0.01)      # the carry's way round: azimuths, distances from the base


def travel(r, held, p, turn=None, clear=()):
    """carry(), and v7: if something on the way is too tall to pass over (out of reach at that height), round it at the height of p. Returns
    the height used."""
    p0, p1 = held.where(r), point(p)
    h = max(p0[2], p1[2])
    for xy, rad, top in clear:
        seg = p0[:2] + np.linspace(0, 1, 50)[:, None] * (p1[:2] - p0[:2])
        if (np.linalg.norm(seg - np.asarray(xy, float)[:2], axis=1) < float(rad)).any():
            h = max(h, float(top) + 0.01)
    t0, t1 = held.turn, held.turn if turn is None else float(turn)

    def reach_line(z, X):
        q, worst = r.q, 0.0
        n = len(X)
        for i, x in enumerate(X):
            q, ep, er = r.ik(*held.tcp_for(np.r_[x, z], t0 + (t1 - t0) * i / max(1, n - 1)), q)
            worst = max(worst, ep + 0.03 * max(0.0, er - 0.25))
        return worst
    line = p0[:2] + np.linspace(0, 1, 9)[:, None] * (p1[:2] - p0[:2])
    if h <= max(p0[2], p1[2]) + 0.004 or reach_line(h, line) < 0.004:
        return carry(r, held, p, turn=turn, clear=clear)
    part = held.plan.info.get('part')
    # what stands higher than the held part's underside at the carry's height (a wall that is passed over is no obstacle)
    z = max(float(p1[2]), p0[2])
    X = np.vstack([P[P[:, 2] > z - 0.006] for _, P in _now(r, part)] or [np.zeros((0, 3))])
    own = 0.012 + (0.02 if part is None else float(np.max(np.linalg.norm(_foot(part)[0], axis=1))))
    way = _round(r, held, X[:, :2], p0[:2], p1[:2], z, own) if len(X) else line
    for more in (0.012, 0.024) if way is None else ():                  # v7.1: a little higher the arm may reach round
        X2 = X[X[:, 2] > z + more - 0.006]
        way = _round(r, held, X2[:, :2], p0[:2], p1[:2], z + more, own) if len(X2) else line
        if way is not None:
            X, z = X2, z + more
            break
    if way is None:
        r.log('travel', ok=False, note='no way round found: straight over, as high as asked')
        return carry(r, held, p, turn=turn, clear=clear)
    r.log('travel', ok=True, round=len(way), z_mm=round(1000 * z, 1), over_mm=round(1000 * h, 1), room_mm=None if not len(X) else
          round(1000 * float(_Tree(X[:, :2]).query(way)[0].min()), 1))
    if z > p0[2] + 0.001:
        move_object(r, held, np.r_[p0[:2], z], T=max(0.6, (z - p0[2]) / 0.05))
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]
    s = s / max(s[-1], 1e-9)
    at = lambda u: np.r_[np.interp(min_jerk(u), s, way[:, 0]), np.interp(min_jerk(u), s, way[:, 1]), z]
    tu = lambda u: t0 + (t1 - t0) * min_jerk(u)
    length = float(np.linalg.norm(np.diff(way, axis=0), axis=1).sum())
    r.follow(lambda u: held.tcp_for(at(u), tu(u))[0], lambda u: held.R(tu(u)), max(0.8, length / V_CARRY, abs(t1 - t0) / np.radians(60)))
    held.turn = t1
    if z > p1[2] + 0.001:
        move_object(r, held, p1, T=max(0.6, (z - p1[2]) / 0.05))
    return z


ROUND_TRIES = 25           # v7.1: (v7: 6) ways looked at, each without the points that turned out to be out of reach


def _round(r, held, X, a, b, z, own):
    """The cheapest way (xy points) from a to b round the points X, `own` m away from them where there is room, within the arm's reach."""
    import heapq
    tree = _Tree(X)
    A, R = np.meshgrid(GRID_A, GRID_R, indexing='ij')
    N = np.c_[(R * np.cos(A)).ravel(), (R * np.sin(A)).ravel()]
    d = tree.query(N)[0]
    na, nr = A.shape
    bad = np.zeros(len(N), bool)
    ids = lambda p_: int(np.argmin(np.linalg.norm(N - p_, axis=1) + 1.0 * bad))
    for _ in range(ROUND_TRIES):
        price = 1.0 + 60.0 * np.clip(own - d, 0, own) / own
        i0, i1 = ids(a), ids(b)
        D, prev, heap = {i0: 0.0}, {}, [(0.0, i0)]
        while heap:
            c, i = heapq.heappop(heap)
            if i == i1:
                break
            if c > D[i]:
                continue
            ia, ir = divmod(i, nr)
            for da in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    ja, jr = ia + da, ir + dr
                    if (da or dr) and 0 <= ja < na and 0 <= jr < nr:
                        j = ja * nr + jr
                        if bad[j]:
                            continue
                        c2 = c + float(np.linalg.norm(N[i] - N[j])) * (price[i] + price[j]) / 2
                        if c2 < D.get(j, np.inf):
                            D[j], prev[j] = c2, i
                            heapq.heappush(heap, (c2, j))
        if i1 not in D:
            return None
        k = [i1]
        while k[-1] != i0:
            k.append(prev[k[-1]])
        k = k[::-1]
        lost, q = [], r.q
        for i in k:
            p_, R_ = held.tcp_for(np.r_[N[i], z])
            ok, q_ = r.reach(p_, R_, r.seed(p_), loose=True)
            if not ok:
                lost.append(i)
        if not lost:
            W = np.vstack([a, N[k][1:-1], b])
            for _ in range(2):                                         # round its corners
                if len(W) > 2:
                    W = np.vstack([W[0], *[np.vstack([0.75 * p_ + 0.25 * q_, 0.25 * p_ + 0.75 * q_]) for p_, q_ in zip(W[:-1], W[1:])], W[-1]])
            return W
        bad[lost] = True
    return None


def _moved(r, part, xy, turn=0.0, ref=None, z=0.0):
    """Remember that `part` was set down at xy (its id goes with it to the next look), and (v6) its outline there:
    turned by `turn` about its reference point `ref`, which now is at height z. ref None: only the place is known."""
    st = _state(r)
    if st is None or part is None:
        return
    st['moved'] = (part.id, np.asarray(xy, float)[:2])
    st.setdefault('now', {}).pop(part.id, None)
    st.setdefault('known', {}).pop(part.id, None)
    st.setdefault('who', {}).pop(part.id, None)
    if ref is None:
        return
    P = (part.P - np.asarray(ref, float)) @ rot([0, 0, 1], turn).T + np.r_[np.asarray(xy, float)[:2], z]
    own = part.P[:, 2] > float(ref[2]) - 0.009               # not what it stood on (a box seen under its lid)
    P = P[own & (P[:, 2] > 0.004)]
    if len(P) >= 40:
        st['known'][part.id] = dict(P=P, cells=_cells(P), put=True, part=part)     # v6.1: and what it is
        st['now'][part.id] = (part, P)


def turn_to(part, feature='handle', az=0.0):
    """The turn (rad, about the vertical, to apply while carrying) that points the part's `feature` at azimuth `az`.
    feature 'handle': a cup's handle points at az. feature 'axis': the part's long axis lies along az (either way
    round: the smaller turn). Raises ValueError, saying what to use instead, if the part has no such feature."""
    az = _angle(az, 'az')
    if feature == 'axis' and part.box is not None and part.box['shape'] == 'square':
        feature = 'faces'                                # v6: a square has no long axis: its faces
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
            return 0.0                                   # v6: a round part looks the same any way round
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
    container: Optional[object] = None   # v6: the Part whose walls stand round the place
    base: Optional[object] = None    # v6: the Part it goes on top of

    def turn(self, part):
        return 0.0 if self.orient is None else turn_to(part, *self.orient)

    def turns(self, part):
        """v6: every turn that meets the orientation goal (a square block's sides line up in four ways, a plank's axis in
        two), the smallest first."""
        t = self.turn(part)
        if self.orient is None or self.orient[0] == 'handle':
            return [t]
        sym = 180
        if part.box is not None and part.box['shape'] != 'round' and (self.orient[0] == 'faces'
                                                                      or part.box['shape'] == 'square'):
            sym = int(part.box['sym_deg'])
        out = [t + np.radians(k * sym) for k in range(-(180 // sym), 180 // sym + 1)]
        return sorted([x for x in out if abs(x) <= np.pi + 1e-6], key=abs)

    def target(self, part):
        """xy for the part's body centre: shifted so that body and feature (handle) are centred on xy together."""
        xy = np.asarray(self.xy, float)
        if self.orient is not None and self.footprint:
            f = part.handle if self.orient[0] == 'handle' else None
            if f is not None and 'reach' in f:
                xy = xy - np.array([np.cos(self.orient[1]), np.sin(self.orient[1])]) * f['reach'] / 2
        return xy

    def poses(self, part, turn=None):
        """The poses of the reference point this place needs (for plan_grasp's later=): over it, then down."""
        t, xy = self.turn(part) if turn is None else turn, self.target(part)
        return [pose(np.r_[xy, self.hover], t, loose=self.loose, tol=0.006 if self.loose else 0.003),
                pose(np.r_[xy, self.z], t, loose=self.loose)]


def place_in(container, part, floor=None, gap=0.002, clear_over=0.02, orient=None, footprint=True,
             descent_speed=0.02, hover=None):
    """A Place inside a container part (a tray or a cup), for `part` standing upright on the container's floor.
    floor: height of the container's inside floor (default: 0.004 for a tray, i.e. a thin floor; for a cup, 0.004
      too: give the real value when the task description has it). The part's underside goes to floor + gap.
    clear_over: how far the part's underside passes above the container's top during the carry.
    orient: (feature, az) orientation goal, e.g. ('handle', 0.0); footprint: centre body + that feature.
    v7: hover: the underside's height for the carry (instead of clear_over). In a narrow opening a part with sides is turned
    along the walls by itself."""
    _part(container, 'container')
    _part(part, 'part')
    seen = container.inside.get('floor') if container.inside is not None else None
    floor = (0.004 if seen is None else max(0.0, float(seen))) if floor is None else _num(floor, 'floor', 0.0, 0.2, 'm', '0.002-0.01 (a container\'s inside floor)')
    gap = _num(gap, 'gap', 0.0, 0.03, 'm', '0.001-0.005')
    clear_over = _num(clear_over, 'clear_over', 0.0, 0.15, 'm', '0.01-0.04')
    descent_speed = _num(descent_speed, 'descent_speed', 0.002, 0.2, 'm/s', '0.01-0.05')
    if hover is not None:
        hover = _num(hover, 'hover', 0.0, 0.35, 'm', f'{float(container.top) + 0.01:.2f}-{float(container.top) + 0.05:.2f} (a height above the table)')
        clear_over = max(0.005, float(hover) - float(container.top))
    if container.kind == 'tray':
        xy = np.asarray(container.inside['center'], float)
        rad = float(np.linalg.norm(container.inside['size']) / 2)
        iu = container.inside.get('u')
        if orient is None and iu is not None and part.box is not None and part.box['shape'] in ('square', 'rect') \
                and float(np.min(container.inside['size'])) < float(np.linalg.norm(part.box['size'])) + 0.015:
            long_ = np.asarray(iu if container.inside['size'][0] >= container.inside['size'][1] else container.inside['v'], float)
            orient = ('faces', float(np.arctan2(long_[1], long_[0])))
    elif container.kind == 'cup':
        xy = np.asarray(container.rim['center'], float)
        rad = float(container.rim['outer']) + 0.01
    else:
        raise ValueError(f'place_in: a {container.kind} is not a container (tray or cup)')
    return Place(xy, floor + gap, float(container.top) + float(clear_over), [(xy, rad, float(container.top))],
                 orient, footprint, float(descent_speed), f'in {container.kind}', container=container)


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
        if isinstance(hover, (int, float)) and 0 <= hover < z:          # v7: meant as a height over the place
            hover = z + max(0.02, float(hover))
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
    fits = depth > 0 and part.kind == 'lid'              # v6: a skirt goes into an opening: look, and give way sideways
    square = fits and part.box is not None and part.box['shape'] != 'round'
    return Place(xy, z, float(base.top) + float(depth) + float(clear_over),
                 [(xy, float(base.radius) + 0.01, float(base.top) + float(depth))], orient, True, float(descent_speed),
                 f'on {base.kind}', compliant=square, look=square, base=base)


SPOT_ROOM = 0.025         # m: a free spot keeps the part this far from its neighbours (room for a finger) ...
SPOT_MIN = 0.012          # ... or, if there is none, at least this far (nearer parts are seen as one)
SPOT_R = (0.12, 0.24)     # m from the base axis: where free spots are looked for
SPOT_BEST = 0.165         # ... the most comfortable distance


def _in_view(F, xy, margin=0.008):
    X = F + np.asarray(xy, float)[:2]
    return bool((X[:, 0] > 0.02 + margin).all() and (X[:, 0] < VIEW[1] - margin).all()
                and (X[:, 1] > VIEW[2] + margin).all() and (X[:, 1] < 0.24 - margin).all()
                and np.linalg.norm(X, axis=1).min() > 0.075)


def _spots(r, part, z=0.0, cands=None, turn=0.0, avoid=(), room=SPOT_ROOM, least=SPOT_MIN):
    """Free spots for the part, best first: [(cost, xy, room)]. cands: [(cost, xy)] (default: a grid over the work
    area, nearest to where the part is first)."""
    foot = _foot(part)
    F = foot[0] @ rot([0, 0, 1], turn)[:2, :2].T
    others = _now(r, part)
    u = _under(part)
    if u is not None:
        others = others + [u]
    c0 = np.asarray(part.center, float)[:2]
    if cands is None:
        cands = [(float(np.linalg.norm(np.array([x, y]) - c0)), np.array([x, y]))
                 for x in np.arange(0.06, 0.26, 0.01) for y in np.arange(-0.22, 0.20, 0.01)]
    out = []
    for cost, xy in cands:
        rr = float(np.linalg.norm(xy))
        if not (SPOT_R[0] <= rr <= SPOT_R[1]) or not _in_view(F, xy):
            continue
        d, _ = _spot_room(r, part, xy, turn, z, foot, others)
        for a in avoid:
            d = min(d, float(_hull_gap(F + xy, np.asarray(a, float)[None, :2])[0]) - 0.03)
        if d < least:
            continue
        out.append((cost + 0.5 * abs(rr - SPOT_BEST) + 3.0 * max(0.0, room - d), xy, d))
    return sorted(out, key=lambda x: x[0])


def _points_of(avoid):
    out = []
    for a in ([avoid] if isinstance(avoid, (Part, Place)) else avoid):
        out.append(np.asarray(a.center if isinstance(a, Part) else a.xy if isinstance(a, Place) else _xy(a, 'avoid'),
                              float)[:2])
    return out


def _reachable_spot(r, part, spots, z, hv, gap=0.002, most=24):
    _, _, top, floor, ref, gz = _grip(part, 'auto')
    off = (gz if gz is not None else max(floor + PAD_HALF_H + 0.003, (floor + top) / 2)) - float(ref[2])
    for cost, xy, room in spots[:most]:
        ok = True
        for h in (z + gap + off, hv + off):
            p_ = np.r_[xy, h]
            ok = ok and r.reach(p_, topdown_R(np.arctan2(xy[1], xy[0])), r.seed(p_), loose=True)[0]
        if ok:
            return xy, room
    return None


def place_aside(r, part, dist=None, z=0.0, scene=None, clear_r=0.0, hover=None, gap=0.002, descent_speed=0.02,
                avoid=()):
    """A Place on a free, reachable spot on the table beside the part. v6: every spot is checked with the part's own
    outline against everything seen in the last look or put down since (also what the part stands on now), so
    clear_r and scene are no longer needed: the part ends at least 1.2 cm from its neighbours, 2.5 cm if possible.
    dist: about how far from where the part is now (m; default: as near as there is room). avoid: places to keep free
    for later (xy points, Parts or Places). z: the height of the part's underside when it rests there (0: the table; a
    lid that stands on its skirt: the skirt's depth). hover: the underside's height for the carry (default: 3 cm above
    where it is now). Returns None if there is no such spot."""
    _part(part, 'part')
    if dist is not None:
        dist = _num(dist, 'dist', 0.01, 0.3, 'm', '0.05-0.12 (from the part\'s centre)')
    z = _num(z, 'z', 0.0, 0.3, 'm', '0 (the table)')
    _num(clear_r, 'clear_r', 0.0, 0.2, 'm', '0-0.05')
    if hover is not None:
        hover = _num(hover, 'hover', 0.0, 0.35, 'm', '0.03-0.10')
    ref_z = float(_grip(part, 'auto')[4][2])
    hv = max(ref_z + 0.03 if hover is None else float(hover), z + 0.02)
    c = np.asarray(part.center, float)[:2]
    tan = np.array([-c[1], c[0]]) / np.linalg.norm(c)
    cands = []
    for a in np.radians(np.arange(0, 360, 15)):
        dv = np.array([np.cos(a), np.sin(a)])
        side = 0.02 * (1 - abs(float(dv @ tan)))                         # sideways first
        for d in np.arange(0.04 if dist is None else max(0.04, dist - 0.02), 0.26, 0.01):
            cands.append((side + (0.5 * d if dist is None else abs(d - dist)), c + d * dv))
    hit = _reachable_spot(r, part, _spots(r, part, z, cands, avoid=_points_of(avoid)), z, hv, gap)
    if hit is None:
        r.log('place_aside', ok=False, dist=None if dist is None else round(float(dist), 3))
        return None
    xy, room = hit
    pl = Place(np.asarray(xy, float), float(z) + gap, hv,
               [(c, float(part.radius) + 0.01, ref_z)], None, True, float(descent_speed), 'aside', loose=True)
    r.log('place_aside', ok=True, xy=np.round(pl.xy, 4), dist=round(float(np.linalg.norm(xy - c)), 3),
          room_mm=round(room * 1000, 1))
    return pl


def _half(part, az):
    """How far the part reaches from its centre in direction az (m)."""
    F, _ = _foot(part)
    return float(np.percentile(F @ np.array([np.cos(az), np.sin(az)]), 100))


def place_beside(r, base, part, gap=0.03, az=None, align=True, avoid=()):
    """A Place on the table beside `base`, with `gap` m free between the two parts (measured between their facing
    sides). az: the direction from base to part (rad; None: the library takes the one with the most room that the arm
    reaches, first along base's own sides). align: turn the part so its sides are parallel to base's. Returns None if
    the arm reaches no such free spot. Use place_across(a, b, plank) to lay something across the two."""
    _part(base, 'base')
    _part(part, 'part')
    gap = _num(gap, 'gap', 0.0, 0.25, 'm', '0.01-0.10')
    yaw = float(base.box['yaw']) if base.box is not None and base.box['shape'] != 'round' else None
    c = np.asarray(base.center, float)[:2]
    if az is not None:
        dirs = [(0.0, _angle(az, 'az'))]
    else:
        y0 = 0.0 if yaw is None else yaw
        dirs = [(0.0 if k % 6 == 0 and yaw is not None else 0.03, float(wrap(y0 + k * np.pi / 12))) for k in range(24)]
    cands = []
    for cost, a in dirs:
        pyaw = None if part.box is None or part.box['shape'] == 'round' or not align else a
        orient = None if pyaw is None else ('faces', pyaw)
        turn = 0.0 if orient is None else turn_to(part, *orient)
        F = _foot(part)[0] @ rot([0, 0, 1], turn)[:2, :2].T
        dv = np.array([np.cos(a), np.sin(a)])
        xy = c + dv * (_half(base, a) + gap + float(np.max(-(F @ dv))))
        mid = (c + xy) / 2
        cost += 0.5 * abs(float(np.linalg.norm(mid)) - SPOT_BEST)
        got = _spots(r, part, 0.0, [(cost, xy)], turn, _points_of(avoid), least=min(SPOT_MIN, gap - 0.004))
        cands += [(k, x, d, orient, turn) for k, x, d in got]
    for k, xy, room, orient, turn in sorted(cands, key=lambda x: x[0]):
        if _reachable_spot(r, part, [(k, xy, room)], 0.0, 0.04) is not None:
            r.log('place_beside', ok=True, xy=np.round(xy, 4), gap_mm=round(gap * 1000, 1), room_mm=round(room * 1000, 1))
            return Place(xy, 0.002, 0.04, [], orient, True, 0.02, 'beside')
    r.log('place_beside', ok=False, gap_mm=round(gap * 1000, 1))
    return None


def place_across(a, b, part, gap=0.001, descent_speed=0.02):
    """A Place for a long `part` (a plank, a bar) laid across the tops of `a` and `b`: its long axis along the line
    between them, its middle over the middle, its underside on the higher top. Raises ValueError if the part is too
    short to rest on both, saying by how much."""
    for p_, n_ in ((a, 'a'), (b, 'b'), (part, 'part')):
        _part(p_, n_)
    ca, cb = np.asarray(a.center, float)[:2], np.asarray(b.center, float)[:2]
    span = float(np.linalg.norm(cb - ca))
    if part.length < span + 0.006:
        raise ValueError(f'place_across: the part is {part.length * 100:.1f} cm long, the two supports\' middles are '
                         f'{span * 100:.1f} cm apart: it would not rest on both. Move one support nearer first '
                         f'(place_beside(r, a, b, gap=...))')
    az = float(np.arctan2(*(cb - ca)[::-1]))
    z = max(float(a.top), float(b.top))
    return Place((ca + cb) / 2, z + _num(gap, 'gap', -0.005, 0.03, 'm', '0-0.003'), z + 0.03,
                 [((ca + cb) / 2, span / 2 + 0.03 + part.length / 2, z)], ('axis', az), True,
                 _num(descent_speed, 'descent_speed', 0.002, 0.2, 'm/s', '0.01-0.05'), 'across')


def _occupied(r, part, place):
    """None, or the refusal (Why) for a spot on the table (or on a top) where something else stands."""
    if place.name not in ('at', 'aside', 'beside'):
        return None
    turn, xy = place.turn(part), place.target(part)
    room, who = _spot_room(r, part, xy, turn, place.z)
    if room > -OCCUPIED:
        if room < TIGHT and who is not None:
            r.log('tight_place', xy=np.round(xy, 3), room_mm=round(max(0.0, room) * 1000, 1), beside=_label(who),
                  note='the hand or the part may push or topple it')
        return None
    free = _reachable_spot(r, part, _spots(r, part, 0.0, [(float(np.linalg.norm(np.asarray(x) - xy)), np.asarray(x))
                                                       for x in _grid_near(xy)], turn), 0.0, 0.04)
    where = 'no free spot was found near it' if free is None else f'the nearest free spot is ({free[0][0]:.3f}, {free[0][1]:.3f})'
    return Why('occupied', f'the place ({xy[0]:.3f}, {xy[1]:.3f}) at height {place.z:.3f} is taken: {_label(who)}, '
               f'{who.length * 100:.1f} x {who.width * 100:.1f} cm, top at {who.top * 100:.1f} cm, reaches '
               f'{-room * 1000:.0f} mm into it; {where}. place_aside(r, part) finds a free spot itself; to put the part '
               f'on top of something use place_on(base, part)')


OCCUPIED = 0.004          # m: an overlap up to this is the camera's error
TIGHT = 0.008             # m: less room than this beside a neighbour is worth a warning in the log


def _grid_near(xy, n=8, step=0.01):
    return [(xy[0] + i * step, xy[1] + j * step) for i in range(-n, n + 1) for j in range(-n, n + 1)]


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
    base = float(part.base)                           # v7: what it stands on is not always the table
    return part.center, w, part.top, base, np.r_[part.center, base], z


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
    if part.rod is not None:                          # v7: a lying round part: across it, whatever its length
        a = float(np.arctan2(part.axis[1], part.axis[0])) + np.pi / 2
        return [a + s + np.radians(o) for s in ((0, np.pi) if attempt % 2 == 0 else (np.pi, 0)) for o in (0, 10, -10, 20, -20)]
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


TIP_TOUCH = 0.012         # m: a part this thin (above the fingertips) is held by the tips only ...
TIP_DEEPER = 0.003        # ... and the jaw then reads up to 3 mm less than its width: squeeze and test 3 mm deeper (a
                          # 12 mm thick plank was lifted, taken for a miss and put down again, 5 of 20 bridges)
HIT_COST = 400.0          # per m a finger would have to go into a neighbour (2 for 5 mm)


def _mm(x):
    return None if x is None else round(1000 * float(x), 1)


def _neighbour_cost(turn, down, here, there, more=None):
    """v6: plan_grasp check: the fingers keep clear of the part's neighbours at the grasp (open jaw) and of those at
    the place (closed, then opening as far as there is room: info['open_to'])."""
    def check(plan):
        cost = 0.0 if more is None else more(plan)[1]
        g = _finger_hit(plan.az, plan.at, 0.0, plan.gap_open, here)
        h = 0.0
        info = dict(turn=turn)
        if there:
            pt, _ = plan.tcp_for(down[0], down[1])
            h = _finger_hit(plan.az + turn, pt, 0.0, plan.width, there)
            info['open_to'] = max(plan.width + 0.004, _free_opening(plan.az + turn, pt, plan.width, there, plan.gap_open))
            if info['open_to'] > plan.gap_open - 0.001:
                info['open_to'] = None
        info.update(hit=max(g, h), hit_grasp=g, hit_place=h)
        return True, cost + HIT_COST * (g + h), info
    return check


SLIP_COST = 3.0            # v7.1: for a grasp like one that slipped (more than any wrist roll costs, less than out of reach)


def _slipped(r, held):
    """v7.1: remember the grasp that let a part slip: the next grasp of the same part near here comes from another side."""
    st, plan = _state(r), getattr(held, 'plan', None)
    if st is not None and plan is not None and plan.info.get('part') is not None:
        st.setdefault('slips', []).append((np.asarray(plan.info['part'].center, float)[:2].copy(), float(plan.az)))


def _slip_cost(r, p, check):
    """v7.1: plan_grasp check: the given one, and a grasp within 25 deg of one that slipped here (within 4 cm) costs more."""
    st = _state(r)
    bad = [az for xy, az in (st or {}).get('slips', ()) if np.linalg.norm(xy - np.asarray(p.center, float)[:2]) < 0.04]
    if not bad:
        return check

    def with_slips(plan):
        ok, cost, info = check(plan)
        n = sum(abs(np.angle(np.exp(1j * (plan.az - a)))) < np.radians(25) for a in bad)
        return ok, cost + SLIP_COST * n, dict(info, like_slipped=n)
    return with_slips


JAW_WIDEST = 0.074         # m: the widest part the jaws close on with room to come down beside it
FINGER_UNDER = 0.016       # m: the free height a finger needs to get under a rim (its thickness and the arm's sag)


def grips(part):
    """v6: the ways to hold a part from above, the safest first: a list of Rec(at (what pick_for's at= takes; None: not
    possible), ok, deep (m of the pads' height that touch the part), lever (m from the grip to the part's middle, across
    the closing direction), risk (0 = safe, 1 = likely to slip or swing), why (one sentence)). pick_for(at='auto') takes
    the first one that is ok. Geometry only: weight, friction, cracks and bending are not seen by the camera."""
    _part(part)
    out = []

    def add(at, ok, deep, lever, why, more=0.0):
        risk = 1.0 if not ok else float(np.clip(max(0.0, 1.0 - deep / 0.016) * 0.5 + abs(lever) / 0.06 * 0.7 + more, 0.0, 1.0))
        out.append(Rec(at=at if ok else None, ok=bool(ok), deep=float(max(0.0, deep)), lever=float(lever), risk=round(risk, 2),
                       why=why))

    def depth(at):
        _, _, top, floor, ref, z = _grip(part, at)
        z = grasp_z(top, floor) if z is None else z
        z = max(z, floor + PAD_HALF_H + 0.003)               # the fingertips stay off the table
        return float(min(top - (z - PAD_HALF_H), 2 * PAD_HALF_H))
    if part.kind in ('mark', 'wall'):
        return [Rec(at=None, ok=False, deep=0.0, lever=0.0, risk=1.0, why=f'a {part.kind} cannot be picked up')]
    if part.kind == 'disc':
        d = part.disc
        R = float(d['radius'])
        add('edge', True, HOOK + 0.006, 0.0, f'across the brim, one finger in the well and one outside, {R * 100:.1f} cm from '
            f'the middle: lying flat, the weight pulls the brim down between the fingers; so stand it up while lifting '
            f'(place_in_gap does that first): then the brim lies on the lower finger and the weight hangs straight below it, '
            f'and it cannot slide out downwards', more=0.1)
        gap = max(0.0, float(d.get('brim_top', part.top)) - 0.003)
        add('under', False, 0.0, 0.0, f'a finger under the rim: not from the table: {gap * 1000:.0f} mm are free under the brim, a '
            f'finger needs {FINGER_UNDER * 1000:.0f} mm')
        return sorted(out, key=lambda g: g.risk)
    if part.kind == 'lid':
        k = part.knob
        dp = depth('auto')
        add('auto', True, dp, 0.0, f'by its knob ({2 * k["radius"] * 1000:.0f} mm across), {dp * 1000:.0f} mm deep, over its '
            f'middle: it hangs level')
        return out
    if part.kind == 'cup':
        w = 2 * float(part.rim['outer'])
        ok = w <= JAW_WIDEST
        for at, text in (('auto', 'across its body at half its height'), ('rim', 'across its body just under the rim')):
            dp = depth(at)
            add(at, ok, dp, 0.0, f'{text}, {dp * 1000:.0f} mm deep, over its middle: it does not swing' if ok else
                f'{w * 100:.1f} cm across: wider than the jaws ({JAW_WIDEST * 100:.1f} cm)', more=0.0 if at == 'auto' else 0.05)
        return sorted(out, key=lambda g: g.risk)
    _, w, top, _, _, _ = _grip(part, 'auto')
    long_ = float(part.length)
    if part.kind == 'tray' or w > JAW_WIDEST:
        add('auto', part.kind != 'tray' and w <= JAW_WIDEST, 0.0, 0.0, f'{w * 100:.1f} cm across: '
            + ('wider than the jaws' if w > JAW_WIDEST else 'a container, not to be carried; the jaws open')
            + f' ({JAW_WIDEST * 100:.1f} cm): ' + ('move it with push()' if part.kind == 'block' else 'it stays where it is'))
        return out
    for at, text in (('auto', 'across its two long sides at its middle' if long_ > 1.3 * w else 'across two sides at its middle'),
                     ('top', 'the same, higher up')):
        dp = depth(at)
        tip = '; only the fingertips hold it: lift it slowly and keep it level' if dp < TIP_TOUCH else ''
        add(at, True, dp, 0.0, f'{text}, {dp * 1000:.0f} mm deep: the weight is right under the grip, it does not swing{tip}',
            more=0.0 if at == 'auto' else 0.05)
    return sorted(out, key=lambda g: g.risk)


def _grip_note(part, at):
    """One sentence for the log: how pick_for holds this part, and how sure that is."""
    try:
        gs = grips(part)
        if part.kind == 'disc':
            at = 'edge'
        g = next((g for g in gs if g.at == at), None) or next((g for g in gs if g.ok), None)
        return None if g is None else f'{g.why} (risk {g.risk:.1f} of 1)'
    except Exception:                                     # a note must never be the failure
        return None


def _hand_room(r, part):
    """embodiments change 11: how deep the whole hand, not only the jaws, would go into what stands next to the part, as far as the last
    see() showed it. Returns plan -> (cost, info), or None for a hand no wider than what it grips (a robot without `postures`)."""
    B = _BACKGROUND.get(r)
    if B is None or getattr(r, 'postures', None) is None:
        return None
    B = np.asarray(B, float)
    near = B[np.linalg.norm(B[:, :2] - part.center, axis=1) < 0.20]
    own = set(map(tuple, np.floor(part.P[:, :2] / _CELL).astype(int).tolist()))
    own = {(a + i, b + j) for a, b in own for i in (-1, 0, 1) for j in (-1, 0, 1)}
    near = near[[c not in own for c in map(tuple, np.floor(near[:, :2] / _CELL).astype(int).tolist())]]
    H = _heights(near)

    def room(plan):
        q = np.array(plan.q_at, float)
        q[5] = r.jaw(plan.gap_open)
        P = r.hand_points(q)
        U = _tops_under(H, P)
        free = float((P[:, 2] - U)[U > 0].min()) if (U > 0).any() else 1.0
        return ROOM_COST * max(0.0, HAND_FREE - free), dict(hand_room_mm=round(1000 * min(free, 0.1), 1))
    return room


def _with_room(room, check):
    """embodiments change 11: plan_grasp check: the given one and the hand's room."""
    if room is None:
        return check

    def both(plan):
        ok, cost, info = check(plan)
        more, seen = room(plan)
        return ok, cost + more, dict(info, **seen)
    return both


def _squared_up(r, p, plan):
    """embodiments change 13: gripped askew, a part with flat sides squares up to the jaws: how far it turns by that (rad)."""
    if getattr(r, 'postures', None) is None or p.box is None or p.box['shape'] not in ('square', 'rect') or p.handle is not None:
        return 0.0
    per = np.radians(p.box['sym_deg'])
    face = p.box['yaw'] + (0.0 if p.box['shape'] == 'square' else np.pi / 2)
    return float((plan.az - face + per / 2) % per - per / 2)


ROOM_COST = 300.0                  # per m the hand would go into something
GENTLE_N = 6.0                     # embodiments change 9: N per finger for dishes
DISHES = ('disc', 'cup')


def _usual_grip(r):
    """v7.2: a grip that does not go through pick_for (slide, turn, move_along) presses with the hand's usual force, whatever was held before it."""
    if getattr(r, 'grip_limit', None) is not None:
        r.grip_limit(None)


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
    if not isinstance(place, Place) and not callable(getattr(place, 'plan', None)):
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
    if isinstance(place, Place):                    # v6: is the spot free?
        why = _occupied(r, part, place)
        if why is not None:
            r.log('refusal', what='pick_for', label=str(why), detail=why.detail)
            return None, why
    r.log('grip', kind=part.kind, how=_grip_note(part, at))       # v6: said in words, for whoever reads the log
    state, tips = dict(part=part, plan=None), []

    def find(attempt):
        p = state['part']
        if attempt > 0:
            if state['plan'] is not None and _state(r) is not None:      # v7.1: the grasp that just missed or slipped: now from another side
                _state(r).setdefault('slips', []).append((np.asarray(p.center, float)[:2].copy(), float(state['plan'].az)))
            sc = see(r, roi=roi, show=False)
            p = sc.find(part.kind, near=p.center, within=0.04)
            if p is None:
                return 'perception'
            state['part'] = p
        if not isinstance(place, Place):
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
        turns = place.turns(p)                # a ValueError here explains itself: it is not caught
        c, w, top, floor, ref, z = _grip(p, at)
        if pads_above is not None:
            z = float(ref[2]) + pads_above + PAD_HALF_H
        if ref_z is not None:
            ref = np.r_[ref[:2], float(ref_z)]
        az_ = _azimuths(p, attempt)
        square = az_ is not None and p.box is not None and p.box['shape'] in ('square', 'rect')
        here = _now(r, p)                     # v6: the neighbours of the part, and those of its place
        there = here if place.loose or place.name in ('at', 'aside', 'beside') else []
        if place.base is not None:            # ... what else stands on or by the base
            there = [(q, P) for q, P in here if q.id != place.base.id and (place.base.on is None or q.id != place.base.on.id)]
        if place.container is not None:       # ... its walls: the jaw opens between them (v7: and what leans over it)
            there = [(place.container, _state(r)['now'].get(place.container.id, (0, place.container.P))[1])]
            there += [(q, P) for q, P in here if q.id != place.container.id and (q.on is None or q.on.id != place.container.id)
                      and (np.linalg.norm(P[:, :2] - np.asarray(place.xy, float)[:2], axis=1) < 0.05).any()]
        if place.orient is None and p.handle is None and place.name != 'at' and at != 'edge':
            turns = turns + [np.radians(a) for a in (30, -30, 60, -60, 90, -90)]        # any way round will do

        box_ = p.on if p.on is not None and p.on.kind == 'tray' and p.on.inside is not None and p.on.inside.get('u') is not None else None

        room_ = _hand_room(r, p)

        def in_the_box(later, turn):          # v7: the part lies in an open box: each finger halfway between it and the wall
            # v7.2: without room_ (change 11): it turned the wide hand away from the open lid and its fingers into the box's wall
            best = None
            z_ = grasp_z(top, floor) if z is None else z
            cands = az_ if az_ is not None else azimuths(c)
            for j, a in enumerate(cands):
                a = float(a)
                room = _room_inside(p.on, c, a, w)
                clear_, extra = float(np.clip(room[0] / 2, 0.003, 0.010)), float(np.clip(room[1] / 2, 0.003, 0.010))
                short = max(0.0, 0.003 - min(room))
                plan = plan_grasp(r, c, w, max(top, float(p.on.top)), z=z_, floor=floor, ref=ref, az=a, later=later, clear=clear_, open_extra=extra,
                                  check=_slip_cost(r, p, _neighbour_cost(turn, _as_pose(later[-1]), [], there, _face_cost(p) if square else None)))
                plan.cost += 200 * short + 20 * max(0.0, 0.010 - min(room)) + (0.2 if attempt % 2 == 1 and j < len(cands) // 2 else 0.0)
                plan.info['room_mm'] = [round(x * 1000, 1) for x in room]
                if best is None or plan.cost < best.cost:
                    best = plan
            return best

        def plan_at(hover):                   # v6.1: the best grasp with the carry at this height
            place.hover, best = float(hover), None
            if box_ is not None:
                for turn in turns:
                    later = place.poses(p, turn)
                    plan = in_the_box(later, turn)
                    plan._later = [_as_pose(x) for x in later]
                    plan.info = dict(plan.info, turn=turn)
                    plan.cost += 0.15 * abs(turn)
                    if best is None or plan.cost < best.cost:
                        best = plan
                    if best.ok and best.cost < 1.0:
                        break
                return best
            for extra in ((0.012,) if pads_above is not None else (OPEN_EXTRA, 0.008)):
                for turn in turns:
                    later = place.poses(p, turn)
                    plan = plan_grasp(r, c, w, top, z=z, floor=floor, ref=ref, az=az_, later=later, flip=attempt % 2 == 1,
                                      first_ok=False, check=_with_room(room_, _slip_cost(r, p, _neighbour_cost(turn, _as_pose(later[-1]), here, there,
                                                                                                               _face_cost(p) if square else None))),
                                      open_extra=extra)
                    plan._later = [_as_pose(x) for x in later]
                    plan.info = dict(plan.info, turn=turn)
                    plan.cost += 0.15 * abs(turn) + (0.0 if extra == OPEN_EXTRA or pads_above is not None else 0.3)
                    if best is None or plan.cost < best.cost:
                        best = plan
                    if best.ok and best.info.get('hit', 0.0) == 0.0 and best.cost < 2.0:
                        break
                if best.ok and best.info.get('hit_grasp', 0.0) == 0.0:
                    break
            return best

        asked = place.hover
        best = plan_at(asked)
        if not best.ok and best.reason == 'later_unreachable':      # v6.1: carry lower, as far as the place allows
            low = max([place.z + 0.008] + [float(t_) + CARRY_LOW for _, _, t_ in place.clear])
            levels = [h_ for h_ in np.arange(low, asked - 0.002, 0.004)][::-1]
            lo = plan_at(levels[-1]) if levels else best
            if lo.ok:
                a_, b_ = 0, len(levels) - 1               # the highest level that works lies in here
                while a_ < b_:
                    mid = (a_ + b_) // 2
                    got = plan_at(levels[mid])
                    a_, b_, lo = (a_, mid, got) if got.ok else (mid + 1, b_, lo)
                best, place.hover = lo, float(levels[b_])
                r.log('carry_lower', place=place.name, by_mm=round(1000 * (asked - place.hover)),
                      note='the height asked for is out of reach there')
            else:
                place.hover = asked
        plan, turn = best, best.info['turn']
        askew = _squared_up(r, p, plan) if square else 0.0
        if askew:                             # that much of the turn to its place is done already
            turn = float(wrap(turn - askew))
            plan.info['turn'] = turn
        touch = top - (float(plan.at[2]) - PAD_HALF_H)      # how much of the pads' height touches the part
        if touch < TIP_TOUCH:                 # v6: only the tips hold it: the jaw reads narrower than the part is
            plan.width = max(0.004, plan.width - TIP_DEEPER)
            tips.append(True)
        plan.info.update(target=place.target(p), height=float(top - ref[2]), part=p,
                         part_P=np.vstack([p.P, np.c_[p.P[:, :2], np.full(len(p.P), float(ref[2]))]]))
        state['plan'] = plan
        detail = None if plan.ok else _explain_grasp(r, plan, [f'over the place ({place.name}, at the carry height)',
                                                               f'down at the place ({place.name})'])
        if plan.ok:
            _via_above(r, plan, p)
        r.log('pick_for', attempt=attempt, kind=p.kind, ok=plan.ok, reason=plan.reason,
              az_deg=round(float(np.degrees(plan.az)), 1), turn_deg=round(float(np.degrees(turn)), 1),
              hit_mm=round(1000 * plan.info.get('hit', 0.0), 1), open_mm=_mm(plan.info.get('open_to')), **({} if 'room_mm' not in plan.info else dict(room_mm=plan.info['room_mm'])),
              **({} if 'hand_room_mm' not in plan.info else dict(hand_room_mm=plan.info['hand_room_mm'])),
              **({} if detail is None else dict(detail=detail)))
        return plan

    if isinstance(place, SlotPlace):
        grab_kw.setdefault('set_down', 0.001)
        grab_kw.setdefault('lift_s', 0.6)
    if isinstance(place, PourPlan):
        grab_kw.setdefault('back_up', 0.04)
    for k_, v_ in getattr(place, 'grab', {}).items():
        grab_kw.setdefault(k_, v_)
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
        if tips:                              # the encoder's calibration holds for full pads only
            held.ref_local = held.plan.ref_local.copy()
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


def _on_the_way(r, held):
    """v6: every part known to stand on the table, as obstacles for the carry: [(xy, radius, top)], each radius with
    the held part's own size, each top with what hangs below the held part's reference point (a lid's skirt)."""
    part = held.plan.info.get('part')
    if part is None:
        return []
    own = float(np.max(np.linalg.norm(_foot(part)[0], axis=1))) + 0.008
    below = 0.009 if part.kind == 'lid' else 0.0
    out = []
    for q, P in _now(r, part):
        c = (P[:, :2].min(axis=0) + P[:, :2].max(axis=0)) / 2
        out.append((c, float(np.percentile(np.linalg.norm(P[:, :2] - c, axis=1), 98)) + own,
                    float(np.percentile(P[:, 2], 98)) + below))
    return out


def _open_rising(r, R, open_to, rise=0.005):
    """Open the jaw without touching what is under the part. The moving jaw turns on a hinge beside it: its tip dips 2.5 mm while it opens to
    25 mm, and the hand itself sags 2-3 mm once the part no longer carries it. So: free the part, then rise while the jaw opens the rest."""
    r.open(min(open_to, r.gap() + 0.003), 0.15)
    j0, j1 = r.jaw(min(open_to, r.gap() + 0.003)), r.jaw(open_to)
    r.move_line(r.tcp() + [0, 0, rise], R, 0.3, jaw_fn=lambda u: j0 + min_jerk(u) * (j1 - j0), w_rot=0.08)


def put(r, held, place, wait=0.3, relax=False, compliant=False, search_axis=None, descent_speed=None):
    """Carry the held part over `place` (up, across at the hover height, clear of the place's obstacles), check it
    is still held, lower it at the place's descent speed, wait `wait` s, let go, rise above the part's top and fold
    the arm away.
    Returns None, or 'dropped' (no longer in the jaw after the carry).
    For a SlotPlace: carry above the slot turned across, look again, the insertion descent, release, check the
    crossing (and straighten it). Returns None or 'dropped'."""
    if hasattr(place, 'insert'):                         # a slot, a gap, a part stood on its end: the place does it
        why = place.insert(r, held)
        if why == 'dropped':
            _slipped(r, held)
        return why
    if isinstance(place, (tuple, list, np.ndarray)) and np.size(place) in (2, 3):      # v7: a bare point
        place = place_at(np.asarray(place, float).ravel()[:2], z=0.0 if np.size(place) == 2 else float(np.ravel(place)[2]))
    if isinstance(place, PourPlan):
        raise ValueError("put(r, held, pour): to pour, call pour_into(r, held, pour); then put the cup down with "
                         "put(r, held, place_at(xy))")
    if held is None:
        raise TypeError('put: held is None: pick_for failed; check its label first (held, why = pick_for(...); '
                        'if why: return why)')
    wait = _num(wait, 'wait', 0.0, 5.0, 's', '0.2-1')
    turn, xy = held.plan.info.get('turn', 0.0), held.plan.info.get('target', place.xy)
    if descent_speed is not None:
        place = _replace(place, descent_speed=_num(descent_speed, 'descent_speed', 0.002, 0.2, 'm/s', '0.01-0.05'))
    travel(r, held, np.r_[xy, place.hover], turn=turn, clear=list(place.clear) + _on_the_way(r, held))
    if not check_holding(r, held)['ok']:
        _slipped(r, held)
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
    off = float(np.linalg.norm((r.tcp_measured() - held.tcp_for(np.r_[xy, place.z], held.turn)[0])[:2]))
    if off > BLOCKED:                                    # v7.1: something is in the hand's way: do not let go here
        r.log('refusal', what='put', label='blocked', off_mm=round(1000 * off), detail='')
        r.move_line(r.tcp_measured() + [0, 0, max(0.0, z_in - float(r.tcp_measured()[2])) + 0.01], held.R(), 1.0)
        return Why('blocked', f'put: something stopped the hand {off * 100:.0f} cm short of the place (an open lid, a neighbour): the part is still in the jaw. Put it down elsewhere '
                              f'(place_aside), clear the way or choose another place, and look again')
    h = held.plan.info.get('height')
    tcp = r.tcp()
    # leave as high as the hand came in (clear of the place's walls and obstacles), and above the part's top
    z_up = max(tcp[2] + 0.03, z_in) if h is None else max(tcp[2] + 0.03, place.z + h + PAD_HALF_H + 0.02, z_in)
    open_to = held.plan.info.get('open_to') if place.open_to is None else place.open_to
    open_to = None if open_to is None else max(open_to, r.gap() + OPEN_MIN_EXTRA)     # never less than it holds
    wide = held.plan.gap_open if open_to is None else open_to
    if tcp[2] - TIP - place.z < 0.010 and wide > r.gap() + 0.006:       # v7: the fingertips are close over what the part stands on
        if relax:
            r.relax(held.R(), effort=held.effort)
        _open_rising(r, held.R(), wide)
    let_go(r, held, relax=relax, to=np.r_[tcp[:2], z_up], open_to=open_to, home=False)
    fold(r)
    _moved(r, held.plan.info.get('part'), xy, turn, held.plan.ref, place.z)
    return None


BLOCKED = 0.02            # m: the hand this far from where it lets go: something is in its way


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
    if not np.isfinite(a[:2]).all():
        raise ValueError(f'{name} is {a[:2].tolist()}: something it was computed from is NaN (a vector of length 0 that was divided by its length?)')
    return a[:2]


def _part(p, name='part'):
    if not isinstance(p, Part):
        what = 'a list' if isinstance(p, (list, tuple)) else type(p).__name__
        what += ' (for the part with that id: scene.get(id))' if isinstance(p, (int, np.integer)) else ''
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
DISC_D = (0.045, 0.17)            # its diameter range (v7: a coaster; a low one only, below)
DISC_LOW = 0.25                   # v7: a disc less than 6 cm across is at most this part of its diameter high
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
    if oc.radius < 0.030 and o['top'] > DISC_LOW * 2 * oc.radius:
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
        if z_wall <= RACK_TOP:                            # v6: the walls themselves, not what stands on a flat top (a pot)
            continue
        inner = (np.abs(qv) < Lv / 2 - 0.012) & (np.abs(qu) < Lu / 2 - 0.010)
        if inner.sum() < 30:
            continue
        flat = float(np.median(Q[inner, 2]))
        if (np.abs(Q[inner, 2] - flat) < 0.004).mean() > 0.6 and abs(float(np.median(Q[edge, 2])) - flat) < 0.006:
            continue                                      # v7: flat from edge to edge: a closed box with something on its lid, no slots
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
                                cover=round(float(np.median(cover)), 2), covers=np.round(cover, 2).tolist(),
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
               seen_width=float(np.ptp(np.percentile(qv, [1, 99]))),
               lean=float(np.arctan(fit[0])), n=int(len(Q)), Q=Q)


def look_held(r, held, near, axis, before, box=(0.045, 0.075), z_min=0.0, roi=VIEW):
    """Look at the part hanging in the jaws: the points new since `before` (an earlier look's points, e.g.
    scene.P_all: the background) within `box` (along `axis`, across it; m) of `near` (xy), below the jaws and above
    z_min. Its face nearest the base along `axis` (a unit xy vector) is fitted as a line front + slope * z.
    Returns Rec(z_low (its lowest point), lean (rad: the face's tilt from vertical, > 0 leaning away along axis),
    front (along axis from near, at z = 0), slope, across (its bottom's centre across axis from near), seen_width (v6.1: across
    axis; less than the part's width: something covers one side, and `across` is off by up to half of what is missing), n) or None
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
    r.log('look_held', found=m is not None, n=int(len(Q)),
          **({} if m is None else dict(lean_deg=round(float(np.degrees(m.lean)), 1),
                                        z_low_mm=round(m.z_low * 1000, 1), across_mm=round(m.across * 1000, 1))))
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
MAX_LEAN_FIX = 0.45                # rad: a larger measured lean is not trusted
ACROSS_MAX = 0.03                  # m: nor a part this far off across the gap (v6)
HAND_CLEAR = 0.002                 # v6: m between the hand and the rack when letting go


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


def _tops_under(H, P):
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
            # v6: the farthest free gap the hand can reach *and* where, letting go at the seat, it stays clear of the
            # rack's walls and fins; if it is clear at none, the one with the most room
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
                return min(float((P[:, 2] - _tops_under(H, P)).min()), float(P[:, 2].min()))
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
        try:                                              # v6: ... and what the arm hides now, from the last look
            P_bg = np.vstack([P_bg, _BACKGROUND.get(r, P_bg[:0])])
        except TypeError:
            pass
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
            if m is not None and (abs(m.lean) > MAX_LEAN_FIX or abs(m.across) > ACROSS_MAX):
                r.log('look_held_again', lean_deg=round(float(np.degrees(m.lean)), 1), across_mm=round(m.across * 1000, 1))
                r.hold(0.4)                               # v6: that is not the part: look once more, else leave it as it hangs
                m = look_held(r, held, sc, u, P_bg, box=(0.045, p_part.radius + 0.015), z_min=k['fin_top'] - 0.005)
                if m is not None and (abs(m.lean) > MAX_LEAN_FIX or abs(m.across) > ACROSS_MAX):
                    m = None
            if m is None:
                break
            d_th = float(m.lean)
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
HELD_MAX_LID = 0.014                # v6.1: ... a lid's, measured by its plate's edges, up to this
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


def _held_plate_xy(P, now, turn, part):
    """v6: the middle of a square lid's plate hanging from the jaws (xy), from its edges: both edges of a direction where
    the camera sees both, else the one on the camera's side (the hand hides the other). (None, n) if not clear."""
    b = part.box
    k = (np.linalg.norm(P[:, :2] - now[:2], axis=1) < 0.7 * float(np.hypot(*b['size'])) + 0.008) & \
        (P[:, 2] > now[2] - 0.002) & (P[:, 2] < now[2] + LID_T + 0.004)
    Q = P[k, :2] - now[:2]
    if b is None or b['shape'] == 'round' or len(Q) < 150:
        return None, len(Q)
    cam = np.asarray(_CAM['pos'], float)[:2] - now[:2]
    c = np.zeros(2)
    # the plate's middle against the knob the hand holds, as seen before the grasp
    for ax, size in ((b['u'], b['size'][0]), (b['v'], b['size'][1])):
        a = rot([0, 0, 1], turn)[:2, :2] @ np.asarray(ax, float)
        x = Q @ a
        lo, hi = np.percentile(x, [0.7, 99.3])
        if abs((hi - lo) - size) < 0.004:
            m = (lo + hi) / 2
        elif hi - lo < size:
            m = hi - size / 2 if cam @ a > 0 else lo + size / 2
        else:
            return None, len(Q)
        c = c + a * m
    return now[:2] + c, len(Q)


def _held_xy(r, held, part, pads_above):
    """Where the hanging part's middle is (xy), from one look: its side below the pads (no gripper there), fitted
    with the outline of its top face (the camera sees the near sides only). None if too few points."""
    now = held.where(r)
    zb = float(now[2])
    _, P = r.look(VIEW)
    if part.kind == 'lid':
        return _held_plate_xy(P, now, held.turn, part)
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
        if np.linalg.norm(err) < HELD_DONE or np.linalg.norm(err) > (HELD_MAX_LID if part.kind == 'lid' else HELD_MAX):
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
    Only for a part with straight sides (part.box; else empty). A knob on TOP of a lid is part.knob, not one of these. Use slide(r, part, feature, distance) to pull or push it."""
    _part(part, 'part')
    min_reach = _num(min_reach, 'min_reach', 0.001, 0.1, 'm', '0.004-0.01')
    b = part.box
    if b is None:
        return []                                          # v7: no straight sides, nothing sticks out of them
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
        raise TypeError('slide: feature must be one of protrusions(part): something that sticks out of a SIDE. ' + (ON_TOP if ON_TOP else 'What stands on '
                        'top (a lid\'s knob) is gripped from above (plan_grasp, r.grasp) and moved with r.move_line or r.follow'))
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

    _usual_grip(r)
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
           up=max(0.03, top + PAD_HALF_H + SLIDE_CLEAR - r.tcp()[2]), home=False)
    fold(r)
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


# ---------------------------------------------------------------------- v6: pushing
PUSH_FRONT = 0.008        # m: the closed pads' side faces are this far from the TCP along the gripper's y axis
PUSH_TIP = (0.006, 0.010) # m: the fingertips' height over the table while pushing (a third of the part's height; the arm
                          # sags 3 mm, and tips that touch the table stick and jump)
PUSH_SPREAD = 0.046       # m: ... or the two fingers this far apart, against a wide face (wider, the moving tip lifts)
PUSH_MIDS = ((0.0, 0.012, 0.020, 0.035, 0.046), (0.0049, 0.0075, 0.0108, 0.020, 0.0266))   # opening -> the fork's middle
PUSH_BEFORE = 0.015       # m: a push starts this far before the part
PUSH_MORE = 0.002         # m: ... and ends this much further than asked when a wall stops the part
PUSH_SPEED = 0.03         # m/s
PUSH_TALL = 0.055         # m: taller parts meet the hand above the fingers first
PUSH_FLUSH = 0.004        # m: gaps up to this are closed (the camera's error is of this size)
PUSH_NEAR = 0.006         # m: a free push is done this near to its goal
PUSH_SHIFT = (0.0, 0.01, 0.02, 0.03, 0.04)     # m along the face, when its middle is out of the hand's reach


def _faces(part):
    """The four side faces of a square-cornered part: [(middle xy, outward normal, half length)]."""
    b = part.box
    c, u, v = np.asarray(b['center'], float), np.asarray(b['u'], float), np.asarray(b['v'], float)
    L, W = np.asarray(b['size'], float) / 2
    return [(c + u * L, u, W), (c - u * L, -u, W), (c + v * W, v, L), (c - v * W, -v, L)]


def gap_to(part, wall):
    """The gap (m) between a part and a wall's near side: the larger of the part's two corners nearest the wall (0: flush);
    and the direction (unit xy) from the part to the wall."""
    n, b = _towards(part, wall)
    if part.box is not None and part.box['shape'] != 'round':
        x = np.sort(b - np.asarray(part.box['corners'], float) @ n)
        return float(max(0.0, x[1])), n
    return float(max(0.0, b - np.asarray(part.center, float)[:2] @ n - part.length / 2)), n


def _flush_travel(part, wall):
    """How far (m) the middle of the face behind has to go until the part, lined up with the wall, touches it."""
    n, b = _towards(part, wall)
    if part.box is None or part.box['shape'] == 'round':
        return gap_to(part, wall)[0]
    m, nv, _ = max(_faces(part), key=lambda f: float(f[1] @ -n))
    size = 2 * abs(float((m - np.asarray(part.box['center'], float)) @ nv))
    return max(0.004, float(b - m @ n - size))


def _towards(part, wall):
    """(n, b): the wall's side that faces the part is the line x @ n = b; n points from the part to the wall."""
    if wall.box is None:
        raise ValueError('a straight wall or block is needed (its .box is None)')
    c = np.asarray(part.center, float)[:2]
    d = [(float((c - m) @ n), n, m) for m, n, h in _faces(wall)]
    if wall.length > 2 * wall.width:                          # a long thin one: one of its two long sides
        d = [x for x in d if abs(x[1] @ np.asarray(wall.box['v'], float)) > 0.7]
    _, n, m = max(d, key=lambda x: x[0])
    return -n, float(m @ -n)


def _same_part(r, sc, k, seen):
    """`seen` (a look after a push) is the part k, whose size is known: its pose from the sides that lie free (a side
    against a wall is hidden among the wall's points). Puts it into the scene and the memory under k's id."""
    if k.box is not None and k.box['shape'] != 'round' and k.kind != 'cup':
        band, _ = _top_band(seen.P)
        th, _, _ = _rect_fit(band[:, :2])
        th0 = float(np.arctan2(k.box['u'][1], k.box['u'][0]))
        turn_ = float((th - th0 + np.pi / 4) % (np.pi / 2) - np.pi / 4)
        Rz = rot([0, 0, 1], turn_)[:2, :2]
        u, v = Rz @ np.asarray(k.box['u'], float), Rz @ np.asarray(k.box['v'], float)
        near = [P[:, :2] for q, P in _now(r, seen) if q.id != k.id]
        near = np.vstack(near) if near else np.zeros((0, 2))
        mid = np.median(band[:, :2], axis=0)
        c = np.zeros(2)
        for e, size in ((u, float(k.box['size'][0])), (v, float(k.box['size'][1]))):
            x = band[:, :2] @ e
            lo, hi = np.percentile(x, [BOX_Q, 100 - BOX_Q])
            cut = size - (hi - lo) / (1 - 2 * BOX_Q / 100)
            if cut > 0.0015 and len(near):
                ends = [float(np.min(np.linalg.norm(near - (mid + e * (t - mid @ e)), axis=1))) for t in (lo, hi)]
                m = hi - size * (0.5 - BOX_Q / 100) if ends[0] < ends[1] else lo + size * (0.5 - BOX_Q / 100)
            else:
                m = (lo + hi) / 2
            c = c + e * m
    else:
        c, turn_ = np.asarray(seen.center, float)[:2], 0.0
    c0 = np.asarray(k.center, float)[:2]
    Rz = rot([0, 0, 1], turn_)
    P = (k.P - np.r_[c0, 0.0]) @ Rz.T + np.r_[c, 0.0]
    bx = k.box
    if bx is not None:
        bx = dict(bx, center=c + Rz[:2, :2] @ (np.asarray(bx['center'], float) - c0), u=Rz[:2, :2] @ np.asarray(bx['u'], float),
                  v=Rz[:2, :2] @ np.asarray(bx['v'], float), corners=(np.asarray(bx['corners'], float) - c0) @ Rz[:2, :2].T + c,
                  yaw=float(wrap(bx['yaw'] + turn_)))
    new = _replace(k, center=c, axis=Rz[:2, :2] @ np.asarray(k.axis, float), P=P, box=bx, n=seen.n)
    if k.rim is not None and seen.rim is not None:
        new.rim, new.handle = seen.rim, seen.handle
    sc.parts[:] = [new if p is seen else p for p in sc.parts]
    st = _state(r)
    if st is not None:
        for key in ('known', 'now', 'who'):
            st.setdefault(key, {}).pop(seen.id, None)
        st['known'][k.id] = dict(P=P, cells=_cells(P), part=new)
        st['now'][k.id] = (new, P)
        st['who'][k.id] = (k.kind, c.copy())
        st['prev'] = [x for x in st['prev'] if x[0] not in (seen.id, k.id)] + [(k.id, _cells(P))]
    return new


def push(r, part, against=None, to=None, distance=None, az=None, tries=6):
    """Push a part over the table with the fingers, look after each push and push again until it is there.
    against: a wall (kind 'wall', or a block that stays put), or a list of two: until the part is flush with it / with
    both (this lines a square part up with them); or to: an xy point (or a Place) for the part's middle; or distance (m)
    with az (rad, the direction).
    For parts too wide to grasp, or to line something up. Both fingers, spread, push on the middle of the
    face nearest to square to the push (the face turns square against them); a round part lies in their fork.
    Returns (Rec(part (as seen now), gaps (list, m, one per wall), left (m, to the goal), pushes, scene), None) or
    (None, Why): 'unreachable' (no way to stand behind the part), 'stuck' (it did not get there), 'perception',
    'occupied' (something else is in the way)."""
    _part(part)
    if sum(x is not None for x in (against, to, distance)) != 1:
        raise ValueError('push: give one of against= (a wall or a list of walls), to= (xy) or distance= (m, with az=)')
    walls = [] if against is None else (list(against) if isinstance(against, (list, tuple)) else [against])
    for w in walls:
        _part(w, 'against')
    if len(walls) > 2:
        raise ValueError('push: at most two walls')
    c0 = np.asarray(part.center, float)[:2]
    if to is not None:
        goal = to.target(part) if isinstance(to, Place) else _xy(to, 'to')
    elif distance is not None:
        if az is None:
            raise ValueError('push: distance= needs az= (the direction, rad)')
        a = _angle(az, 'az')
        goal = c0 + _num(distance, 'distance', 0.002, 0.25, 'm', '0.01-0.1') * np.array([np.cos(a), np.sin(a)])
    else:
        goal = None
    if part.kind in ('board', 'rack', 'mark', 'knob', 'wall'):
        raise ValueError(f'push: a {part.kind} cannot be pushed')
    if part.top > PUSH_TALL:
        raise ValueError(f'push: this {part.kind} is {part.top * 100:.1f} cm tall: over {PUSH_TALL * 100:.1f} cm the hand would hit '
                         f'its top before the fingers touch it, and knock it over. Pick it up instead (pick_for, put)')
    k, n, why, sc = part, 0, None, None
    last, stuck = {}, set()
    for _ in range(int(_num(tries, 'tries', 1, 10, 'times', '4-6'))):
        todo = []
        if goal is None:
            todo = [(*gap_to(k, w), _flush_travel(k, w), i) for i, w in enumerate(walls) if i not in stuck]
            todo = sorted([x for x in todo if x[0] > PUSH_FLUSH], key=lambda x: -x[0])
            # first the wall straight ahead (away from the base): it lines the part up, then along it
            # (a wall that is all but reached comes last)
            todo.sort(key=lambda x: (x[0] <= 2 * PUSH_FLUSH, not bool(x[1] @ (k.center / np.linalg.norm(k.center)) > 0.7)))
            more = PUSH_MORE
        else:
            d = goal - np.asarray(k.center, float)[:2]
            g = float(np.linalg.norm(d))
            todo = [(g, d / max(g, 1e-9), g, 0)] if g > PUSH_NEAR and 0 not in stuck else []
            more = 0.0
        if not todo:
            break
        for g, d, far, i in todo:
            why = _push_way(r, k, d, far, walls) or _push_once(r, k, d, far + more)
            if why is None:
                break
        if why is not None:
            break
        n += 1
        g0, i0 = g, i
        shift = np.asarray(k.center, float)[:2] + d * far
        _moved(r, k, shift)                                   # where it is now is only roughly known
        r.home()
        sc = see(r, show=False)
        other = [p for p in sc.parts if p.id not in [w.id for w in walls] and p.kind != 'wall'
                 and np.linalg.norm(np.asarray(p.center, float)[:2] - shift) < 0.06 and p.length > 0.5 * k.length]
        if not other:
            return None, Why('perception', 'push: the part was not found again after the push')
        k2 = next((p for p in other if p.id == part.id), None) or min(
            other, key=lambda p: float(np.linalg.norm(np.asarray(p.center, float)[:2] - shift)))
        k = _same_part(r, sc, k, k2)
        g1 = gap_to(k, walls[i0])[0] if goal is None else float(np.linalg.norm(goal - np.asarray(k.center, float)[:2]))
        last[i0] = last.get(i0, 0) + 1 if g0 - g1 < 0.0015 else 0
        if last[i0] >= (1 if g1 <= 2 * PUSH_FLUSH else 2):     # it does not move on that way
            stuck.add(i0)
    if goal is None:
        gaps = [gap_to(k, w)[0] for w in walls]
        left = max(gaps)
        ok = left <= 2 * PUSH_FLUSH
    else:
        gaps, left = [], float(np.linalg.norm(goal - np.asarray(k.center, float)[:2]))
        ok = left <= 2 * PUSH_NEAR
    r.log('push_done', pushes=n, gaps_mm=np.round(np.array(gaps) * 1000, 1).tolist(), left_mm=round(left * 1000, 1), ok=ok,
          why=None if why is None else str(why))
    if not ok:
        why = why or Why('stuck', f'after {n} pushes {left * 1000:.0f} mm are left')
        if n and why == 'unreachable':
            why = Why(str(why), f'{why.detail}; after {n} pushes {left * 1000:.0f} mm are left')
        r.log('refusal', what='push', label=str(why), detail=why.detail)
        return None, why
    if sc is None:
        sc = see(r, show=False)
    return Rec(part=k, gaps=gaps, left=left, pushes=n, scene=sc), None


def _push_way(r, k, d, g, walls):
    """None, or the refusal: something else lies in the way of the part."""
    if g < 0.006:
        return None
    others = [(q, P) for q, P in _now(r, k) if q.id not in [w.id for w in walls] and (k.on is None or q.id != k.on.id)
              and not (q.on is not None and q.on.id == k.id)]
    foot = _foot(k)
    for u in np.arange(0.01, g + 0.004, 0.01):
        room, who = _spot_room(r, k, np.asarray(k.center, float)[:2] + d * min(u, g), 0.0, 0.0, foot=foot, others=others)
        if room < -0.006:
            return Why('occupied', f'{_label(who)} lies in the way of the push, {min(u, g) * 100:.0f} cm on: move it away first')
    return None


def _push_once(r, k, d, dist):
    """One straight push of `k` by dist along d (unit xy): the closed pads against the face behind, or for a round part
    the open fork round it. None or a Why."""
    d = np.asarray(d, float)
    a = float(np.arctan2(d[1], d[0])) + np.pi / 2                       # the closing axis square to the push
    along = np.array([-d[1], d[0]])
    square = k.box is not None and k.box['shape'] != 'round' and k.kind != 'cup'
    c0 = np.asarray(k.center, float)[:2]
    if square:
        m, nv, half = max(_faces(k), key=lambda f: float(f[1] @ -d))
        # two fingers apart: the face turns square against both and stays so (one narrow point turns the box away)
        gap, back = float(np.clip(2 * half - 0.02, 0.0, PUSH_SPREAD)), PUSH_FRONT + PUSH_BEFORE
        gap = gap if gap >= 0.012 else 0.0
        shifts = [s_ for s_ in PUSH_SHIFT if s_ <= max(0.0, 0.7 * gap / 2)] or [0.0]
        fv = np.array([-nv[1], nv[0]])
        fv = fv if fv @ along > 0 else -fv
        sg = -1.0 if np.linalg.norm(m + fv * 0.01) > np.linalg.norm(m) else 1.0      # towards the base first
        spots = [m + fv * s_ * e * sg for s_ in shifts for e in ((1, -1) if s_ else (1,))]
        t_ = np.linspace(-1, 1, 41)[:, None]
        rim_ = np.vstack([f[0] + t_ * f[2] * np.array([-f[1][1], f[1][0]]) for f in _faces(k)])
    else:
        R_ = (k.rim['outer'] if k.rim is not None else k.length / 2)
        gap = float(np.clip(1.5 * R_, 0.015, 0.046))
        inner = max(0.0, gap / 2)
        reach_ = float(np.sqrt(max(R_ ** 2 - inner ** 2, 0.0)))           # the fork's tines touch the round here
        back = PUSH_FRONT + PUSH_BEFORE
        spots = [c0 - d * reach_]
    base = 0.0 if k.on is None else float(_foot(k)[1])
    z = base + TIP + float(np.clip((k.top - base) / 3, *PUSH_TIP))
    safe = max([k.top] + [q.top for q, P in _now(r, k)
                          if len(P) and np.min(np.linalg.norm(P[:, :2] - (c0 - d * (k.length / 2 + 0.02)), axis=1)) < 0.10]) + 0.045
    best, fails = None, []
    for spot in spots:
        for az_ in (a, a + np.pi):
            R = topdown_R(az_)
            c = np.array([np.cos(az_), np.sin(az_)])
            mid = float(np.interp(gap, *PUSH_MIDS))
            lead = 0.0
            if square:                                    # a crooked part's near corner stands out towards the hand
                near = np.abs((rim_ - spot) @ along) < mid + 0.012
                lead = max(0.0, float(np.max((spot - rim_[near]) @ d))) if near.any() else 0.0
            start = np.r_[spot - d * (back + lead) - c * mid, z]
            hit = any(_finger_hit_closed(r, start + np.r_[c * g_, 0.0], d, k) for g_ in ((0.0,) if gap == 0.0 else (0.0, gap)))
            ok, q = r.reach(start, R)
            fails.append((0, start, 'something stands where a finger comes down') if hit else (1, start, 'the arm does not reach there'))
            if ok and not hit:
                stop = start + np.r_[d * (PUSH_BEFORE + lead + dist), 0.0]
                ok, _ = r.reach(stop, R, q)
                fails[-1] = (2, stop, 'the arm does not reach the end of the push there')
            via = None
            if ok and not hit:                            # v6.1: over the spot (or behind it) first, as high as it goes, then down
                for h_ in np.arange(safe - z, max(k.top + 0.012 - z, 0.02) - 1e-6, -0.005):
                    for bk in (0.0, 0.02, 0.04):
                        v_ = start - np.r_[d * bk, 0.0] + np.r_[0.0, 0.0, h_]
                        ok_v, q_v = r.reach(v_, R, q)
                        if ok_v:
                            via = (v_, q_v, float(h_), bk)
                            break
                    if via is not None:
                        break
                if via is None:
                    ok = False
                    fails[-1] = (3, start, 'the hand cannot come down from above the part')
            if ok and not hit and (best is None or abs(q[4]) < abs(best[2][4])):
                best = (az_, start, q, R, PUSH_BEFORE + lead, via)
        if best is not None:
            break
    if best is None:
        _, at, what = max(fails, key=lambda x: x[0])
        return Why('unreachable', f'push: no way to push {dist * 100:.0f} cm in direction {np.degrees(np.arctan2(d[1], d[0])):.0f} deg: '
                   f'at ({at[0]:.3f}, {at[1]:.3f}), {np.hypot(*at[:2]) * 100:.0f} cm from the base, {what}')
    az_, start, q, R, free, (p_up, q_up, h_up, bk_up) = best
    end = start + np.r_[d * (free + dist), 0.0]
    up_ = np.r_[0.0, 0.0, h_up]
    jaw = r.jaw(gap)
    r.move_joints(q_up, 1.2, jaw=jaw)
    _stop(r)                                             # first over the spot, then down: the hand swings in over the part
    r.move_line(start, R, 0.7)
    _stop(r)                                             # straight down, then straight on: no rounded corner here
    out = r.move_line(end, R, max(0.6, (free + dist) / PUSH_SPEED))
    _stop(r)
    at = r.tcp_measured()                                # where a stopped part has held the hand, not where it was sent
    short = float((end - at)[:2] @ d)
    away = np.r_[at[:2] - d * 0.016, z]
    r.move_line(away, R, 0.5)
    _stop(r)                                             # clear of the part before going up
    r.move_line(away + up_, R, 0.5, w_rot=0.08)
    r.log('push', dist_mm=round(dist * 1000, 1), az_deg=round(float(np.degrees(np.arctan2(d[1], d[0]))), 1),
          at=np.round(start[:2] + d * (free + PUSH_FRONT), 4).tolist(), over_mm=round(h_up * 1000), behind_mm=round(bk_up * 1000), free_mm=round(free * 1000, 1), off_middle_mm=round(float(np.linalg.norm(spot - spots[0])) * 1000, 1),
          worst_ik_mm=round(out[1] * 1000, 1), stopped_short_mm=round(short * 1000, 1))
    return None


def _stop(r):
    """Finish the motion and stand still (the smooth robot rounds the corners between moves)."""
    if callable(getattr(r, 'flush', None)):
        r.flush()
    r.hold(0.15)


def _finger_hit_closed(r, tcp, d, k):
    """True if the closed fingers, coming down at tcp, would land on another part."""
    for q, P in _now(r, k):
        X = P[P[:, 2] > 0.008][:, :2] - np.asarray(tcp, float)[:2]
        if len(X) and (np.linalg.norm(X, axis=1) < 0.013).sum() >= 6:
            return True
    return False


# ---------------------------------------------------------------------- v6: turning a knob
TURN_STEP = 0.45          # rad per step of a turn; after each, the hand follows the knob's real axis (encoders)
TURN_SPEED = 1.1          # rad/s
TURN_DONE = 0.06          # rad: near enough
TURN_FAR = 2.0            # rad: more than this in one grip is tried only if the wrist reaches it, else in two grips


def turn(r, knob, to=None, angle=None, pointing=None, tries=2):
    """Grasp a knob (a part of kind 'knob' from see()) across its grip bar, turn it, let go and look again; what is
    missing is turned after (up to `tries` times).
    to: a Part or an xy point the knob's pointer shall face at the end (the smaller way round); or angle: turn by this
    much (rad, + is counter-clockwise from above; + or - picks the way round when an end stop forbids one of them).
    pointing: where the pointer is now (rad, roughly), only needed when see() could not tell (knob.pointer is None).
    Returns (Rec(turned (rad), error (rad: what is left to `to` or to the angle; None if not seen), knob (as seen now),
    scene), None) or (None, Why label): 'unreachable', 'grasp_miss', 'perception', 'stuck' (it did not turn: an end stop)."""
    _part(knob, 'knob')
    if knob.kind != 'knob' or knob.grip is None:
        raise ValueError(f"turn: a part of kind 'knob' (see().all('knob')), got a {knob.kind}")
    if (to is None) == (angle is None):
        raise ValueError('turn: give either to= (a Part or xy the pointer shall face) or angle= (rad)')
    goal_xy = None if to is None else np.asarray(to.center if isinstance(to, Part) else _xy(to, 'to'), float)[:2]
    left = None if angle is None else _angle(angle, 'angle')
    if pointing is not None:
        pointing = _angle(pointing, 'pointing')

    def nose(k, near=None):
        """The pointer's direction: seen, or the end of the bar nearest to `near`."""
        if k.pointer is not None and (near is None or k.pointer['seen']):
            return float(k.pointer['az'])
        if near is None:
            return None
        a = float(k.grip['az'])
        return a if abs(wrap(a - near)) <= np.pi / 2 else float(wrap(a + np.pi))

    def goal(k, now):
        return float(np.arctan2(*(goal_xy - k.center)[::-1]))
    now = nose(knob, pointing if knob.pointer is None else None)
    if left is None:
        if now is None:
            return None, Why('perception', 'turn: the knob\'s pointer is not seen (knob.pointer is None): give pointing= '
                             '(where it points now, roughly, in rad) or angle=')
        left = float(wrap(goal(knob, now) - now))
    total, k, sc, err = 0.0, knob, None, None
    for t_ in range(1 + int(_num(tries, 'tries', 0, 5, 'times', '1-3'))):
        done, why = _turn_once(r, k, left, first=t_ == 0)
        if why is not None:
            r.log('refusal', what='turn', label=str(why), detail=why.detail)
            return None, why
        total += done
        mem = (_state(r) or {}).get('noses', {})
        if k.id in mem:                                   # the nose went along with the hand (if it did not slip)
            mem[k.id] = (float(wrap(mem[k.id][0] + done)), 0.6 * mem[k.id][1])
        elif now is not None:
            mem[k.id] = (float(wrap(now + done)), NOSE_SURE)
        sc = see(r, show=False)
        k2 = sc.find('knob', near=k.center, within=0.02)
        if k2 is None:
            r.log('turn', turned_deg=round(float(np.degrees(total)), 1), seen=False)
            return Rec(turned=total, error=None, knob=None, scene=sc), None
        guess = None if now is None else float(wrap(now + done))
        a0 = nose(k2, guess) if guess is not None else None
        if goal_xy is not None:
            err = float(wrap(goal(k2, a0) - a0))
        else:
            seen = done if guess is None else float(done + wrap(a0 - guess))
            err = left - seen
        r.log('turn', turned_deg=round(float(np.degrees(total)), 1), seen=True, left_deg=round(float(np.degrees(err)), 1))
        k, now = k2, a0
        if abs(err) < TURN_DONE:
            break
        left = err
    if err is not None and abs(err) > 0.5 and abs(total) < 0.1:
        return None, Why('stuck', 'the knob did not turn: an end stop, or the grip slipped')
    return Rec(turned=total, error=err, knob=k, scene=sc), None


def _turn_once(r, k, delta, first=True):
    """One grip: turn by delta (or as far as the wrist goes). (turned by the hand, None) or (None, Why)."""
    g = k.grip
    ref = np.r_[np.asarray(k.center, float), float(g['base'])]
    top = float(g['top'])
    st = {}
    here = [(q, P) for q, P in _now(r, k) if q is not k.on and (k.on is None or q.id != k.on.id)]

    def find(attempt):
        best = None
        for share in (1.0, 0.6, 0.35):
            d = delta * share
            az = [g['az'] + np.pi / 2, g['az'] - np.pi / 2]
            for a in az if attempt % 2 == 0 else az[::-1]:
                p = plan_grasp(r, ref[:2], float(g['thickness']), top, floor=float(g['base']), ref=ref, az=[a],
                               later=[pose(ref, turn=d * u) for u in (0.5, 1.0)], first_ok=False, open_extra=0.012,
                               check=_neighbour_cost(0.0, _as_pose(ref), here, []))
                if best is None or p.cost < best[0].cost:
                    best = (p, d)
            if best[0].ok:
                break
        p, d = best
        if p.ok:
            p.width = max(0.002, p.width - TIP_DEEPER)
            st['delta'] = d
            _via_above(r, p, k, own_top=True)
        r.log('turn_grasp', attempt=attempt, ok=p.ok, reason=p.reason, turn_deg=round(float(np.degrees(d)), 1),
              az_deg=round(float(np.degrees(p.az)), 1))
        return p

    _usual_grip(r)
    held, why = pick(r, find, retries=2, tag='knob', lift=0.0, track_max=None, in_hand='planned')
    if held is None:
        return None, Why(why, 'turn: ' + ('the hand cannot reach the knob, or not turn that far there'
                                          if why == 'unreachable' else 'the jaws did not close on the grip bar'))
    d = st['delta']
    n = max(1, int(np.ceil(abs(d) / TURN_STEP)))
    c = ref.copy()
    for i in range(n + 1):
        t_ = d * i / n
        if i:
            held.turn = t_
            p_, R_ = held.tcp_for(c, t_)
            r.follow(lambda u, a=d * (i - 1) / n, b=t_: held.tcp_for(c, a + u * (b - a))[0],
                     lambda u, a=d * (i - 1) / n, b=t_: held.R(a + u * (b - a)), abs(d) / n / TURN_SPEED, w_rot=0.25)
        # where the knob really is, across the bar: the hand is pushed there (it gives way a little)
        x = held.R()[:2, 0]
        off = float((r.tcp_measured() - r.tcp())[:2] @ x)
        c[:2] += x * float(np.clip(off, -0.004, 0.004))
    r.hold(0.2)
    r.log('turn_axis', shift_mm=np.round((c - ref)[:2] * 1000, 1).tolist())
    let_go(r, held, open_to=float(g['thickness']) + 0.022, up=max(0.03, top - float(g['base']) + 0.02))
    return d, None


# ---------------------------------------------------------------------- v7: calls taken as they are meant
import sys as _sys


class Pose(tuple):
    """(p, R): a hand position and orientation; also as .p and .R."""
    p = property(lambda self: self[0])
    R = property(lambda self: self[1])


class Two(tuple):
    """(result, why) of a call that can fail. Meant to be unpacked; the fields of the result can also be read directly."""

    def __getattr__(self, k):
        if k.startswith('__'):
            raise AttributeError(k)
        if self[0] is None:
            raise AttributeError(f'.{k} of a call that failed ({self[1]}): it returns two values, unpack them: res, why = ...; if res is None: return why')
        return getattr(self[0], k)


def _goal(p, name, z=None, over=False):
    """A point from what stands for one: xyz, a Place (its carry height if `over`), a Part (its top), a (p, R) pair, or xy at the height z."""
    if isinstance(p, Place):
        return np.r_[np.asarray(p.xy, float)[:2], float(p.hover if over else p.z)]
    if isinstance(p, Part):
        return np.r_[np.asarray(p.center, float)[:2], float(p.top)]
    if isinstance(p, tuple) and len(p) == 2 and np.shape(p[1]) == (3, 3):
        p = p[0]
    if z is not None and np.size(p) == 2 and not isinstance(p, dict):
        p = np.r_[_xy(p, name), float(z)]
    return point(p, name)


class HeldPart(Held):
    def tcp_for(self, p, turn=None):
        return Pose(Held.tcp_for(self, _goal(p, 'p'), turn))


def _held(h):
    if isinstance(h, Held) and type(h) is Held:
        h.__class__ = HeldPart
        h.plan.info.setdefault('az', h.plan.az)
    return h


def _cross(a, b, *x, **k):
    """np.cross, also for two 2-D vectors (a number), as numpy 1 had it."""
    A, B = np.asarray(a), np.asarray(b)
    if not x and not k and A.shape[-1:] == (2,) == B.shape[-1:]:
        return A[..., 0] * B[..., 1] - A[..., 1] * B[..., 0]
    return _np_cross(a, b, *x, **k)


if not hasattr(np, '_cross3'):
    np._cross3 = np.cross
_np_cross = np._cross3
np.cross = _cross


def _own_grasp(r, held):
    """After a grasp that the program planned itself (plan_grasp, pick): what pick_for would have noted about the held part: which part of the
    last look it is, its points and its height, so that put, carry and reorient keep it off other things and the hand leaves above it."""
    plan = held.plan
    if 'part' in plan.info:
        return
    mid = plan.closed_at[:2] + plan.closing * plan.width / 2
    top = float(plan.above[2]) - PAD_HALF_H - 0.008                      # (plan_grasp puts `above` 8 mm over the part)
    plan.info.setdefault('height', top - float(plan.ref[2]))
    best, d_best = None, 0.012
    for q, P in _now(r, None):
        if not (plan.width > 0.6 * q.width or (q.kind == 'lid' and q.knob is not None)):
            continue                                                     # gripped by something small on it (a cabinet's knob): not held whole
        d = float(np.min(np.linalg.norm(P[:, :2] - mid, axis=1)))
        if d < d_best and abs(float(q.top) - top) < 0.02:
            best, d_best = q, d
    if best is not None:
        z0 = max(0.0, float(getattr(best, 'base', 0.0) or 0.0))
        plan.info.update(part=best)
        plan.info.setdefault('part_P', np.vstack([best.P, np.c_[best.P[:, :2], np.full(len(best.P), z0)]]))
    r.log('own_grasp', part=None if best is None else _label(best), height_mm=round(1000 * plan.info['height'], 1))


def _easy(fn):
    """fn with its goal taken as it is meant, or with its pair of results as a Two."""
    import functools
    name = fn.__name__

    @functools.wraps(fn)
    def call(r, *a, **k):
        a = list(a)
        if name in ('carry', 'move_object', 'lower') and (len(a) > 1 or 'p' in k):
            held, p = (a[0] if a else k['held']), (a[1] if len(a) > 1 else k['p'])
            if held is None:
                raise TypeError(f'{name}: held is None: the pick failed; check its label first (held, why = ...; if why: return why)')
            z = float(held.where(r)[2]) if name == 'carry' and hasattr(held, 'where') else None
            p = _goal(p, 'p', z=z, over=name == 'carry')
            if len(a) > 1:
                a[1] = p
            else:
                k['p'] = p
        if name == 'let_go' and k.get('to') is not None:
            k['to'] = _goal(k['to'], 'to', over=True)
        if name == 'reorient':
            tcp = r.tcp()
            for key, i in (('pivot', 2), ('to', 3)):
                v = a[i] if len(a) > i else k.get(key)
                if v is None or isinstance(v, str):
                    continue
                v = _goal(v, key, z=float(tcp[2]))                      # (x, y): at the hand's height
                if len(a) > i:
                    a[i] = v
                else:
                    k[key] = v
        if name == 'pick':
            f = a[0] if a else k.get('find')
            if isinstance(f, Part):                                     # pick(r, part): grasp it, to be put down anywhere near
                kw = {x: v for x, v in k.items() if x != 'find'}
                kw.pop('tag', None)
                return Two(pick_for(r, f, place_at(f.center, z=max(0.0, float(f.base or 0.0)) if isinstance(f.base, (int, float)) else 0.0), **kw))
            if f is not None and not callable(f):
                raise TypeError(f'pick: find must be a function find(attempt) that returns a GraspPlan, or a Part; got a {type(f).__name__}')
        out = fn(r, *a, **k)
        if name in ('pick', 'pick_for', 'slide', 'grab'):
            if name == 'grab':
                return _held(out)
            if name != 'slide':
                _held(out[0])
            if name == 'pick' and out[0] is not None and not _sys._getframe(1).f_globals.get('__name__', '').startswith('lib7'):
                _own_grasp(r, out[0])
            return Two(out)
        return out
    return call


ON_TOP = ''            # what slide() says about a knob on top (lib7 names its general step)
for _n in ('pick', 'pick_for', 'slide', 'grab', 'carry', 'move_object', 'lower', 'let_go', 'reorient'):
    globals()[_n] = _easy(globals()[_n])


__all__ = list(_V2_ALL) + ['np', 'VIEW', 'Z_CUT', 'Part', 'Scene', 'see', 'turn_to', 'Place', 'place_in', 'place_at',
                           'place_on', 'place_aside', 'place_beside', 'place_across', 'COLORS', 'turn', 'push', 'gap_to', 'grips', 'Rec', 'across', 'SlotPlace', 'place_in_slot', 'PourPlan',
                           'pour_plan', 'pour_into', 'pick_for', 'put', 'check_in', 'point', 'drop_robot',
                           'outline_circle', 'reorient', 'look_held', 'GapPlace', 'place_in_gap',
                           'Why', 'KINDS', 'openings', 'fits', 'place_in_opening', 'protrusions', 'slide', 'step', 'travel', 'fold', 'Pose', 'Two']
