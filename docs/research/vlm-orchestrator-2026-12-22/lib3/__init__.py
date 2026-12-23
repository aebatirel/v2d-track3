"""Action library v3.2 (frozen 2026-12-23): a task layer on top of library v2 (so101-viz `v2d_demo/actions2`, used unchanged).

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

Everything from actions2 (and v1) stays available. See API_v3.md.

    from lib3 import *
"""
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from actions2 import *                       # noqa: F401,F403
from actions2 import __all__ as _V2_ALL

VIEW = (-0.10, 0.40, -0.30, 0.30)   # the table area the fixed camera sees (x0, x1, y0, y1), m
Z_CUT = 0.10                        # points above this are ignored by see(): the folded arm can sit above parts
HANDLE_OUT = 0.006                  # a handle's points lie at least this far outside a cup's outer wall
TRAY_MAX_TOP, TRAY_MIN_LEN = 0.045, 0.09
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
               'knob', 'board', 'inside', 'slot', 'gap')


@dataclass
class Part:
    """One thing on the table, as the camera sees it. Lengths in m, angles in rad, xy in the robot's frame."""
    kind: str                       # 'tray' | 'cup' | 'lid' | 'board' | 'block'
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

    def __post_init__(self):
        for k in ('rim', 'handle', 'knob', 'board', 'inside'):
            setattr(self, k, _rec(getattr(self, k)))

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
        return self.width / 2

    def summary(self):
        s = dict(kind=self.kind, center=np.round(self.center, 4), top=round(self.top, 4),
                 length=round(self.length, 4), width=round(self.width, 4), n=self.n)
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
        return s


class Scene:
    """What one look saw: `parts` (largest first), the raw points `P` and the image `rgb`."""

    def __init__(self, parts, P, rgb):
        self.parts, self.P, self.rgb = parts, P, rgb

    def all(self, kind=None):
        return [p for p in self.parts if kind is None or p.kind == kind]

    def find(self, kind=None, near=None, within=None, exclude=()):
        """The largest part of that kind (any kind if None), or the nearest one to `near` (xy) within `within` m.
        None if there is none."""
        c = [p for p in self.all(kind) if not any(p is e for e in exclude)]
        if near is not None:
            near = np.asarray(near, float)[:2]
            c = [p for p in c if within is None or np.linalg.norm(p.center - near) <= within]
            c.sort(key=lambda p: np.linalg.norm(p.center - near))
        return c[0] if c else None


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


def _classify(r, o, boards):
    base = dict(center=np.asarray(o['center'], float), top=float(o['top']), length=float(o['length']),
                width=float(o['width']), axis=np.asarray(o['axis'], float), n=int(o['n']), P=o['P'])
    for b in boards:
        if np.linalg.norm(np.asarray(b['center'])[:2] - base['center']) < 0.02:
            # a board's geometry from the board finder (its top edge), which is more exact than the blob's
            base.update(center=np.asarray(b['center'], float)[:2], top=float(b['top']), length=float(b['length']),
                        axis=np.asarray(b['axis'], float)[:2], n=int(b.get('n', base['n'])))
            return Part('board', board=b, **base)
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
    if base['top'] < TRAY_MAX_TOP and base['length'] > TRAY_MIN_LEN:
        band = o['P'][o['P'][:, 2] > base['top'] - 0.006]
        lo, hi = np.percentile(band[:, :2], 2, axis=0), np.percentile(band[:, :2], 98, axis=0)
        base['center'] = (lo + hi) / 2
        return Part('tray', inside=dict(center=(lo + hi) / 2, size=hi - lo), **base)
    return Part('block', **base)


def see(r, roi=VIEW, z_cut=Z_CUT, show=True):
    """Look and classify. Needs: the arm folded out of the camera's view (r.home() or after let_go).
    Returns a Scene; logs a 'see' event with every part's summary. A part's kind comes from its shape only:
    - tray: low (top < 4.5 cm) and long (> 9 cm), e.g. a basket; `inside` = middle and extent of its walls;
    - cup: a circular rim with a hollow inside; `handle` if points stick out of the wall (its direction and reach);
    - lid: a knob at least 8 mm above a plate more than twice the knob's radius;
    - board: a thin board standing on an edge (see find_boards); block: anything else.
    Things that do not reach down to the table (the folded arm) are skipped."""
    rgb, P = r.look(roi)
    P = P[P[:, 2] < z_cut]
    boards = find_boards(P) or []
    objs = objects(P)
    standing = [o for o in objs if np.percentile(o['P'][:, 2], 2) < STANDS]
    parts = [_classify(r, o, boards) for o in standing]
    r.log('see', n=len(parts), parts=[p.summary() for p in parts], skipped_hanging=len(objs) - len(standing))
    if show:
        polys, texts = [], []
        for p in parts:
            rad = p.rim['outer'] if p.rim is not None else (p.knob['radius'] if p.knob is not None else 0.01)
            polys.append((circle_pts(p.center, rad, p.top), (0, 255, 0), True))
            texts.append(f'{p.kind} at ({p.center[0]:.3f}, {p.center[1]:.3f})')
        r.show(rgb, polys=polys, texts=texts)
    return Scene(parts, P, rgb)


