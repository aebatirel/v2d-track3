"""The general step of library v7 (PLAN.md, milestone 9): a part that is bound to something (a lid on its hinge or its track, a door, a
drawer) is moved along its path, and a long part that lies on its side is stood up on its end. The caller says what moves, along which path
and how far; the grasp, the hand's lean on the way and the way out are searched together for the whole path, because this 5-axis arm reaches
many places only with one of a few grasps. See API_v7.md.

    path = about_hinge(lid, np.radians(70), side='far')       or       path = along_track(lid, direction, 0.08)
    res, why = move_along(r, path)                            # open it
    ...
    res, why = move_along(r, res.back)                        # and shut it again
    place = place_upright(base, bottle); held, why = pick_for(r, bottle, place); why = put(r, held, place)"""
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from . import core as C
from .core import *                                       # noqa: F401,F403
from .core import _tilt_pose, Rec, Why

__all__ = ['Path', 'along_track', 'about_hinge', 'move_along', 'place_upright']

V_PATH = 0.04                     # m/s: a bound part is moved this fast
PAST_TRACK, PAST_HINGE = 0.007, np.radians(3)      # back to a stop: this far past where it came from, so that it ends at the stop
LAG_STOP = 0.006                  # m: the hand this far behind its command at the end: something stopped the part
SAMPLES = 9                       # poses along the path that are checked
LOST = 0.0015                     # m: the jaw closed this much further on the way: the part slipped out (0.1 mm at most in 60 ways that went well)
LEAVE_UP = 0.045                  # m: up after letting go of a lid that was swung
LEAVE_OVER = 0.004                # m: ... of something on a track: the fingertips this far over its top
EASE_S = 0.3                      # s: the squeeze is let out this slowly
AZ_COST = 0.012                   # per deg: the jaws' direction off the best one (across a track they drag the box round)
TILTS = np.radians([0, 4, 8, 12, 16, 20, 25, -8, -16, 32, 40, -25])      # the hand's lean at the end of the way (> 0: fingers outward)
HAND_NEAR = 0.006                 # m: the hand this near to another part on the way costs
AGAIN_ROOM = 0.006         # m: a part may come to rest this much further than planned and must still be within reach for the way back
JAW_BACK = 0.008           # m: the closed moving jaw is this much broader than the fixed finger, 2-4 cm above its tip
FINGER_HALF, FINGER_SIDE = 0.009, 0.013      # m: the closed fingers' half size across and along the closing direction


# ---------------------------------------------------------------------- the path
@dataclass
class Path:
    """How a part moves: a straight track or a turn about a hinge (made by along_track, about_hinge). amount: how far to go from where the
    part is now (m, or rad)."""
    kind: str                                 # 'track' | 'hinge'
    part: object = field(repr=False)
    spot: Rec                                 # where the hand takes it, with the part at rest (s = 0)
    amount: float
    d: np.ndarray                             # track: unit xyz of the motion; hinge: unit xy from the grip towards the hinge
    axis: Optional[np.ndarray] = None         # hinge: unit xyz; turning by +angle about it opens (raises) the part
    through: Optional[np.ndarray] = None      # hinge: a point (xyz) on the axis
    s0: float = 0.0                           # how far along the path the part is now
    stop: bool = False                        # the way ends at a stop (shut): go a little past it
    depth: float = 0.0                        # hinge: from the axis to the part's free edge (m)
    half: float = 0.0                         # hinge: half the part's width along the axis (m)
    feature: Optional[Rec] = field(repr=False, default=None)
    under: Optional[tuple] = field(repr=False, default=None)      # track: what it runs on, as it was: (Part, spot from its middle along u and v, d along u and v)

    def at(self, s, X=None):
        """Where the grip spot (or the points X, given for the part at rest) is with the part moved by s from rest."""
        X = np.r_[self.spot.xy, self.spot.z] if X is None else np.asarray(X, float)
        if self.kind == 'track':
            return X + self.d * s
        return self.through + (X - self.through) @ rot(self.axis, s).T

    @property
    def points(self):
        """xyz of the grip spot along the way (9 points)."""
        return np.array([self.at(s) for s in np.linspace(self.s0, self.s0 + self.amount, SAMPLES)])

    @property
    def end(self):
        """xyz of the grip spot at the end of the way."""
        return self.at(self.s0 + self.amount)

    def moved(self, by):
        """The path with the part moved by `by` along it."""
        return Path(self.kind, self.part, self.spot, self.amount, self.d, self.axis, self.through, self.s0 + float(by), self.stop, self.depth, self.half, self.feature, self.under)

    def back(self):
        """The way back to where the part came from (from where it is now: after moved(by))."""
        p = self.moved(0.0)
        p.amount, p.stop = -self.s0 if abs(self.s0) > 1e-9 else -self.amount, True
        return p

    def __iter__(self):
        raise TypeError('a Path is not a list of points: pass it to move_along(r, path); path.points has xyz along it')

    def __repr__(self):
        a = f'{self.amount * 1000:.0f} mm along ({self.d[0]:.2f}, {self.d[1]:.2f}, {self.d[2]:.2f})' if self.kind == 'track' else \
            f'{np.degrees(self.amount):.0f} deg about the axis ({self.axis[0]:.2f}, {self.axis[1]:.2f}, {self.axis[2]:.2f}) through {C._fmt(self.through)}'
        return f'Path({self.kind}: {a}, grip at {C._fmt(self.at(self.s0))})'


def _spot(part, feature=None):
    """Where the hand takes the part: Rec(xy, z (the middle of what it holds), top, base (of what is under it), width, kind, az)."""
    if feature is not None:
        return Rec(xy=np.asarray(feature['center'], float)[:2], z=float(feature['z']), top=float(feature['top']), base=float(feature['z']) - float(feature['width']) / 2,
                   width=float(feature['width']), kind='feature', az=float(feature['az']) + np.pi / 2)
    if part.kind == 'lid' and part.knob is not None:
        k = part.knob
        rad, base, top, xy = float(k['radius']), float(k['base_top']), float(k['top']), k['center']
        return Rec(xy=np.asarray(xy, float)[:2], z=max(top - rad, (top + base) / 2), top=top, base=base, width=float(np.clip(2 * rad, 0.006, 0.05)), kind='knob', az=None)
    if part.kind == 'knob':
        g = part.grip
        base = float(part.on.top) if part.on is not None else float(g['base'])
        bar = bool(g['bar'])
        w = float(g['thickness']) if bar else (float(g['length']) + float(g['thickness'])) / 2
        return Rec(xy=np.asarray(part.center, float)[:2], z=max(float(part.top) - w / 2, (float(part.top) + base) / 2), top=float(part.top), base=base,
                   width=float(np.clip(w, 0.006, 0.05)), kind='bar' if bar else 'knob', az=float(g['az']) + np.pi / 2 if bar else None)
    c, w, top, floor, ref, z = C._grip(part, 'auto')
    return Rec(xy=np.asarray(c, float)[:2], z=(float(top) + float(floor)) / 2, top=float(top), base=float(floor), width=float(w), kind='part',
               az=float(part.box['yaw']) if part.box is not None and part.box['shape'] != 'round' else None)


def _outline(part):
    """The straight-sided outline the part has or stands on: its box record, or None."""
    for p in (part, part.on):
        if p is not None and p.box is not None and p.box['shape'] != 'round':
            return p.box
    return None


