"""The arm's controller for the rough cart AND harsh light. As arm2.py, plus:
  a laser ring    sees the groove all around the tip, 125 times a second, through a colour filter (laser.py); it cannot see farther than 12 mm
  trust           every reading is checked before it counts. Camera: white, spark-ridden or implausible parts and pictures are left out. Laser: turns with too few readings, single wild ones. Where both
                  have looked at the same spot of metal they are weighed together; where only one could see, that one counts
  pause           after a knock, when the tip is off its line, or when no sensor has seen the seam for half a second: lift the iron, wait until it is calm, go back to before the spot, touch down, solder it again
Five senses, all the arm's own: camera, laser ring, motion sensor, spring of the iron, joint angles. The cart still sends nothing and does not wait, so the arm makes up for lost time by itself."""
from collections import deque

import cv2
import numpy as np

from arm import C2, LX, LY, OX, OY, PUSH, Eye, rot
from arm2 import G0, ArmController2, gains
from laser import GROOVE, N, RISE, SEEN, aim


class Eye3(Eye):
    def __init__(self, own):
        super().__init__(own)
        self.las, self.lasn = np.zeros(self.n2, np.float32), np.zeros(self.n2, np.float32)      # what the ring has seen of the metal: groove or not, how often
        self.usable, self.level, self.refused, self.t, self.t_ok, self.n_ok, self.odd = 0.0, None, 0, 0.0, 0.0, 0, []
        self.check = lambda d: True
        self.camoff = np.zeros(2)                                                                # camera beside the laser, in B

    def look(self, rgb, depth, q, pose):
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        hot = (rgb.min(-1) >= 245) | ((rgb.max(-1) >= 235) & (cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (19, 19))) > 60))      # white, or a small, very bright streak: glare, flash, spark (bright metal in a sharp corner of the seam is none)
        bad = cv2.dilate(hot.astype(np.uint8), np.ones((19, 19), np.uint8)) > 0
        ok = self.own.free & ~bad
        self.usable = float(ok.sum() / self.own.free.sum())
        level = float(np.median(g[ok])) if self.usable > .05 else 255.0
        plane = None if self.plane is None else self.plane.copy()
        if self.usable < .30 or level > 235 or level < 12:                                       # blind: this picture is not used at all
            self.refused += 1
            return pose, None
        self.level = level if self.level is None else self.level
        gain = np.clip(self.level / level, .2, 6)                                                # same brightness as the pictures before
        self.level += .1 * (level * gain - self.level) if .5 < gain < 2 else 0
        o = np.r_[rot(pose[2]) @ self.camoff, 0]
        self.bad, self.pose0 = bad, np.array(pose) + o
        out = super().look(np.clip(rgb * gain, 0, 255).astype(np.uint8), depth, q, self.pose0)
        out = out[0] - o, out[1]
        self.bad = None
        if out[1] is None and self.taken is False:
            self.plane = plane
        return out

    def accept(self, pose, fit):
        """Is the place found from this picture plausible?"""
        d = pose - self.pose0
        young = max(0.0, 1 - self.n_ok / 25)                                                     # at first, and after some time without a picture, the arm knows its place less well
        lim = .0025 + .008 * young + .015 * max(0.0, self.t - self.t_ok - .2)
        self.taken = fit is None or bool(np.abs(d[:2]).max() < lim and abs(d[2]) < 4 * lim and self.check(d))
        if not self.taken:
            self.odd.append(d)
            if len(self.odd) >= 4 and np.linalg.norm(np.std(self.odd[-4:], axis=0)[:2]) < .0006:      # four pictures in a row say the same: then the arm is wrong, not the pictures
                self.taken = True
            else:
                self.refused += 1
        if self.taken:
            self.odd = []
            if fit is not None:
                self.t_ok = self.t
                self.n_ok += 1
        return self.taken

    def ring(self, X, groove):
        """Enter one turn of the ring: points on the metal (in M), groove or not."""
        i, j = ((X[:, 1] - OY) / C2).astype(int), ((X[:, 0] - OX) / C2).astype(int)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                ii, jj = np.clip(i + a, 0, self.n2[0] - 1), np.clip(j + b, 0, self.n2[1] - 1)
                self.las[ii, jj] += .4 * (groove - self.las[ii, jj])
                self.lasn[ii, jj] = np.minimum(self.lasn[ii, jj] + 1, 8)

    def at(self, P):
        e, n = super().at(P)
        P = np.atleast_2d(P)
        i, j = np.clip(((P[:, 1] - OY) / C2).astype(int), 0, self.n2[0] - 1), np.clip(((P[:, 0] - OX) / C2).astype(int), 0, self.n2[1] - 1)
        l, k = self.las[i, j], self.lasn[i, j]
        return np.where(k < 3, e, np.where(n < 2, l, .4 * e + .6 * l)), np.maximum(n, np.where(k >= 3, k, 0))