def turn_to(part, feature='handle', az=0.0):
    """The turn (rad, about the vertical, to apply while carrying) that points the part's `feature` at azimuth `az`.
    feature 'handle': a cup's handle points at az. feature 'axis': the part's long axis lies along az (either way
    round: the smaller turn). Raises ValueError, saying what to use instead, if the part has no such feature."""
    if feature == 'axis':
        d = float(wrap(az - part.az))
        return d - np.pi if d > np.pi / 2 else (d + np.pi if d <= -np.pi / 2 else d)
    if feature == 'handle':
        if part.handle is None:
            raise ValueError(f"orient=('handle', ...): this {part.kind} has no handle seen. Use orient=None, or "
                             f"('axis', az) to turn a part by its long axis")
        return float(wrap(az - part.handle['az']))
    raise ValueError(f"orient=({feature!r}, ...): unknown feature. Use ('handle', az) for a cup's handle or "
                     f"('axis', az) for a part's long axis (boards, blocks)")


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
    floor = 0.004 if floor is None else float(floor)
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


def place_at(xy, z=0.0, hover=None, clear=(), orient=None, gap=0.002, descent_speed=0.02):
    """A Place at a point on a surface of height z (default the table): the underside goes to z + gap.
    hover: the carry's height for the underside (default z + 4 cm); clear: obstacles [(xy, radius, top)]."""
    return Place(np.asarray(xy, float)[:2], float(z) + gap, float(z) + 0.04 if hover is None else float(hover),
                 list(clear), orient, True, float(descent_speed), 'at')


def place_on(base, part, depth=0.0, gap=0.0, clear_over=0.01, orient=None, descent_speed=0.02):
    """A Place on top of `base`: on a cup's rim (centred on it) or on any part's top. The held part's reference
    point (its underside) goes to base.top + gap. depth: how far the held part reaches below its reference point
    (a lid's skirt, a peg); the carry passes with the part's lowest point clear_over above the base."""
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
    z = part.top - PAD_HALF_H + 0.003 if at in ('top', 'high') else None
    return part.center, w, part.top, 0.0, np.r_[part.center, 0.0], z


def _azimuths(part, attempt):
    if part.handle is not None:                       # jaws square to the handle, so they close on the wall
        sides = (1, -1) if attempt % 2 == 0 else (-1, 1)
        return [part.handle['az'] + s * np.pi / 2 + np.radians(o) for s in sides for o in (0, 20, -20, 40, -40)]
    if part.kind in ('block', 'board') and part.length > MAX_GRASP_WIDTH:   # close across the short side
        a = float(np.arctan2(part.axis[1], part.axis[0])) + np.pi / 2
        sides = (0, np.pi) if attempt % 2 == 0 else (np.pi, 0)
        return [a + s + np.radians(o) for s in sides for o in (0, 15, -15, 30, -30)]
    return None