def _direction(x, name):
    """A unit xy vector from a vector, or an azimuth (rad)."""
    if isinstance(x, str) or x is None:
        raise TypeError(f'{name}: a unit xy vector such as box.u, or an azimuth in rad, got {x!r}')
    a = np.asarray(x, float).ravel()
    if a.size == 1:
        a = np.array([np.cos(a[0]), np.sin(a[0]), 0.0])
    if a.size not in (2, 3) or not np.isfinite(a).all() or np.linalg.norm(a) < 1e-6:
        raise ValueError(f'{name}: a unit xy vector such as box.u, or an azimuth in rad, got {x!r}')
    a = np.r_[a, 0.0] if a.size == 2 else a
    return a / np.linalg.norm(a)


def along_track(part, direction, distance, feature=None):
    """The Path of a part that slides straight: a sliding lid (taken by its knob), a slider, a drawer, a block pushed along a wall.
    part: the Part to take hold of (a lid or a knob: by the knob). direction: which way it slides, a unit xy vector (e.g. box.u or -box.u of
    the thing it runs on: the long side) or an azimuth in rad; set square to the sides if it is within 12 deg of them. distance (m, > 0).
    feature: for a drawer, one of protrusions(part)."""
    C._part(part, 'part')
    d = _direction(direction, 'along_track: direction')
    distance = C._num(distance, 'distance', -0.3, 0.3, 'm', '0.03-0.10')
    if distance < 0:
        d, distance = -d, -distance
    b = _outline(part)
    if feature is not None:
        n = np.r_[np.asarray(feature['normal'], float), 0.0]
        d = n * (1.0 if n @ d >= 0 else -1.0)
    elif b is not None and abs(d[2]) < 0.1:
        for f in (b['u'], b['v']):
            f = np.r_[np.asarray(f, float)[:2], 0.0]
            if abs(f @ d) > np.cos(np.radians(12)):
                d = f * np.sign(f @ d)
    k, w = _spot(part, feature), part.on
    under = None
    if feature is None and w is not None and w.box is not None and w.box['shape'] != 'round':
        u, v = np.asarray(w.box['u'], float)[:2], np.asarray(w.box['v'], float)[:2]
        x = k.xy - np.asarray(w.box['center'], float)[:2]
        under = (w, np.array([x @ u, x @ v]), np.array([d[:2] @ u, d[:2] @ v]))
    return Path('track', part, k, float(distance), d, feature=feature, under=under)


SIDES = ('far', 'near', 'left', 'right')


def about_hinge(part, angle, side='far', hinge=None, axis=None, thickness=None):
    """The Path of a part that turns about a hinge: a chest's lid, a flap, a door.
    part: the Part to take hold of (a lid: by its knob). angle (rad, > 0 opens it: a lid's free edge goes up; a door: counter-clockwise).
    side: along which edge of the lid the hinge runs: 'far' (from the robot's base), 'near', 'left', 'right' (seen from the base), or an xy
    vector from the lid's middle to that edge. The hinge then lies along that edge, at the height of the lid's underside.
    Or give it yourself: hinge=(x, y, z) a point on it, axis=(x, y, z) its direction ((0, 0, 1): a door).
    A lid that stands open (lid.open) and was moved by move_along: use res.back to shut it."""
    C._part(part, 'part')
    angle = float(angle)
    if not np.isfinite(angle) or abs(angle) > np.radians(200):
        raise ValueError(f'about_hinge: angle in rad (np.radians(70)), got {angle:g}')
    if abs(angle) > np.radians(145) and (axis is None or abs(np.asarray(axis, float).ravel()[-1]) < 0.5):
        raise ValueError(f'about_hinge: {np.degrees(angle):.0f} deg is further than the arm can swing a lid over a level hinge (up to about 140); 70 to 100 is enough to reach under it')
    if part.open is not None:
        raise ValueError("about_hinge: this lid stands open: to shut it, move_along(r, res.back) with the res of the move that opened it")
    k = _spot(part)
    g = np.r_[k.xy, k.z]
    if hinge is not None:
        h = point(hinge, 'hinge')
        if axis is None:
            out = np.r_[h[:2] - g[:2], 0.0]
            axis = np.array([-out[1], out[0], 0.0])
        a = np.asarray(axis, float).ravel()
        if a.size != 3 or np.linalg.norm(a) < 1e-6:
            raise ValueError('about_hinge: axis = the direction of the hinge line, (x, y, z)')
        a = a / np.linalg.norm(a)
        d = h - g
        d = d - a * (d @ a)
        depth, half = float(np.linalg.norm(d)) + 0.01, 0.03
        d = np.r_[d[:2], 0.0] / max(np.linalg.norm(d[:2]), 1e-9)
    else:
        b = part.box if part.box is not None else _outline(part)
        if b is None:
            raise ValueError(f'about_hinge: this {part.kind} has no straight sides seen: give hinge=(x, y, z), a point on the hinge, and axis')
        c = np.asarray(b['center'], float)
        out = radial(c)
        out = np.asarray(out, float)[:2]
        want = {'far': out, 'near': -out, 'left': np.array([-out[1], out[0]]), 'right': np.array([out[1], -out[0]])}
        if isinstance(side, str):
            if side not in want:
                raise ValueError(f'about_hinge: side={side!r}; one of {", ".join(map(repr, SIDES))} or an xy vector from the middle to the hinge')
            w = want[side]
        else:
            w = _direction(side, 'about_hinge: side')[:2]
        u, v = np.asarray(b['u'], float)[:2], np.asarray(b['v'], float)[:2]
        L, W = float(b['size'][0]), float(b['size'][1])
        n, depth, half = (u, L, W / 2) if abs(u @ w) > abs(v @ w) else (v, W, L / 2)
        n = n if n @ w > 0 else -n
        top = k.base if k.kind in ('knob', 'bar') else k.top
        h = np.r_[c + n * depth / 2, top - (C.LID_T if thickness is None else float(thickness))]
        d = np.r_[n, 0.0]
        a = np.array([d[1], -d[0], 0.0])
    if abs(a[2]) < 0.5:                                                 # + raises the free edge
        if np.cross(a, g - h)[2] < 0:
            a = -a
    elif a[2] < 0:
        a = -a
    return Path('hinge', part, k, angle, d, axis=a, through=h, depth=depth, half=half)


