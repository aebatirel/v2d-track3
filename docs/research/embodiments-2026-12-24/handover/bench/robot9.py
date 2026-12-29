"""The robot a program of milestone 9 gets: actions2.Robot2 with the arguments people leave out filled in, and a straight line that the arm cannot
follow answered instead of followed into nowhere (milestone 8: 28 cm off, without a word). Same calls, same motion for everything that worked."""
import sys

import numpy as np
from actions2 import topdown_R
from actions2.robot2 import Robot2, duration, orientation, point

LOST = 0.02                  # m: a straight line that strays further than this is not driven
SPEED = 0.10                 # m/s: moves whose duration is not given


def _library(depth=2):
    """Is the caller the library itself? Its own moves were planned and run as they are (some ways out aim past the reach on purpose)."""
    return sys._getframe(depth).f_globals.get('__name__', '').split('.')[0] in ('lib7', 'actions2', 'actions')


class Robot9:
    def __init__(self, r):
        object.__setattr__(self, '_r', r)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, '_r'), name)

    def __setattr__(self, name, value):
        raise AttributeError('the robot API is read-only')

    # -------------------------------------------------------------- arguments
    def _p(self, p, name='p'):
        if hasattr(p, 'hover') and hasattr(p, 'xy'):                  # a Place
            return np.r_[np.asarray(p.xy, float)[:2], float(p.z)]
        if hasattr(p, 'center') and hasattr(p, 'top'):                # a Part
            return np.r_[np.asarray(p.center, float)[:2], float(p.top)]
        if isinstance(p, tuple) and len(p) == 2 and np.shape(p[1]) == (3, 3):      # (position, orientation)
            p = p[0]
        if not isinstance(p, dict) and np.size(p) == 2:                # (x, y): at the height the hand has
            p = np.r_[np.asarray(p, float).ravel(), float(self._r.tcp()[2])]
        return point(p, name)

    def _R(self, R, p=None):
        """The orientation asked for; if none: the one the hand has, or (from the folded arm, which holds it at a slant) pointing down, turned as p allows."""
        if R is not None:
            return orientation(R)
        q0 = self._r.q
        R0 = self._r.fk(q0)[1]
        if p is None or R0[2, 2] > 0.9 or self._r.reach(p, R0, q0)[0]:
            return R0
        a = float(np.arctan2(p[1], p[0]))
        for az in (a + np.pi / 2, a, a - np.pi / 2, a + np.pi, a + np.pi / 4, a - np.pi / 4):
            if self._r.reach(p, topdown_R(az))[0]:
                return topdown_R(az)
        for w in (0.05, 0.01, 0.002):                                  # too high or too far for that: the hand may lean
            q, ep, _ = self._r.ik(p, topdown_R(a + np.pi / 2), self._r.seed(p), w_rot=w)
            if ep < 0.004:
                return self._r.fk(q)[1]
        return topdown_R(a + np.pi / 2)

    def _highest(self, p, R):
        """In words: how high the hand can be over p with this orientation."""
        for z in np.arange(float(p[2]) - 0.005, 0.02, -0.005):
            if self._r.reach(np.r_[p[:2], z], R)[0]:
                return f'; over that spot it reaches z = {z:.3f} at most with this orientation'
        return ''

    def _T(self, T, dist):
        return duration(max(0.6, dist / SPEED) if T is None else T)

    # -------------------------------------------------------------- calls
    def fk(self, q=None):
        from lib7.core import Pose
        return Pose(self._r.fk(self._r.q if q is None else q))

    def reach(self, p, R=None, q0=None, loose=False):
        p = self._p(p)
        return self._r.reach(p, self._R(R, p), q0, loose=loose)

    def _strays(self, p_fn, R_fn, w_rot, n=12):
        q, worst = self._r.q, 0.0
        for u in np.linspace(0, 1, n + 1)[1:]:
            q, ep, _ = self._r.ik(p_fn(u), R_fn(u), q, w_rot=w_rot)
            worst = max(worst, float(ep))
        return worst

    def move_line(self, p, R=None, T=None, jaw_fn=None, w_rot=0.25):
        if _library():
            return self._r.move_line(p, R, T, jaw_fn, w_rot=w_rot)
        p1, p0 = self._p(p), self._r.tcp()
        w_rot = w_rot if R is not None else min(w_rot, 0.05)          # no orientation asked for: the place counts
        R, T = self._R(R, p1), self._T(T, float(np.linalg.norm(p1 - p0)))
        worst = self._strays(lambda u: p0 + u * (p1 - p0), lambda u: R, w_rot)
        if worst > LOST:
            ok, q = self._r.reach(p1, R, None, loose=True)
            if ok:                                                     # the end is within reach, the line to it is not
                self._r.log('move_line', note='the straight line leaves the reach of the arm: it went there by its joints instead', strays_mm=round(worst * 1000))
                self._r.move_joints(q, max(T, 1.0), None if jaw_fn is None else jaw_fn(1.0))
                return True, 0.0
            self._r.log('refusal', what='r.move_line', label='unreachable', detail=f'the hand cannot be at {np.round(p1, 3).tolist()} with that orientation '
                        f'({worst * 1000:.0f} mm off): it stayed where it was{self._highest(p1, R)}')
            return False, worst
        return self._r.move_line(p1, R, T, jaw_fn, w_rot=w_rot)

    def follow(self, p_fn, R_fn=None, T=None, jaw_fn=None, max_pos_err=0.004, w_rot=0.25):
        if _library():
            return self._r.follow(p_fn, R_fn, T, jaw_fn, max_pos_err=max_pos_err, w_rot=w_rot)
        if callable(p_fn):
            Rf = R_fn if callable(R_fn) else (lambda u, R=self._R(R_fn): R)
            pf = lambda u: self._p(p_fn(u), 'p_fn(u)')
            X = np.array([pf(u) for u in np.linspace(0, 1, 13)])
            T = self._T(T, float(np.linalg.norm(np.diff(X, axis=0), axis=1).sum()))
            worst = self._strays(pf, lambda u: orientation(Rf(u), 'R_fn(u)'), w_rot)
            if worst > 1.5 * LOST:
                self._r.log('refusal', what='r.follow', label='unreachable', detail=f'the hand strays {worst * 1000:.0f} mm from this path (out of reach, or '
                            'an orientation the arm cannot hold): it stayed where it was')
                return False, worst
            return self._r.follow(pf, Rf, T, jaw_fn, max_pos_err=max_pos_err, w_rot=w_rot)
        return self._r.follow(p_fn, R_fn, 1.0 if T is None else T, jaw_fn, max_pos_err=max_pos_err, w_rot=w_rot)

    def lift(self, dz, R=None, T=None, w_rot=0.25):
        if _library():
            return self._r.lift(dz, R, 1.0 if T is None else T, w_rot=w_rot)
        return self.move_line(self._r.tcp() + [0, 0, float(dz)], R, T, w_rot=w_rot)

    def let_go(self, held, **kw):
        from lib7.core import let_go
        return let_go(self, held, **kw)


assert issubclass(Robot2, object)