def pick_for(r, part, place, at='auto', retries=2, roi=VIEW, ref_z=None, **grab_kw):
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
    has no feature for."""
    state = dict(part=part)

    def find(attempt):
        p = state['part']
        if attempt > 0:
            sc = see(r, roi=roi, show=False)
            p = sc.find(part.kind, near=p.center, within=0.04)
            if p is None:
                return 'perception'
            state['part'] = p
        if isinstance(place, (SlotPlace, PourPlan)):
            return place.plan(r, p, attempt)
        turn = place.turn(p)                  # a ValueError here explains itself: it is not caught
        c, w, top, floor, ref, z = _grip(p, at)
        if ref_z is not None:
            ref = np.r_[ref[:2], float(ref_z)]
        plan = plan_grasp(r, c, w, top, z=z, floor=floor, ref=ref, az=_azimuths(p, attempt), later=place.poses(p),
                          flip=attempt % 2 == 1, first_ok=False)
        plan.info.update(turn=turn, target=place.target(p), height=float(top - ref[2]))
        r.log('pick_for', attempt=attempt, kind=p.kind, ok=plan.ok, reason=plan.reason,
              az_deg=round(float(np.degrees(plan.az)), 1), turn_deg=round(float(np.degrees(turn)), 1))
        return plan

    if isinstance(place, SlotPlace):
        grab_kw.setdefault('set_down', 0.001)
        grab_kw.setdefault('lift_s', 0.6)
    if isinstance(place, PourPlan):
        grab_kw.setdefault('back_up', 0.04)
    grab_kw.setdefault('set_down', 0.002)
    if part.kind == 'lid':                   # held by its knob, the part hangs: no tracking-error judgement
        grab_kw.setdefault('track_max', None)
        grab_kw.setdefault('check_before_lift', True)
        grab_kw.setdefault('close_s', 0.4)
    return pick(r, find, retries=retries, tag='pick', **grab_kw)


def put(r, held, place, wait=0.3, relax=False, compliant=False, search_axis=None):
    """Carry the held part over `place` (up, across at the hover height, clear of the place's obstacles), check it
    is still held, lower it at the place's descent speed, wait `wait` s, let go, rise above the part's top and fold
    the arm away.
    Returns None, or 'dropped' (no longer in the jaw after the carry).
    For a SlotPlace: carry above the slot turned across, look again, the insertion descent, release, check the
    crossing (and straighten it). Returns None or 'dropped'."""
    if isinstance(place, SlotPlace):
        return place.insert(r, held)
    if isinstance(place, PourPlan):
        raise ValueError("put(r, held, pour): to pour, call pour_into(r, held, pour); then put the cup down with "
                         "put(r, held, place_at(xy))")
    turn, xy = held.plan.info.get('turn', 0.0), held.plan.info.get('target', place.xy)
    carry(r, held, np.r_[xy, place.hover], turn=turn, clear=place.clear)
    if not check_holding(r, held)['ok']:
        return 'dropped'
    out = lower(r, held, np.r_[xy, place.z], speed=place.descent_speed, compliant=compliant, search_axis=search_axis)
    r.log('put', place=place.name, xy=np.round(xy, 4), seated=out.get('seated'))
    if wait:
        r.hold(wait)
    h = held.plan.info.get('height')
    tcp = r.tcp()
    up_to = None if h is None else np.r_[tcp[:2], max(tcp[2] + 0.03, place.z + h + PAD_HALF_H + 0.02)]
    let_go(r, held, relax=relax, to=up_to)            # up above the part's top before folding away
    return None


def check_in(r, kind, place, within=0.03, roi=VIEW):
    """Look again: is a part of `kind` within `within` m of the place's xy? Logs and returns dict(ok, offset_mm)."""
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
        for sc in ((1, -1) if attempt % 2 == 0 else (-1, 1)):
            for pk in peaks:
                theta_fn = lambda u, pk=pk: pk * tilt(u)

                def check(plan, sc=sc, theta_fn=theta_fn):
                    lip_local = plan.ref_local + [0, sc * Rv, Hv]
                    qh = plan.q_at.copy()
                    qh[5] = r.jaw(2 * Rv)
                    _, wp, wr = _plan_pour(r, qh, sc, lip_local, L0, L1, theta_fn, s_grid, Ht, Hv, ct, Rt)
                    return wp < 0.004 and wr < 0.06, wp * 100 + wr, dict(wp=wp, wr=wr)

                plan = plan_grasp(r, c, 2 * Rv, Hv, az=np.arctan2(c[1], c[0]) + sc * np.pi / 2, check=check,
                                  roll_weight=0.0)
                plan.info.update(sc=sc, pk=pk, theta_fn=theta_fn, L1=L1, turn=0.0, target=np.asarray(c, float),
                                 src=src, height=float(Hv))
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


__all__ = list(_V2_ALL) + ['np', 'VIEW', 'Z_CUT', 'Part', 'Scene', 'see', 'turn_to', 'Place', 'place_in', 'place_at',
                           'place_on', 'place_aside', 'Rec', 'across', 'SlotPlace', 'place_in_slot', 'PourPlan',
                           'pour_plan', 'pour_into', 'pick_for', 'put', 'check_in']