# ---------------------------------------------------------------------- the hand on the way
class _Way:
    """The hand's poses along a path for one grasp: az (closing direction at the start), local (the spot in the hand), tilt (at the end)."""

    def __init__(self, path, amount, az, local, tilt=0.0, wrist='free'):
        self.path, self.amount, self.az, self.local, self.tilt, self.wrist = path, float(amount), float(az), np.asarray(local, float), float(tilt), wrist
        self.flat = path.kind == 'track'
        self.door = path.kind == 'hinge' and abs(path.axis[2]) > 0.5
        if not self.flat and not self.door:
            x = path.at(path.s0)
            psi = _tilt_pose(x, 0.0, self.local, self.az - np.arctan2(x[1], x[0]))[2]
            self.a_rel = float(wrap(self.az - psi))
            t = np.array([-np.sin(psi), np.cos(psi), 0.0])
            self.along = float(path.axis @ t)

    def hand(self, u):
        """(TCP, R) with the part `u` (0-1) of the way along."""
        p = self.path
        s = p.s0 + self.amount * u
        x = p.at(s)
        if self.flat:
            R = topdown_R(self.az)
            return x - R @ self.local, R
        if self.door:
            R = topdown_R(self.az + (1.0 - self.tilt) * (s - p.s0))
            return x - R @ self.local, R
        th = self.tilt * u if self.wrist == 'free' else -(1.0 - self.tilt) * (s - p.s0) * self.along
        tcp, R, _ = _tilt_pose(x, th, self.local, self.a_rel)
        return tcp, R

    def joints(self, r, q, n=SAMPLES):
        """The joint vectors along the way (None: out of reach somewhere), and up off the end."""
        Q = []
        for u in np.linspace(0, 1, n):
            ok, q = r.reach(*self.hand(u), q, loose=self.flat)
            if not ok:
                return None
            Q.append(q)
        tcp, R = self.hand(1.0)
        q, ep, er = r.ik(tcp + [0, 0, self.up()], R, q, w_rot=0.08)
        return Q if ep < 0.004 and er < 0.7 else None

    def up(self):
        """How far the hand rises after letting go (m)."""
        if not self.flat:
            return LEAVE_UP
        k = self.path.spot
        return float(np.clip(k.top - k.z + self.local[2] + PAD_HALF_H + LEAVE_OVER, 0.015, LEAVE_UP))

    def follow(self, r, T):
        f = lambda u: self.hand(min_jerk(u))
        return r.follow(lambda u: f(u)[0], lambda u: f(u)[1], T)


def _az_list(path, k, amount=1.0):
    """Closing directions to try, best first: [(az, cost)]."""
    turned = 0.0
    if k.az is not None:                                                # a bar, a feature, straight sides: square to them
        base, offs = k.az, (0, 12, -12) if k.kind == 'bar' else (0,)
        more = (0.0,) if k.kind in ('bar', 'feature') else (0.0, np.pi / 2)
        return [(base + m + np.radians(o) + f, 0.01 * abs(o)) for m in more for o in offs for f in (0, np.pi)]
    if path.kind == 'track':                                            # the jaws close along the motion: they push, not only rub
        a = float(np.arctan2(path.d[1], path.d[0])) + (0.0 if amount > 0 else np.pi)      # the fixed finger behind: it springs back a little when
        turned = 0.10                                                   # the jaw opens, and then pushes the part on, not back
        offs = (0, 15, -15, 30, -30, 45, -45, 65, -65, 90)
    elif abs(path.axis[2]) > 0.5:
        t = np.cross(path.axis, path.at(path.s0) - path.through)
        a, offs = float(np.arctan2(t[1], t[0])), (0, 15, -15, 30, -30, 50, -50, 75, -75, 90)
    else:                                                               # the fingers to the left and right of the lid's middle line
        a, offs = float(np.arctan2(path.axis[1], path.axis[0])), (0, 12, -12, 25, -25)
    return [(a + np.radians(o) + f, AZ_COST * abs(o) + (turned if f else 0.0)) for o in offs for f in (0, np.pi)]


def _others(r, path):
    """A tree of the points of what else stands there (not the part, nor what it is on), or None."""
    p = path.part
    skip = {p.id} | ({p.on.id} if p.on is not None else set())
    x, k = path.at(path.s0), path.spot
    here = lambda Q: ((np.linalg.norm(Q[:, :2] - x[:2], axis=1) < 0.012) & (Q[:, 2] > k.base + x[2] - k.z - 0.005)).sum() > 10      # the part itself, by another name
    P = [Q for q, Q in C._now(r) if q.id not in skip and (q.on is None or q.on.id not in skip) and not here(Q)]
    P = np.vstack([C._columns(Q) for Q in P]) if P else np.zeros((0, 3))
    return C._Tree(P) if len(P) else None


class _LeanIn:
    """v7.1: the robot for planning, but over the grasp (more than 1 cm above it) the hand may lean up to 20 deg: at the edge of the reach the part can
    be held upright while the place 3 cm above it cannot be reached upright."""

    def __init__(self, r, z):
        self._r, self._z = r, z

    def __getattr__(self, name):
        return getattr(self._r, name)

    def reach(self, p, R, q0, loose=False):
        ok, q = self._r.reach(p, R, q0, loose=loose)
        if ok or loose or p[2] < self._z + 0.010:
            return ok, q
        q, ep, er = self._r.ik(p, R, q0, w_rot=0.03)
        return ep < 0.004 and er < 0.35, q


def _grip_plan(r, path, k, amount, wrist, attempt, again, tree):
    """The best grasp of the spot k with which the hand can go the whole way: a GraspPlan (ok or not)."""
    x = path.at(path.s0)
    hinge = path.kind == 'hinge' and abs(path.axis[2]) < 0.5
    small = k.kind in ('knob', 'bar')
    z = None
    if hinge and small:                                                 # high on the knob: the fingertips stay off the lid that turns under them
        z = min(x[2] + PAD_HALF_H - 0.006, k.top + PAD_HALF_H - 0.008)
    lift = x[2] - k.z                                                   # the spot is that much higher (or lower) than at rest
    best = None
    sizes = ((0.010, 0.018), (0.008, 0.012)) if small else ((C.CLEAR if hasattr(C, 'CLEAR') else 0.012, C.OPEN_EXTRA), (0.006, 0.008))
    offs = {round(float(wrap(a)), 6): c for a, c in _az_list(path, k, amount)}
    slips = [az for xy, az in (C._state(r) or {}).get('slips', ()) if np.linalg.norm(xy - x[:2]) < 0.04]      # v7.1: it slipped out of such a grasp here

    def check(plan):
        got = None
        for i, tilt in enumerate(TILTS if hinge and wrist == 'free' else (0.0,) if path.kind == 'track' else (0.0, 0.15, 0.3, 0.5)):
            way = _Way(path, amount, plan.az, plan.ref_local, tilt, wrist)
            Q = way.joints(r, plan.q_at)
            if Q is None:
                continue
            near = 1.0
            if tree is not None:
                jaw = r.jaw(plan.gap_open)
                near = min(float(tree.query(r.hand_points(np.r_[q[:5], jaw])[::2])[0].min()) for q in Q[::2])
            cost = 0.02 * i + 150 * max(0.0, HAND_NEAR - near) + offs.get(round(float(wrap(plan.az)), 6), 0.0)
            cost += C.SLIP_COST * sum(abs(wrap(plan.az - a)) < np.radians(25) for a in slips)
            if got is None or cost < got[0]:
                got = (cost, dict(way=way, near_mm=round(near * 1000, 1), tilt_deg=round(float(np.degrees(tilt)), 1)))
            if near > HAND_NEAR:
                break
        return (False, 0.0) if got is None else (True, got[0], got[1])

    zg = C.grasp_z(k.top + lift, k.base + lift) if z is None else z
    lean = (False, True) if path.kind == 'track' and hasattr(r, 'reach') else (False,)
    for le, (clear, extra) in [(le, sz) for le in lean for sz in sizes]:
        plan = plan_grasp(_LeanIn(r, zg) if le else r, x[:2], k.width, k.top + lift, z=z, floor=k.base + lift, ref=x, az=[a for a, _ in _az_list(path, k, amount)], check=check,
                          clear=clear, open_extra=extra, first_ok=False, flip=attempt % 2 == 1, roll_weight=0.4)
        if best is None or plan.cost < best.cost:
            best = plan
        if best.ok:
            break
    if best.ok and again and path.kind == 'track':                      # can it be taken again there, for the way back?
        e = path.moved(amount).at(path.s0 + amount)
        for dx in (0.0, PAST_TRACK + AGAIN_ROOM):
            y = e + path.d * dx * np.sign(amount)
            p2 = plan_grasp(_LeanIn(r, zg + y[2] - x[2]), y[:2], k.width, k.top + (y[2] - k.z), floor=k.base + (y[2] - k.z), ref=y, az=[a for a, _ in _az_list(path, k, -amount)],
                            later=[pose(x, loose=True)], clear=0.010, open_extra=0.018, first_ok=True)
            if not p2.ok:
                best.ok, best.reason, best.cost = False, 'not_again', best.cost + 10
                break
    return best


