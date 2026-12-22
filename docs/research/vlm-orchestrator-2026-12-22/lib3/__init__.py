"""Action library v3.1: a task layer on top of library v2 (so101-viz `v2d_demo/actions2`, used unchanged).

v2 left geometry to the task program: finding parts in the point cloud, choosing grasp azimuths, heights and
reference points, and making sure the later poses are reachable with the grasp. The models that wrote v2 programs
failed mostly there (PLAN.md). v3 moves that into the library:

- `see(r)` classifies what the camera sees into typed parts (tray, cup with rim and handle, lid with knob, board,
  block) with their measurements;
- a `Place` says where a part goes (`place_in`, `place_at`) and with what orientation goal;
- `pick_for(r, part, place)` searches the grasp so that every pose of that place is reachable with it, keeps the
  jaws clear of handles, and retries from the other side after looking again;
- `put(r, held, place)` carries, checks the part is still held, lowers, waits and lets go.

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
            s['slot'] = None if self.board.get('slot') is None else np.round(self.board['slot'], 4)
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
    Needs a part with that feature (cup.handle); raises ValueError otherwise."""
    f = getattr(part, feature, None)
    if f is None or 'az' not in f:
        raise ValueError(f'turn_to: the {part.kind} has no {feature} with a direction')
    return float(wrap(az - f['az']))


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
            f = getattr(part, self.orient[0], None)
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
    held.plan.info has 'turn' (the carry's turn for the orientation goal) and 'target' (xy for the body)."""
    state = dict(part=part)

    def find(attempt):
        p = state['part']
        if attempt > 0:
            sc = see(r, roi=roi, show=False)
            p = sc.find(part.kind, near=p.center, within=0.04)
            if p is None:
                return 'perception'
            state['part'] = p
        try:
            turn = place.turn(p)
        except ValueError:
            return 'perception'
        c, w, top, floor, ref, z = _grip(p, at)
        if ref_z is not None:
            ref = np.r_[ref[:2], float(ref_z)]
        plan = plan_grasp(r, c, w, top, z=z, floor=floor, ref=ref, az=_azimuths(p, attempt), later=place.poses(p),
                          flip=attempt % 2 == 1, first_ok=False)
        plan.info.update(turn=turn, target=place.target(p))
        r.log('pick_for', attempt=attempt, kind=p.kind, ok=plan.ok, reason=plan.reason,
              az_deg=round(float(np.degrees(plan.az)), 1), turn_deg=round(float(np.degrees(turn)), 1))
        return plan

    grab_kw.setdefault('set_down', 0.002)
    if part.kind == 'lid':                   # held by its knob, the part hangs: no tracking-error judgement
        grab_kw.setdefault('track_max', None)
        grab_kw.setdefault('check_before_lift', True)
        grab_kw.setdefault('close_s', 0.4)
    return pick(r, find, retries=retries, tag='pick', **grab_kw)


def put(r, held, place, wait=0.3, relax=False, compliant=False, search_axis=None):
    """Carry the held part over `place` (up, across at the hover height, clear of the place's obstacles), check it
    is still held, lower it at the place's descent speed, wait `wait` s, let go and fold the arm away.
    Returns None, or 'dropped' (no longer in the jaw after the carry)."""
    turn, xy = held.plan.info.get('turn', 0.0), held.plan.info.get('target', place.xy)
    carry(r, held, np.r_[xy, place.hover], turn=turn, clear=place.clear)
    if not check_holding(r, held)['ok']:
        return 'dropped'
    out = lower(r, held, np.r_[xy, place.z], speed=place.descent_speed, compliant=compliant, search_axis=search_axis)
    r.log('put', place=place.name, xy=np.round(xy, 4), seated=out.get('seated'))
    if wait:
        r.hold(wait)
    let_go(r, held, relax=relax)
    return None


def check_in(r, kind, place, within=0.03, roi=VIEW):
    """Look again: is a part of `kind` within `within` m of the place's xy? Logs and returns dict(ok, offset_mm)."""
    sc = see(r, roi=roi, show=False)
    p = sc.find(kind, near=place.xy, within=within)
    out = dict(ok=p is not None, offset_mm=None if p is None else round(float(np.linalg.norm(p.center - place.xy)) * 1000, 1))
    r.log('check_in', kind=kind, **out)
    return out


__all__ = list(_V2_ALL) + ['np', 'VIEW', 'Z_CUT', 'Part', 'Scene', 'see', 'turn_to', 'Place', 'place_in', 'place_at',
                           'place_on', 'place_aside',
                           'pick_for', 'put', 'check_in']