class ArmController3(ArmController2):
    EYE = Eye3
    JOLT, OFF, BLIND = 1.6, .0010, .5                                # when to pause: m/s2 of the foot, m off the line, s without any sight of the seam
    CALM, QUIET, REST = .5, .0005, .20                               # when to go on: m/s2, m, s
    BACK, HOVER = .006, .007                                          # m: how far before the spot to start again, how high the iron waits
    MID, SPAN = .13, .35                                              # m: where the arm likes to work; behind it a little faster, ahead of it a little slower
    PAUSE = True

    def __init__(self, v_tip=0.020):
        super().__init__(v_tip)
        self.v0 = v_tip
        self.turn, self.q_ring = None, None
        self.Kh, self.Ks, self.Kp = gains(3, .008, [.80, .88, .95]), gains(2, .008, [.90, .97]), gains(3, .008, [.90, .94, .97])
        self.t_laser, self.t_cross, self.share = -9.0, -9.0, 0.0       # last good turn of the ring; last time it crossed the known seam; share of readings that came back
        self.off, self.tipB, self.shake, self.rest = 0.0, np.zeros(3), 0.0, 0.0
        self.way, self.wayB = deque(maxlen=60), 0.0
        self.why, self.pauses, self.h_work, self.big = '', [], None, 0
        self.n_vec, self.k, self.careful = None, 0, -1.0
        self.eye.check = self._agrees
        self.imu_ok = False
        self.load, self.bridged = 0.0, 0
        self.trim = np.zeros(2)                                        # tip beside its commanded place, in B: the arm gives a little when it presses

    def rings(self, turn, q):
        """One turn of the laser ring (distances, nan: none) and the joint angles of that moment."""
        self.turn, self.q_ring = turn, q

    def _aim(self, y, P):
        x = super()._aim(y, P)
        self.load += (np.clip(self.push / PUSH, 0, 1) - self.load) / 12       # an iron in the air bends nothing
        x[:2] += self.trim * self.load
        return x

    def _trace(self):
        super()._trace()
        if self.end or self.state != 'solder' or len(self.path) < 4:
            return
        P = np.array(self.path)
        if np.linalg.norm(np.diff(P, axis=0), axis=1).sum() - self.s > .010:
            return
        # the plan ends right ahead of the tip and nobody has seen how it goes on (a spot always hidden or dazzled): look where the seam comes out on the far side, and bridge
        d0 = np.arctan2(*(P[-1] - P[-4])[::-1])
        a = d0 + np.radians(np.arange(-70, 71, 4))
        for r in np.arange(.006, .0261, .002):
            e, n = self.eye.at(P[-1] + r * np.c_[np.cos(a), np.sin(a)])
            e = np.where(n >= 2, e, 0) - .10 * np.abs(a - d0)
            k = int(np.argmax(e))
            if e[k] > .45:
                self.path += [P[-1] + x * np.array([np.cos(a[k]), np.sin(a[k])]) for x in np.arange(.003, r + .001, .003)]
                self.bridged += 1
                return super()._trace()

    def _agrees(self, d):
        """Camera against laser: across the seam a picture may not contradict a laser that has just seen it."""
        if self.n_vec is None or self.t - self.t_cross > .1:
            return True
        e = float(d[:2] @ self.n_vec)
        if abs(e) > .0012:
            return False
        # what always stays between the two is the camera's own small error (calibration): learnt while working
        self.eye.camoff = np.clip(self.eye.camoff + .08 * e * (rot(self.pose[2]).T @ self.n_vec), -.001, .001)
        return True

    def _shift(self, u):
        """Correct the belief of the place, now and in the memory that late pictures are compared with."""
        self.pose = self.pose + u
        self.jump = self.jump - u
        self.old = deque(((t, p + u, l) for t, p, l in self.old), maxlen=40)

    def _predict(self, dt):
        self.imu_ok = self.reading is not None
        if self.reading is None and self.pl is not None:              # motion sensor dead: assume that the cart goes on as before
            g = np.array([-G0 * self.pl[1], -G0 * self.pl[2], G0])
            self.reading = np.r_[g + self.oa * [0, 0, 1], .97 * self.w + self.ow]
            self.oa[:2] = 0
            self.vz *= .97
        super()._predict(dt)
        self.eye.t = self.t
        if not self.imu_ok:
            self.reading = None
        self.k += 1
        if self.pl is not None and self.turn is not None:
            self._laser(self.turn, self.q_ring)
        self.turn = None
        if self.pl is not None and hasattr(self, 'ah'):
            a = float(np.linalg.norm(self.ah)) if self.imu_ok else 0.0
            self.shake = max(a, self.shake * np.exp(-dt / .08))
        if self.k % 12 == 0 and self.path and self.state in ('solder', 'touch', 'hold', 'back'):
            self._trace()

    def _laser(self, r, q):
        phase, r = r
        ok = np.isfinite(r)
        self.share = .9 * self.share + .1 * ok.sum() / (N * SEEN)
        if ok.sum() < 25:
            return
        p, R, _, _ = self.own.fk(q)
        P = p - R[:, 2] * RISE + np.where(ok, r, 0)[:, None] * (aim(phase)[0] @ R.T)
        c, a, b = self.pl
        z = P[:, 2] - (c + a * P[:, 0] + b * P[:, 1])                  # height over the metal as believed
        near = ok & (np.abs(z) < .006)
        if near.sum() < 25:
            return
        flat = near & (np.abs(z - np.median(z[near])) < .0003)
        if flat.sum() < 20:
            return
        A = np.c_[np.ones(flat.sum()), P[flat, :2] - p[:2]]
        e = np.linalg.lstsq(A, z[flat], rcond=None)[0]                  # height and two slopes against the belief, at the tip
        e = np.clip(e, [-.003, -.02, -.02], [.003, .02, .02])
        ks = self.Ks * (.5 if flat.sum() > 45 else .15)
        u = np.array([0, ks[0] * e[1], ks[0] * e[2]])
        u[0] = self.Kh[0] * e[0] - u[1] * p[0] - u[2] * p[1]
        self.pl, self.jpl = self.pl + u, self.jpl - u
        self.old = deque(((t, o, l + u) for t, o, l in self.old), maxlen=40)
        self.vz -= self.Kh[1] * e[0]
        self.oa[2] += self.Kh[2] * e[0]
        self.ow -= ks[1] * np.array([-e[2], e[1], 0])
        self.t_laser = self.t
        z = z - (e[0] + (P[:, :2] - p[:2]) @ e[1:])
        deep = ok & (z < -.5 * GROOVE) & (z > -2.2 * GROOVE)
        X = self.pose[:2] - self.vel[:2] * .008 + P[:, :2] @ rot(self.pose[2]).T                    # the turn is one step old
        use = deep | (ok & (np.abs(z) < .5 * GROOVE))
        # where the ring crosses the groove
        cross, run, gap = [], [], 0
        o = int(np.argmin(deep)) if not deep.all() else 0
        for i in (np.arange(N) + o) % N:
            if deep[i]:
                run.append(i)
                gap = 0
            elif run:
                gap += 1
                if ok[i] or gap > 2:
                    cross.append(run)
                    run = []
        if run:
            cross.append(run)
        cross = [X[i].mean(0) for i in cross if 2 <= len(i) <= 14]
        if len(self.path) > 2 and self.state in ('solder', 'hold', 'back', 'touch') and cross:
            i0 = max(0, int(self.s / .003) - 8)
            L = np.array(self.path[i0:i0 + 26])
            if len(L) > 1:
                D = np.diff(L, axis=0)
                l2 = (D ** 2).sum(1)
                fix = []
                for x in cross:
                    w = ((x - L[:-1]) * D).sum(1) / l2
                    f = L[:-1] + np.clip(w, 0, 1)[:, None] * D
                    g = np.linalg.norm(f - x, axis=1)
                    k = int(np.argmin(g))
                    if g[k] < .0028 and not (k == len(D) - 1 and w[k] > 1) and not (k == 0 and w[k] < 0):
                        n = np.array([-D[k, 1], D[k, 0]]) / np.sqrt(l2[k])
                        fix.append((n, float((f[k] - x) @ n)))
                if fix:
                    self.big = self.big + 1 if max(abs(e) for _, e in fix) > .0012 else 0
                    if self.big == 0 or self.big > 4:                  # a large step must be seen several times
                        for n, e in fix:
                            K = self.Kp / len(fix)
                            self._shift(np.r_[K[0] * e * n, 0])
                            self.vb = self.vb + K[1] * e * n
                            if self.imu_ok:
                                self.oa[:2] -= K[2] * e * (rot(self.pose[2]).T @ n)
                        self.t_cross, self.n_vec = self.t, fix[0][0]
        if use.any():
            self.eye.ring(X[use], deep[use].astype(np.float32))

    # ---- how well it goes
    def _beside(self, x):
        """How far a point is beside the planned line (m)."""
        if len(self.path) < 2:
            return float(np.linalg.norm(x - self.pf[:2]))
        i = max(0, int(self.s / .003) - 6)
        L = np.array(self.path[i:i + 13])
        if len(L) < 2:
            L = np.array(self.path[-2:])
        D = np.diff(L, axis=0)
        w = np.clip(((x - L[:-1]) * D).sum(1) / (D ** 2).sum(1), 0, 1)
        return float(np.linalg.norm(L[:-1] + w[:, None] * D - x, axis=1).min())

    def _corner(self):
        """Slower where the seam turns sharply within the next few millimetres, as one would by hand: 1 straight on, .35 at a square corner."""
        i = int(self.s / .003)
        L = np.array(self.path[max(0, i - 1):i + 4])
        if len(L) < 3:
            return 1.0
        D = np.diff(L, axis=0)
        h = np.unwrap(np.arctan2(D[:, 1], D[:, 0]))
        return float(np.clip(1.15 - np.ptp(h) / np.radians(90) * .8, .35, 1.0))

    # ---- pause and go back
    def sight(self):
        """Seconds since a sensor last saw where the seam is."""
        return self.t - max(self.eye.t_ok + .06, self.t_cross)

    def _pause(self, why):
        s = self.s
        for t, x in self.way:                                           # where the tip was when all was still well
            if t > self.t - .10:
                s = x
                break
        self.wayB = max(0.0, s - self.BACK)
        if self.pauses and abs(self.pauses[-1][2] - self.s) < .02 and self.pauses[-1][5] == len(self.done):
            self.careful = self.s + .012                                  # the same spot again: slower this time
        self.why, self.rest = why, 0.0
        self.pauses.append([self.t, why, self.s, self.wayB, None, len(self.done)])
        self._to('hold')

    def _extra(self, st, age, dt):
        t = self.t
        if self.pf is not None:
            self.tipB = self.own.fk(self.q_now)[0]
            x = self.pose[:2] + rot(self.pose[2]) @ self.tipB[:2]
            self.off = self._beside(x)
            if st in ('solder', 'touch') and self.shake < self.CALM:      # what stays wrong is bending, not shaking: taken out slowly
                e = rot(self.pose[2]).T @ (self.pf[:2] - x)
                self.trim = np.clip(self.trim + 1.2 * dt * np.clip(e, -.001, .001), -.0015, .0015)
        blind = t - self.eye.t_ok > .35
        if st in ('search', 'touch') and blind and (st == 'search' or len(self.path) <= 3):
            self.since += dt                                             # nothing to be seen just now: that does not count as "nothing there"
        if st == 'approach':
            self.careful = -1.0
            self.way.clear()
        if st == 'solder':
            self.v = self.v0 * float(np.clip(1 + (self.MID - self.tipB[0]) / self.SPAN, .85, 1.25)) * self._corner() * (.6 if self.s < self.careful else 1.0)
            if self.off < .0006:
                self.way.append((t, self.s))
            if abs(self.push - PUSH) < .001:
                self.h_work = self.h if self.h_work is None else self.h_work + .02 * (self.h - self.h_work)
            if self.PAUSE and age > .25:
                why = 'knock' if self.shake > self.JOLT else 'off the line' if self.off > self.OFF else 'cannot see' if self.sight() > self.BLIND else ''
                if why:
                    self._pause(why)
                    st, age = 'hold', 0.0
        if st == 'hold':
            goal, _ = self._along(self.wayB)
            far = self._go(goal, np.zeros(2), .10)
            self._height((self.h_work or 0.0) + self.HOVER, .25)
            calm = self.off < self.QUIET and self.shake < self.CALM and self.sight_any() < .15 and far < .0008
            self.rest = self.rest + dt if calm else 0.0
            if self.rest > self.REST:
                self._to('back')
            return True
        if st == 'back':
            goal, _ = self._along(self.wayB)
            self._go(goal, np.zeros(2), .10)
            if self.push < .3 * PUSH and self.h > (self.h_work or 0.0) - .004:
                self._height((self.h_work or 0.0) - .004, .06)
            else:
                self.h += np.clip(self.KH * (self.push - PUSH), -.03, .03) * dt
            if self.shake > self.JOLT:
                self.rest = 0.0
                self._to('hold')
            elif age > .30 and abs(self.push - PUSH) < .0012:
                self.s, self.t_wait = self.wayB, t
                self.pauses[-1][4] = t
                self.way.clear()
                self._to('solder')
            return True
        return False

    def sight_any(self):
        """In a pause the ring may stand over solder already laid and see no groove: then the camera, or for a moment the motion sensor alone, must do."""
        return 0.0 if self.t - self.t_laser < .05 and self.t - max(self.eye.t_ok, self.t_cross) < 1.0 else self.sight()