def _with_base(r, path):
    """What the part runs on may have been moved or turned a little since: the track goes with it."""
    if path.under is None:
        return
    w, x, e = path.under
    q = next((q for q, _ in C._now(r) if q.id == w.id), None)
    if q is None or q.box is None or q.box['shape'] == 'round' or np.abs(np.sort(q.box['size']) - np.sort(w.box['size'])).max() > 0.007:
        return
    u0 = np.asarray(w.box['u'], float)[:2]
    u = max((np.asarray(f, float)[:2] * g for f in (q.box['u'], q.box['v']) for g in (1, -1)), key=lambda f: f @ u0)
    c = np.asarray(q.box['center'], float)[:2]
    if u @ u0 < np.cos(np.radians(15)) or np.linalg.norm(c - w.box['center']) > 0.03:
        return
    v0 = np.asarray(w.box['v'], float)[:2]
    v = np.array([-u[1], u[0]]) * np.sign(u0[0] * v0[1] - u0[1] * v0[0])
    path.d = np.r_[u * e[0] + v * e[1], 0.0]
    path.spot = Rec(**path.spot)
    path.spot['xy'] = c + u * x[0] + v * x[1]
    r.log('track_moved', turned_deg=round(float(np.degrees(np.arctan2(u0[0] * u[1] - u0[1] * u[0], u @ u0))), 1), shifted_mm=np.round((c - w.box['center']) * 1000, 1))


def _refind(r, path, k):
    """The spot k at rest, corrected by what is seen now near where it should be (None: nothing there)."""
    x = path.at(path.s0)
    if path.kind == 'hinge' and abs(path.s0) > np.radians(5) or k.kind not in ('knob', 'bar'):
        return k
    P = r.look(C.VIEW)[1]
    lift = x[2] - k.z
    K = P[(np.linalg.norm(P[:, :2] - x[:2], axis=1) < 0.024) & (P[:, 2] > k.base + lift + 0.5 * (k.top - k.base)) & (P[:, 2] < k.top + lift + 0.006)]
    if len(K) < 30:
        return None
    mid = (np.percentile(K[:, :2], 2, axis=0) + np.percentile(K[:, :2], 98, axis=0)) / 2
    off = mid - x[:2]
    out = Rec(**k)
    if path.kind == 'track':                                            # along the track the part itself is elsewhere; across, the estimate was off
        d = path.d[:2]
        path.s0 += float(off @ d)
        off = off - d * float(off @ d)
    out['xy'] = np.asarray(k.xy, float) + off
    r.log('spot_seen', off_mm=np.round((mid - x[:2]) * 1000, 1), points=len(K))
    return out


def move_along(r, path, hold='auto', wrist='free', enough=0.85, retries=2, look=True):
    """Take the part, move it along `path`, let go, leave safely and fold away. The grasp, the hand's lean on the way and the way out are
    chosen together so that the whole way is within reach; if it is not, the way is shortened, down to `enough` of what was asked.
    hold: 'grip' (between the jaws), 'press' (with the closed fingertips: a lid is pushed shut from above, a knob is pushed from behind), or
      'auto': a lid that has been swung open is pressed shut, everything else gripped, and pressed if it cannot be gripped.
    wrist: 'free': the part may turn between the jaws (a ball, a round knob, a bar across the jaws), so the hand stays nearly upright;
      'with': the hand turns with the part (a flat knob held fast).
    look: see() afterwards.
    Returns (Rec(moved (m or rad, signed), stopped ('distance' | 'resistance'), how ('grip' | 'press'), back (the Path back to where the part
    came from: pass it to move_along to shut it again), part (in the new look, or None), scene (the new look, or None)), None), or
    (None, Why label): 'unreachable', 'grasp_miss', 'perception'."""
    if not isinstance(path, Path):
        raise TypeError(f'move_along: path must come from along_track or about_hinge, got a {type(path).__name__}' +
                        (' (pick_for/slide/move_along return two values: res, why = ...)' if isinstance(path, tuple) else ''))
    if hold not in ('auto', 'grip', 'press'):
        raise ValueError(f"move_along: hold={hold!r}; one of 'auto', 'grip', 'press'")
    if wrist not in ('free', 'with'):
        raise ValueError(f"move_along: wrist={wrist!r}; 'free' or 'with'")
    enough = C._num(enough, 'enough', 0.2, 1.0, 'of the way', '0.8-0.95')
    path = path.moved(0.0)
    if path.feature is not None:                                        # a drawer's knob, a side handle: slide does it
        return _by_slide(r, path, look)
    down = path.kind == 'hinge' and abs(path.axis[2]) < 0.5 and path.s0 * path.amount < 0 and abs(path.s0) > np.radians(20)
    how = ('press' if down else 'grip') if hold == 'auto' else hold
    s0 = path.s0
    if how == 'grip':
        out, why = _by_grip(r, path, wrist, enough, int(retries))
        if out is None and hold == 'auto' and str(why) != 'perception':
            r.log('move_along', note='cannot be gripped: pressed instead', why=str(why))
            path = path.moved(0.0)
            path.s0 = s0
            how = 'press'
    if how == 'press':
        out, why = (_press_down if path.kind == 'hinge' and abs(path.axis[2]) < 0.5 else _push_behind)(r, path)
    if out is None:
        r.log('refusal', what='move_along', label=str(why), detail=getattr(why, 'detail', ''))
        return None, why
    moved, lag = out
    if moved is None:
        _, why = _slipped(r, path, f'{abs(path.amount) * 1000:.0f} mm' if path.kind == 'track' else f'{np.degrees(abs(path.amount)):.0f} deg')
        r.log('refusal', what='move_along', label=str(why), detail=why.detail)
        return None, why
    after = path.moved(moved)
    stopped = 'resistance' if lag > LAG_STOP else 'distance'
    _remember(r, path, after)
    f = 1000.0 if path.kind == 'track' else 180 / np.pi
    r.log('moved_along', kind=path.kind, how=how, asked=round(path.amount * f, 1), moved=round(moved * f, 1), unit='mm' if path.kind == 'track' else 'deg',
          stopped=stopped, lag_mm=round(lag * 1000, 1))
    C.fold(r)
    sc = part = None
    if look:
        sc = see(r, show=False)
        for _ in range(2 if down else 0):                               # shut? if not, once more from where it stands now
            left = _still_open(r, after)
            if left < np.radians(6):
                break
            r.log('still_open', left_deg=round(float(np.degrees(left)), 1))
            after = after.moved(0.0)
            after.s0 = float(np.sign(s0) * left)
            after.amount = -after.s0
            out, why = _press_down(r, after)
            if out is None:
                break
            after = after.moved(out[0])
            moved, stopped = float(after.s0 - s0), 'resistance' if out[1] > LAG_STOP else 'distance'
            _remember(r, path, after)
            C.fold(r)
            sc = see(r, show=False)
        if path.kind == 'track' and _dragged(path, moved, sc):
            why = Why('stuck', f'move_along: the part did not slide: what it sits on came along, by about {abs(moved) * 1000:.0f} mm. It does not slide that way (try the other '
                               'direction), or it was at its stop. Things have moved: start again from a new look')
            r.log('refusal', what='move_along', label=str(why), detail=why.detail)
            return None, why
        x = after.at(after.s0)
        part = sc.get(path.part.id)
        if part is None and path.kind == 'track':
            part = min((p for p in sc.parts if p.kind in ('lid', 'knob', 'block') and np.linalg.norm(p.center - x[:2]) < 0.03), key=lambda p: (p.kind == 'block', np.linalg.norm(p.center - x[:2])), default=None)
        if part is not None:
            after.part = part
    return Rec(moved=float(moved), stopped=stopped, how=how, back=after.back(), part=part, scene=sc, path=after), None


def _dragged(path, moved, sc):
    """Did what the part runs on come along (a wrong direction, or a stop)? True if the end it should have left behind is gone from its place."""
    if path.under is None or abs(moved) < 0.03 or sc is None:
        return False
    d = path.d[:2] * np.sign(moved)
    side = np.array([-d[1], d[0]])
    P0 = path.under[0].P
    P0 = P0[P0[:, 2] > 0.015]
    if len(P0) < 40:
        return False
    a0, b0 = P0[:, :2] @ d, P0[:, :2] @ side
    a, (b1, b2) = np.percentile(a0, 1), np.percentile(b0, [5, 95])
    cells = lambda P, by=0.0: {(int(x // 0.004), int(y // 0.004)) for x, y in zip(P[:, :2] @ d - a - by, P[:, :2] @ side)
                               if -0.004 < x < 0.012 and b1 < y < b2}
    was, P1 = cells(P0), sc.P[sc.P[:, 2] > 0.015]
    if len(was) < 8:
        return False
    # v7.1: at its end stop a lid pulls the box along by a centimetre: that is no dragging. Dragged: its end is nowhere on the first part of the way
    return all(len(was & cells(P1, by)) < 0.35 * len(was) for by in np.arange(0.0, min(0.025, 0.4 * abs(moved)), 0.004))


def _still_open(r, after):
    """How far (rad) a lid that was pressed shut still stands open in the last look: the opening at which it would be as tall as what is seen there."""
    st = C._state(r)
    rest = st.get('rest', {}).get(after.part.id)
    if rest is None:
        return 0.0
    own = rest[rest[:, 2] > after.through[2] - 0.001]
    P = np.vstack([Q for _, Q in st['now'].values()] or [np.zeros((0, 3))])
    d, e3 = after.d[:2], np.array([-after.d[1], after.d[0]])
    lo, hi = ((own[:, :2] @ np.c_[d, e3]).min(0), (own[:, :2] @ np.c_[d, e3]).max(0))
    X = P[:, :2] @ np.c_[d, e3]
    P = P[((X > lo - 0.005) & (X < hi + [0.03, 0.005])).all(1)]
    if len(P) < 30:
        return 0.0
    top, A = np.percentile(P[:, 2], 99), np.radians(np.arange(0, 91, 3))
    T = np.array([np.percentile(after.at(np.sign(after.amount or 1.0) * -a, own)[:, 2], 99) for a in A])
    k = int(np.argmin(np.abs(T[:int(np.argmax(T)) + 1] - top)))
    return float(A[k])


def _remember(r, path, after):
    """Where the part is now, for the ways that follow (the next look replaces it)."""
    st = C._state(r)
    if st is None:
        return
    p = path.part
    if path.kind == 'track':
        if path.under is not None:                                      # v7.1: what a lid slides on is a box
            st.setdefault('boxes', []).append(np.asarray(path.under[0].center, float)[:2].copy())
        by = (after.at(after.s0) - path.at(path.s0))[:2]
        C._moved(r, p, np.asarray(p.center, float)[:2] + by, 0.0, ref=np.r_[np.asarray(p.center, float)[:2], after.spot.base], z=after.spot.base)
        return
    rest = st.setdefault('rest', {}).setdefault(p.id, p.P)              # the part's points at rest
    if p.kind == 'lid' and p.open is None and p.box is not None:        # v7.1: ... and what it looked like, for every look while it is open
        st.setdefault('shut', {}).setdefault(p.id, p)
    own = rest[rest[:, 2] > after.through[2] - 0.001] if abs(after.axis[2]) < 0.5 else rest
    from dataclasses import replace
    Q = after.at(after.s0, own)
    st.setdefault('now', {})[p.id] = (replace(p, open=float(after.s0)) if abs(after.s0) > 0.1 else p, Q)
    st['tops'] = [t for t in st.get('tops', []) if t[0] != p.id] + [(p.id, Q[:, :2].mean(0), float(Q[:, 2].max()))]


def _by_slide(r, path, look):
    n = np.asarray(path.feature['normal'], float)
    res, why = C.slide(r, path.part, path.feature, float(path.amount * np.sign(path.d[:2] @ n)), look=look)
    if res is None:
        return None, why
    moved = float(res.moved * np.sign(path.d[:2] @ n))
    after = path.moved(moved)
    after.feature = res.feature
    b = Path('track', path.part if res.part is None else res.part, _spot(None, res.feature), -moved, path.d, stop=True, feature=res.feature)
    return Rec(moved=moved, stopped=res.stopped, how='grip', back=b, part=res.part, scene=res.scene, path=after), None


def _by_grip(r, path, wrist, enough, retries):
    past = (PAST_TRACK if path.kind == 'track' else PAST_HINGE) * np.sign(path.amount) if path.stop else 0.0
    box = dict(k=path.spot, way=None)

    def find(attempt):
        if path.s0 and not attempt:
            _with_base(r, path)
            box['k'] = path.spot
        k = _refind(r, path, box['k']) if attempt or path.s0 else box['k']
        if k is None:
            return 'perception'
        box['k'] = path.spot = k
        full = (-path.s0 if path.stop else path.amount) + past
        tree = _others(r, path)
        best = None
        fr = [1.0] if path.stop else np.linspace(1.0, enough, 5)
        for again in (True, False) if path.kind == 'track' and not path.stop else (False,):
            for f in fr:
                plan = _grip_plan(r, path, k, full * f, wrist, attempt, again, tree)
                if best is None or plan.ok or not best.ok and plan.reason == 'not_again':
                    best = plan
                if plan.ok:
                    break
            if best.ok:
                break
        if not best.ok:
            best.reason = 'check_failed' if best.reason == 'not_again' else best.reason
            box['detail'] = _too_far(r, path, k, full, wrist, tree, best)
        else:
            box['way'], box['share'] = best.info['way'], f
            box['from'] = path.at(path.s0)[:2].copy()
            C._via_above(r, best, path.part, own_top=True)
            r.move_joints(best.q_pre, 1.4, jaw=r.jaw(best.gap_open))
            box['effort'] = r.servo_effort()                            # what the servos need here in free air (for the letting go)
        r.log('path_plan', attempt=attempt, ok=best.ok, reason=best.reason, share=round(float(f), 2), az_deg=round(float(np.degrees(best.az)), 1),
              tilt_deg=best.info.get('tilt_deg'), near_mm=best.info.get('near_mm'))
        return best

    C._usual_grip(r)
    held, why = pick(r, find, retries=retries, tag='path_grasp', lift=0.0, track_max=None)
    if held is None:
        d = box.get('detail') if why == 'unreachable' else 'nothing seen where the part should be' if why == 'perception' else \
            f'the jaws closed on nothing or slipped off in {retries + 1} attempts'
        return None, Why(why, f'move_along: {d}')
    way = box['way']
    length = abs(way.amount) * (1.0 if path.kind == 'track' else max(0.02, float(np.linalg.norm(np.cross(path.axis, path.at(path.s0) - path.through)))))
    way.follow(r, max(1.0, 1.9 * length / V_PATH) if path.kind == 'hinge' else max(0.8, length / V_PATH))
    r.hold(0.2)
    tcp, R = way.hand(1.0)
    off = r.tcp_measured() - tcp
    lag = float(np.linalg.norm(off))
    if path.kind == 'track':
        moved = way.amount + float(off @ path.d)
    else:                                                               # the turn that brings the spot nearest to where the hand is
        S = path.s0 + way.amount * np.linspace(0, 1.05, 106)
        x = path.at(path.s0 + way.amount) + off
        moved = float(S[int(np.argmin([np.linalg.norm(path.at(s) - x) for s in S]))] - path.s0)
        moved = way.amount if lag < LAG_STOP else moved
    lost = held.grasp.gap - r.gap() > LOST
    if lost and C._state(r) is not None:
        C._state(r).setdefault('slips', []).append((box['from'], float(way.az)))
    r.log('path_done', lag_mm=np.round(off * 1000, 1), gap_mm=round(r.gap() * 1000, 1), **({'lost': True} if lost else {}))
    # off: a part on a track or a hinge gives way in one direction only: in the others the servos' integral term winds up against it, and the hand
    # jumps 3-4 mm when the jaw opens (it took a light lid along by up to 8 mm). So: stop pushing, let the squeeze out slowly, then only the moving
    # jaw opens, the fixed finger steps off the part, and up
    step_off = 0.008 if path.kind == 'track' else 0.006
    c = np.r_[R[:2, 0], 0.0]
    r.relax(R, effort=box.get('effort'))
    r.open(r.gap() + 0.001, EASE_S)
    rise = np.r_[0.0, 0.0, 0.005]
    C._open_rising(r, R, held.plan.gap_open, rise[2])                   # the opening jaw's tip dips: not onto the lid under the knob
    r.hold(0.1)
    r.move_line(tcp - c * step_off + rise, R, 0.35)
    r.move_line(tcp - c * step_off + [0, 0, way.up()], R, 0.8 if way.up() > 0.03 else 0.5, w_rot=0.08)
    if path.kind == 'hinge' and abs(path.axis[2]) < 0.5:                # and back to where it came from, away from the part that leans there
        r.open(0.02)
        x0 = way.hand(0.0)[0]
        r.move_line(np.r_[x0[:2] - path.d[:2] * 0.01, tcp[2] + LEAVE_UP], topdown_R(way.az), 0.8, w_rot=0.08)
    return (None if lost else moved, lag), None


def _slipped(r, path, asked):
    """The part slipped out of the jaws on the way: look where it is, and say so."""
    C.fold(r)
    sc = see(r, show=False)
    p, now = sc.get(path.part.id), 'it is not recognised in the look afterwards'
    if path.kind == 'track' and p is not None:
        now = f'it is seen {float((np.asarray(p.center, float)[:2] - np.asarray(path.part.center, float)[:2]) @ path.d[:2]) * 1000:.0f} mm on now'
    elif path.kind == 'hinge' and abs(path.axis[2]) < 0.5 and p is not None:
        now = f'it is seen open by about {np.degrees(p.open):.0f} deg now' if (p.open or 0.0) > 0.2 else 'how far it stands open now is not clear from the look'
    return None, Why('dropped', f'move_along: the part slipped out of the jaws on the way ({asked} asked); {now}. Does it come to a stop before that? Ask for less, '
                                'and start again from a new look')


def _too_far(r, path, k, full, wrist, tree, best):
    """In words, how much of the way is within reach."""
    unit = (lambda x: f'{abs(x) * 1000:.0f} mm') if path.kind == 'track' else (lambda x: f'{np.degrees(abs(x)):.0f} deg')
    if best.reason == 'too_wide':
        return f'the part is {k.width * 1000:.0f} mm wide where the jaws take it: too wide'
    for f in (0.8, 0.65, 0.5, 0.35, 0.2):
        if _grip_plan(r, path, k, full * f, wrist, 0, False, tree).ok:
            return f'no grasp reaches the whole way of {unit(full)}; the first {unit(full * f)} would do (a shorter path, or hold=\'press\')'
    return (f'no grasp of the part at {C._fmt(path.at(path.s0))} reaches even the first {unit(full * 0.2)} of the way: is the path right '
            f'({path!r})?')


# ---------------------------------------------------------------------- with closed fingers
def _press_down(r, path):
    """Push a lid that stands open shut: the closed fingertips come down behind its free edge and follow it down."""
    h, d, e3 = path.through, np.r_[path.d[:2], 0.0], np.array([-path.d[1], path.d[0], 0.0])
    x = path.at(0.0)
    L = min(float((h - x) @ d) + 0.002, path.depth - 0.006) if path.spot.kind in ('knob', 'bar') else path.depth - 0.010
    mid = h + e3 * float((x - h) @ e3)                                  # on the hinge, level with the knob
    now = abs(path.s0)
    start = min(now + np.radians(14), np.radians(120))
    side_ = 0.0 if path.spot.kind not in ('knob', 'bar') else path.spot.width / 2 + 0.018
    room = max(path.half - FINGER_SIDE + 0.004, side_)
    t = C.LID_T

    def press(th, side, az, lean):
        """The hand whose fingertip edge touches the lid's top face near its free edge, the lid open by th."""
        lean = lean * np.clip(th / start, 0, 1)
        e, n = -d * np.cos(th) + np.r_[0, 0, np.sin(th)], d * np.sin(th) + np.r_[0, 0, np.cos(th)]
        touch = mid + e * L + n * t + e3 * side
        down, front = d * np.sin(lean) - np.r_[0, 0, np.cos(lean)], -d * np.cos(lean) - np.r_[0, 0, np.sin(lean)]
        return touch - down * PAD_HALF_H - front * FINGER_HALF, rot(e3, -lean) @ topdown_R(az)

    def way(side, az, lean):
        """From above, before the lid, across above its edge, down behind it."""
        p, R = press(start, side, az, lean)
        z = h[2] + path.depth * np.sin(min(now, np.pi / 2)) + 0.014 + PAD_HALF_H
        before = mid - d * path.depth * (0.55 + max(0.0, np.cos(now)) * 0.25) + e3 * side
        return [(np.r_[before[:2], z], R), (np.r_[p[:2], z], R), (p, R)]

    def misses(o):
        q, worst = r.seed(way(*o)[0][0]), 0.0
        for p, R in way(*o) + [press(x_, *o) for x_ in now * np.linspace(1, 0, 6)]:
            q, ep, er = r.ik(p, R, q)
            worst = max(worst, ep + 0.03 * max(er - 0.05, 0))
        return worst

    a = float(np.arctan2(e3[1], e3[0]))
    a0 = float(np.arctan2(*r.tcp()[[1, 0]]))
    # beside a knob: with the fixed finger towards it, or JAW_BACK further off: the moving jaw's back is broad, and hooked under the knob on the way up
    sides = [(0.0, a), (0.0, a + np.pi)] if side_ == 0.0 else \
        [(g * (side_ + e), a + (0.0 if (g > 0) == good else np.pi)) for good in (True, False) for e in ((0.0, 0.005) if good else (JAW_BACK, JAW_BACK + 0.004))
         for g in (1, -1) if side_ + e <= room + 1e-9 or good and e == 0.0]
    opts = [(s, b, c_) for c_ in np.radians([5, 12, 20, 28, 36]) for s, b in sides]
    cost = [misses(o) for o in opts]
    i = int(np.argmin([m + 0.0002 * abs(np.degrees(o[2])) / 5 for m, o in zip(cost, opts)]))
    o, miss = opts[i], cost[i]
    r.log('press_plan', side_mm=round(o[0] * 1000, 1), lean_deg=round(float(np.degrees(o[2]))), miss_mm=round(miss * 1000, 1))
    if miss > 0.012:
        return None, Why('unreachable', f'move_along: the closed fingers cannot follow the lid from {np.degrees(now):.0f} deg down to shut: they miss the way by {miss * 1000:.0f} mm')
    W = way(*o)
    r.open(0.0)
    q0 = r.reach(*W[0], r.seed(W[0][0]), loose=True)[1]
    Q = C._way_past(r, q0, C._obstacles(r, low=C.TALL))
    if Q:
        r.log('way_past', points=len(Q))
        C._run_joints(r, Q)
    r.move_joints(q0, 1.2)
    for (p, R), T in zip(W[1:], (0.8, 0.6)):
        r.move_line(p, R, T)
    end = -PAST_HINGE
    th = lambda u: start + (end - start) * min_jerk(u)
    r.follow(lambda u: press(th(u), *o)[0], lambda u: press(th(u), *o)[1], max(2.0, 2.2 * L * start / V_PATH))
    r.hold(0.3)
    lag = r.tcp_measured() - press(end, *o)[0]
    up = float(max(0.0, lag[2] - 0.004))                                # the hand stays high: the lid is not shut
    left = float(np.arcsin(np.clip(up / max(L, 0.01), 0, 1)))
    p, R = press(end, *o)
    at = r.tcp_measured()
    r.move_line(np.r_[at[:2], p[2]], R, 0.3)                            # stop pushing: the hand would spring back as it comes free
    r.move_line(np.r_[at[:2], p[2] + 0.035], R, 0.6)                    # straight up past the knob, and only then upright
    r.move_line(np.r_[at[:2], p[2] + 0.05], topdown_R(o[1]), 0.5, w_rot=0.08)
    return (float(-path.s0 + np.sign(path.s0) * left), 0.0 if left < np.radians(5) else 0.01), None


def _push_behind(r, path):
    """Push the part along its track with the closed fingertips behind its knob (or its trailing side)."""
    if path.kind != 'track':
        return None, Why('unreachable', "move_along: hold='press' pushes along a track or shuts a lid from above; a door has to be gripped")
    if path.s0:
        _with_base(r, path)
    k = _refind(r, path, path.spot) or path.spot
    path.spot = k
    full = -path.s0 + PAST_TRACK * np.sign(path.amount) if path.stop else path.amount
    way = path.d * np.sign(full)
    x = path.at(path.s0)
    a = float(np.arctan2(way[1], way[0]))
    z = max(k.base + (x[2] - k.z) + PAD_HALF_H + 0.003, x[2])
    thick = k.width / 2 if k.kind in ('knob', 'bar') else abs(float(way[:2] @ path.part.axis)) * path.part.length / 2 + abs(float(way[:2] @ path.part.normal)) * path.part.width / 2
    best = None
    for az, half in ((a + np.pi / 2, FINGER_HALF), (a - np.pi / 2, FINGER_HALF), (a, FINGER_SIDE), (a + np.pi, FINGER_SIDE)):
        for turn in np.radians([0, 20, -20, 40, -40]):
            R = topdown_R(az + turn)
            p0 = np.r_[x[:2], z] - way * (thick + half + 0.010)
            pts = [p0 + [0, 0, 0.045], p0] + [p0 + way * (0.010 + abs(full) * u) for u in np.linspace(0, 1, 6)]
            q, worst = r.seed(p0), 0.0
            for p in pts:
                q, ep, er = r.ik(p, R, q, w_rot=0.08)
                worst = max(worst, ep + 0.01 * max(er - 0.35, 0))
            c = worst + 0.0005 * abs(np.degrees(turn)) / 20
            if best is None or c < best[0]:
                best = (c, worst, R, pts)
    _, worst, R, pts = best
    if worst > 0.004:
        return None, Why('unreachable', f'move_along: the closed fingers cannot follow the push of {abs(full) * 1000:.0f} mm: they miss it by {worst * 1000:.0f} mm')
    r.open(0.0)
    q0 = r.reach(pts[0], R, r.seed(pts[0]), loose=True)[1]
    r.move_joints(q0, 1.2)
    r.move_line(pts[1], R, 0.8, w_rot=0.08)
    r.move_line(pts[-1], R, max(0.8, abs(full) / V_PATH), w_rot=0.08)
    r.hold(0.2)
    off = r.tcp_measured() - pts[-1]
    lag = float(np.linalg.norm(off[:2]))
    moved = full + np.sign(full) * float(off @ way)
    r.move_line(pts[-1] - way * 0.010, R, 0.3, w_rot=0.08)
    r.move_line(pts[-1] - way * 0.010 + [0, 0, LEAVE_UP], R, 0.8, w_rot=0.08)
    return (float(moved), lag), None


# ---------------------------------------------------------------------- standing a long part up on its end
GRIPS_UP = (0.65, 0.73, 0.57, 0.5)           # of the thick part's length, from the foot: where the jaws hold it
TILTS_UP = np.radians([90, 87, 84, 81, 78, 75])   # let go with a small lean, a flat foot rocks it upright
LAND_UP = 0.0015                             # m above the base when let go


class _StandUp:
    """The hand's way from the start of the turn (the part level, in the air) to the part upright over its place, then straight down."""

    def __init__(self, goal, theta, local, side, far=0.19, high=0.082):
        self.theta, self.side = theta, side
        self.end, self.R_end, self.psi = tilt_pose(goal, theta, local, side)
        self.out = np.r_[np.cos(self.psi), np.sin(self.psi), 0.0]
        self.over = self.end + [0, 0, 0.030]
        self.start = np.r_[radial(self.end)[:2] * far, high]

    def at(self, u):
        w = min_jerk(u)
        p, R, _ = tilt_pose(self.start + (self.over - self.start) * w, self.theta * w, np.zeros(3), self.side)
        return p, R

    def misses(self, r, q):
        worst = 0.0
        for p, R in [self.at(u) for u in np.linspace(0, 1, 7)] + [(self.end, self.R_end)]:
            q, ep, er = r.ik(p, R, q)
            worst = max(worst, ep + 0.03 * max(er - 0.05, 0))
            if worst > 0.03:
                break
        return worst


@dataclass
class UprightPlace:
    """A long part stood up on its end (made by place_upright)."""
    xy: np.ndarray
    z: float
    foot: str
    name: str = 'upright'
    grab: dict = field(default_factory=lambda: dict(lift=0.03, track_max=None, set_down=0.002))
    base: Optional[object] = None

    def _ends(self, p):
        k = p.rod
        a, u, reach_ = np.asarray(k['a'], float), np.asarray(k['u'], float), float(k['body'])
        if self.foot == 'narrow':
            a, u, reach_ = np.asarray(k['b'], float), -u, float(k['length'])
        return a, u, reach_

    def plan(self, r, p, attempt):
        if p.rod is None:
            raise ValueError(f'place_upright: this {p.kind} is not a round part lying on its side now (part.rod is None): look again with see(r)')
        k = p.rod
        foot, u, body = self._ends(p)
        rad = float(k['radius'])
        goal = np.r_[self.xy, self.z + LAND_UP]
        yaw = float(np.arctan2(u[1], u[0]))
        others = C._now(r, p)
        best = None
        for g in GRIPS_UP:
            for side in ((1, -1) if attempt % 2 == 0 else (-1, 1)):
                def stands(plan, side=side):
                    for i, th in enumerate(TILTS_UP):
                        for far in (0.19, 0.17, 0.21):
                            up = _StandUp(goal, th, plan.ref_local, side, far)
                            m = up.misses(r, plan.q_pre)
                            if m < 0.004:
                                return True, 0.3 * i, dict(side=side, theta=float(th), far=far, miss_mm=round(m * 1000, 1))
                    return False, 0.0, dict(side=side)
                xy = foot + u * g * body
                plan = plan_grasp(r, xy, 2 * rad, 2 * rad, ref=np.r_[foot, rad], az=yaw + side * np.pi / 2, check=stands, clear=0.009, open_extra=0.018)
                if plan.ok:
                    hit = C._finger_hit(plan.az, plan.at, 0.0, plan.gap_open, others)
                    plan.cost += 300 * max(0.0, hit - 0.001)
                    plan.info['hit_mm'] = round(hit * 1000, 1)
                if best is None or plan.cost < best.cost:
                    best = plan
            if best.ok and best.cost < 2.5:
                break
        best.info.setdefault('turn', 0.0)
        best.info.update(goal=goal, target=self.xy, rad=rad, height=2 * rad)
        r.log('pick_for', attempt=attempt, kind=p.kind, ok=best.ok, reason=best.reason, place=self.name, theta_deg=None if 'theta' not in best.info else
              round(float(np.degrees(best.info['theta']))), hit_mm=best.info.get('hit_mm'), miss_mm=best.info.get('miss_mm'))
        if best.ok:
            C._via_above(r, best, p)
        return best

    def insert(self, r, held):
        i = held.plan.info
        way = _StandUp(i['goal'], i['theta'], held.ref_local, i['side'], i['far'])
        # up, then round to the start of the turn, the part's top end swinging round to point away from the base
        p0, az0 = r.tcp(), held.plan.az
        p1, R1 = way.at(0.0)
        az1 = az0 + float(wrap(np.arctan2(R1[1, 0], R1[0, 0]) - az0))
        r.move_line(np.r_[p0[:2], p1[2]], topdown_R(az0), max(0.8, (p1[2] - p0[2]) / 0.08), w_rot=0.08)
        a0, a1 = float(np.arctan2(p0[1], p0[0])), float(np.arctan2(p1[1], p1[0]))
        r0, r1 = float(np.linalg.norm(p0[:2])), float(np.linalg.norm(p1[:2]))

        def across_(u):
            w = min_jerk(u)
            a, d = a0 + (a1 - a0) * w, r0 + (r1 - r0) * w
            return np.r_[d * np.cos(a), d * np.sin(a), p1[2]]
        r.follow(across_, lambda u: topdown_R(az0 + (az1 - az0) * min_jerk(u)), max(1.0, abs(az1 - az0) / 1.2, abs(a1 - a0) / 0.6), w_rot=0.08)
        _, worst = r.follow(lambda u: way.at(u)[0], lambda u: way.at(u)[1], 2.5)
        if not C._holding(r, held):
            return 'dropped'
        r.hold(0.2)
        r.move_line(way.end, way.R_end, 1.6)
        r.hold(0.4)
        r.log('put', place=self.name, worst_ik_mm=round(worst * 1000, 1), lag_mm=round(r.tracking_error() * 1000, 1), lean_deg=round(90 - float(np.degrees(way.theta)), 1))
        c = way.R_end[:, 0]                                             # from the fixed finger to the moving jaw
        r.open(2 * i['rad'] + 0.016, 0.6)
        r.hold(0.3)
        r.move_line(way.end - c * 0.006, way.R_end, 0.5)
        back = way.end - c * 0.006 - way.out * 0.065
        r.move_line(back, way.R_end, 1.2)
        q, R = tilt_pose(np.r_[radial(back)[:2] * 0.17, 0.11], way.theta * 0.4, np.zeros(3), way.side)[:2]
        r.move_line(q, R, 1.2, w_rot=0.08)
        C._moved(r, held.plan.info.get('part'), self.xy)
        r.home()
        return None


def place_upright(base, part, foot='wide'):
    """A Place that stands a long round part lying on its side (part.rod: a bottle, a candle, a can) up on its end, on top of `base` (a Part: a
    coaster, a plate, a block; or a point (x, y) on the table, (x, y, z) at a height). Use it as any place: held, why = pick_for(r, part, place);
    why = put(r, held, place). The grasp is chosen so that the part can be turned upright on the way and the hand get out sideways.
    foot: which end stands: 'wide' (a bottle's foot; its neck up) or 'narrow'."""
    C._part(part, 'part')
    if foot not in ('wide', 'narrow'):
        raise ValueError(f"place_upright: foot={foot!r}; 'wide' or 'narrow'")
    if part.rod is None:
        raise ValueError(f'place_upright: this {part.kind} was not seen as a round part lying on its side (part.rod is None)')
    if isinstance(base, C.Part):
        xy = np.asarray(base.disc['center'] if base.disc is not None else base.center, float)[:2]
        z = float(base.top)
    elif isinstance(base, C.Place):
        xy, z, base = np.asarray(base.xy, float)[:2], float(base.z), None
    else:
        q = np.asarray(base, float).ravel()
        if q.size not in (2, 3):
            raise ValueError('place_upright: base = a Part, or a point (x, y) or (x, y, z)')
        xy, z, base = q[:2], float(q[2]) if q.size == 3 else 0.0, None
    return UprightPlace(xy, z, foot, base=base)
