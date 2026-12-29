"""The arm's controller for the rough cart AND harsh light. As arm2.py, plus:
  a laser ring    sees the groove all around the tip, 125 times a second, through a colour filter (laser.py); it cannot see farther than 12 mm
  trust           every reading is checked before it counts. Camera: white, spark-ridden or implausible parts and pictures are left out. Laser: turns with too few readings, single wild ones. Where both
                  have looked at the same spot of metal they are weighed together; where only one could see, that one counts
  pause           after a knock, when the tip is off its line, or when no sensor has seen the seam for half a second: lift the iron, wait until it is calm, go back to before the spot, touch down, solder it again
  dead reckoning  while the camera is blind a second, calm observer says where the arm is (reckon.py); the lifted iron makes up for a wrong place slowly (_ease), and nothing touches down before the place is known (_extra)
Five senses, all the arm's own: camera, laser ring, motion sensor, spring of the iron, joint angles. The cart still sends nothing and does not wait, so the arm makes up for lost time by itself."""
from collections import deque

import cv2
import numpy as np

from arm import C1, C2, LX, LY, OX, OY, PUSH, UP, Eye, rot
from arm2 import G0, LIMIT, ArmController2, gains
from reckon import Reckoner
from laser import GROOVE, N, RISE, SEEN, aim


class Eye3(Eye):
    LIKE = .62                                                       # from here on two pictures show the same place

    def __init__(self, own):
        super().__init__(own)
        self.las, self.lasn = np.zeros(self.n2, np.float32), np.zeros(self.n2, np.float32)      # what the ring has seen of the metal: groove or not, how often
        self.usable, self.level, self.refused, self.t, self.t_ok, self.n_ok, self.found = 0.0, None, 0, 0.0, 0.0, 0, 0
        self.check = lambda d: True
        self.t_depth = 0.0
        self.camoff = np.zeros(2)                                                                # camera beside the laser, in B
        self.clear, self.pics, self.asked, self.answer = np.zeros(self.n2, np.float32), 0, None, []
        self.hidden = None
        self.patience, self.near0, self.new, self.lost_px = False, None, 0, None
        self.fits, self.taken = deque(maxlen=40), True                                           # how well the last good pictures matched the map (grey levels)
        self.fits2, self.lost = deque(maxlen=20), False                                          # the same of all pictures used

    def look(self, rgb, depth, q, pose):
        self.pics += 1
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        hot = (rgb.min(-1) >= 245) | ((rgb.max(-1) >= 235) & (cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (19, 19))) > 60))      # white, or a small, very bright streak: glare, flash, spark (bright metal in a sharp corner of the seam is none)
        bad = cv2.dilate(hot.astype(np.uint8), np.ones((19, 19), np.uint8)) > 0
        bad |= cv2.morphologyEx(g, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (17, 17))) > 238      # copper too: a glare is not white there
        ok = self.own.free & ~bad
        self.usable = float(ok.sum() / self.own.free.sum())
        level = float(np.median(g[ok])) if self.usable > .05 else 255.0
        plane = None if self.plane is None else self.plane.copy()
        if self.usable < .30 or level > 235 or level < 12:                                       # blind: this picture is not used at all
            self.refused += 1
            return pose, None
        if ((depth < 1.0) & ok)[8::24, 8::24].sum() > 80:
            self.t_depth = self.t                                                                # this picture also tells how high and how level the arm stands over the metal
        self.level = level if self.level is None else self.level
        self.clean = .6 < level / self.level < 1.6 or self.n_ok < 5                              # washed-out pictures would wipe the seam from the map
        self.cap = 1.15 * self.level                                                             # glare adds light: the seam stays as much darker than the metal as before, though not in proportion
        gain = np.clip(self.level / level, .2, 6)                                                # same brightness as the pictures before
        self.level += .1 * (level * gain - self.level) if .5 < gain < 2 else 0
        o = np.r_[rot(pose[2]) @ self.camoff, 0]
        c = np.array(pose[:2]) + rot(pose[2]) @ self.own.fk(q)[2][:2]
        if not (OX + .05 < c[0] < OX + LX - .25 and OY + .02 < c[1] < OY + LY - .02):             # would lie beside the map: cannot be
            self.refused += 1
            return pose, None
        self.bad, self.pose0 = bad, np.array(pose) + o
        im = np.clip(rgb * gain, 0, 255).astype(np.uint8)
        self.tries = [None]
        self.rounds = 12 if self.t - self.t_ok > .25 else 4                                      # matching starts from the believed place; after a blind stretch that is millimetres off, and four rounds stopped short of the right one (by up to 3.4 mm, measured)
        out = super().look(im, depth, q, self.pose0)
        self.rounds = 4
        d = out[0] - self.pose0
        if not self.taken and self.clean and self._near(d) and self.check(d) and self.where(im, q, out[0], ok, .012)[2] > self.LIKE:
            out = out[0], self.fit
            self._take(self.fit)                                                                 # smoke, glare or fresh solder: other grey levels than in the map, but the same place
        if not self.taken and self.fit > 1.6 * self.usual() and self.t - self.t_ok > .25:          # lost its place while it was blind: look around, 6 cm and farther the longer it lasts
            self.plane = plane.copy()
            x, peak, _, second = self.where(im, q, self.pose0, ok, min(.06 + .02 * (self.t - self.t_ok), .15))
            self.lost_px = (self.t, peak, *(1000 * (x - self.pose0[:2])))
            if peak > self.LIKE and second < .87 * peak and self.clean:                          # and no other place looks nearly the same
                self.near0, self.lost, self.rounds = np.r_[x, self.pose0[2]], True, 12
                out = super().look(im, depth, q, self.near0)
                self.near0, self.lost, self.rounds = None, False, 4
            if self.taken:
                self.found += 1
                self.moved = out[0] - self.pose0
            else:
                self.refused += 1
                if self.t - self.t_ok > 5.0 and self.usable > .6 and self.clean:                  # nothing fits for seconds although the picture is good: begin a new map where the arm believes to be
                    for A in (self.grey, self.gn, self.seam, self.sn, self.las, self.lasn):
                        A[:] = 0
                    self.t_ok, self.n_ok, self.new = self.t, 0, self.new + 1
                    self.fits.clear()
        elif not self.taken:
            self.refused += 1
        else:
            self.moved = out[0] - self.pose0
        out = (out[0] if self.taken else self.pose0) - o, out[1]
        self.bad = None
        if not self.taken:
            self.plane = plane
        return out

    def where(self, im, q, pose, ok, far=.06):
        """Lost: the whole picture against the map, every shift up to 6 cm at once (correlation of the parts both have seen). Returns the best place, how alike they are there (1: the same), how alike at the place asked about, and at the best other place."""
        _, _, cp, cR = self.own.fk(q)
        c = np.array(pose[:2]) + rot(pose[2]) @ cp[:2]
        m = int(far / C1)
        ny, nx = 320, 400
        i0, j0 = max(int((c[1] - .16 - OY) / C1), m), max(int((c[0] - .20 - OX) / C1), m)
        Hm = self._to_pixel(pose, cp, cR, C1, i0, j0)
        g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.0)
        a, ma = self._warp(g, Hm, (nx, ny)), self._warp(ok.astype(np.uint8), Hm, (nx, ny), True) > 0
        sl = np.s_[i0 - m:i0 + ny + m, j0 - m:j0 + nx + m]
        b, mb = self.grey[sl], self.gn[sl] >= 1

        def flat(x, k):                                                                          # only the pattern, not the brightness; nothing where nothing was seen
            f = k.astype(np.float32)
            y = np.where(k, x, 0) - cv2.GaussianBlur(np.where(k, x, 0).astype(np.float32), (0, 0), 9) / np.maximum(cv2.GaussianBlur(f, (0, 0), 9), 1e-3)
            k = cv2.erode(k.astype(np.uint8), np.ones((9, 9), np.uint8), borderValue=0)
            return np.clip(y, -40, 40) * k, k.astype(np.float32)
        a, ma = flat(a, ma)
        b, mb = flat(b, mb)
        S = (cv2.getOptimalDFTSize(b.shape[0]), cv2.getOptimalDFTSize(b.shape[1]))
        A, MA, A2 = (np.conj(np.fft.rfft2(x, S)) for x in (a, ma, a * a))
        B, MB, B2 = (np.fft.rfft2(x, S) for x in (b, mb, b * b))
        cut = np.s_[:b.shape[0] - ny + 1, :b.shape[1] - nx + 1]
        ab, aa, bb, n = (np.fft.irfft2(x, S)[cut] for x in (A * B, A2 * MB, MA * B2, MA * MB))
        r = np.where(n > 15000, ab / np.sqrt(np.maximum(aa * bb, 1.0)), 0)
        i, j = np.unravel_index(int(np.argmax(r)), r.shape)
        yy, xx = np.ogrid[:r.shape[0], :r.shape[1]]
        return np.array([pose[0] + (j - m) * C1, pose[1] + (i - m) * C1]), float(r[i, j]), float(r[m, m]), float((r * (np.hypot(yy - i, xx - j) > 12)).max())

    def usual(self):
        return float(np.median(self.fits)) if len(self.fits) >= 20 else 99.0

    def _near(self, d):
        young = max(0.0, 1 - self.n_ok / 25)                                                     # at first the arm knows its place less well
        lim = .0025 + .008 * young + .004 * min(1.0, self.t - self.t_ok)
        return bool(np.abs(d[:2]).max() < lim and abs(d[2]) < 4 * lim)

    def _take(self, fit):
        self.taken, self.t_ok, self.n_ok = True, self.t, self.n_ok + 1
        u2 = float(np.median(self.fits2)) if len(self.fits2) >= 20 else self.usual()
        if fit > 1.5 * u2:
            self.clean = False                                                                   # good enough to tell the place, not to be drawn into the map: a few pictures 3 mm off would spoil it
        self.fits2.append(fit)
        if fit < 2 * self.usual():
            self.fits.append(fit)

    def accept(self, pose, fit):
        """Is the place found from this picture right? What tells is how well the picture then matches the map: a right match leaves the usual rest, a wrong one two to four times as much (measured on panel 3).
        A match in between counts only near the place expected and if the laser agrees. After a blackout the light is another one and there is new solder: then likeness decides instead (0.65-0.94 at the right place, 0.14-0.30 at wrong ones)."""
        self.fit = 0.0 if fit is None else fit
        if fit is None:                                                                          # nothing to compare with yet
            self.taken = self.n_ok < 5
            return self.taken
        d, u = pose - (self.pose0 if self.near0 is None else self.near0), self.usual()
        if self.lost:
            self.taken = bool(np.abs(d[:2]).max() < .0035 and abs(d[2]) < .02)
        else:
            near, ok = self._near(d), self.check(d)
            self.taken = (fit < 1.6 * u and (near or self.n_ok >= 25 and np.abs(d[:2]).max() < .012)) or (fit < 2.2 * u and near and ok)
        if self.taken:
            self._take(fit)
        return self.taken

    def starts(self, done, x_from):
        """As before; what is left over beside an earlier run starts right at the end of that run, so that no gap stays between them."""
        if self.asked == (self.pics, len(done), self.patience):                                   # nothing new to be seen since the last time
            return self.answer
        j = max(int((x_from - OX) / C2), 0)
        w = np.s_[:, j:j + 2400]
        self.clear[w] = self._clear(self.seam[w])
        keep, self.seam = self.seam, self.clear
        S, out = super().starts(done, x_from), []
        self.seam = keep
        # an end that is hidden (glare, or not yet in view) farther back than the first clear one: not to be passed over. The arm looks at it from other sides; what helps against a mirrored lamp is to move the camera
        H = [p for p in sorted(self.half, key=lambda p: p[0]) if x_from + .30 < p[0] and (not S or p[0] < S[0][0] - .015) and all(np.linalg.norm(np.asarray(Q) - p, axis=1).min() > .016 for Q in done if len(Q) > 3)]
        self.hidden = H[0] if H else None
        if S and H and not self.patience:
            S = []
        elif H and self.patience:                                                                # nothing clear for a while: then begin where the seam comes out of the glare or into view
            S = sorted(S + H, key=lambda p: p[0])
        elif not S and self.patience:
            S = sorted(self.half, key=lambda p: p[0])
        for p in S:
            q = [np.asarray(Q)[-1] for Q in done if len(Q) > 3 and np.linalg.norm(np.asarray(Q)[-1] - p) < .016]
            out.append(q[0] if q else p)
        self.asked, self.answer = (self.pics, len(done), self.patience), out
        return out

    def ring(self, X, groove):
        """Enter one turn of the ring: points on the metal (in M), groove or not."""
        i, j = ((X[:, 1] - OY) / C2).astype(int), ((X[:, 0] - OX) / C2).astype(int)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                ii, jj = np.clip(i + a, 0, self.n2[0] - 1), np.clip(j + b, 0, self.n2[1] - 1)
                self.las[ii, jj] += .4 * (groove - self.las[ii, jj])
                self.lasn[ii, jj] = np.minimum(self.lasn[ii, jj] + 1, 8)

    @staticmethod
    def _clear(A):
        """The seam as strong as it is against its surroundings (12 mm): smoke and glare make it fainter, but not less of a line. Plain metal stays below 0.25."""
        return .6 * A / np.maximum(cv2.dilate(A, np.ones((25, 25), np.uint8)), .25)

    def at(self, P):
        """Seam evidence from both senses: the camera's map says where, but a groove counts if either has seen it."""
        P = np.atleast_2d(P)
        u, v = ((P[:, 0] - OX) / C2).astype(np.float32)[None], ((P[:, 1] - OY) / C2).astype(np.float32)[None]
        u0, v0 = int(np.clip(u.min() - 15, 0, self.n2[1] - 40)), int(np.clip(v.min() - 15, 0, self.n2[0] - 40))
        w = np.s_[v0:max(int(v.max()) + 16, v0 + 32), u0:max(int(u.max()) + 16, u0 + 32)]
        e, n = cv2.remap(self._clear(self.seam[w]), u - u0, v - v0, cv2.INTER_LINEAR)[0], cv2.remap(self.sn[w], u - u0, v - v0, cv2.INTER_NEAREST)[0]
        l, k = cv2.remap(self.las[w], u - u0, v - v0, cv2.INTER_LINEAR)[0], cv2.remap(self.lasn[w], u - u0, v - v0, cv2.INTER_NEAREST)[0]
        k = np.where(k >= 3, k, 0)
        e = np.where((k > 0) & (n < 2), .6 * l, np.where((k > 0) & (l > .5), np.maximum(e, .5 * l), e))
        return e, np.maximum(n, k)


class Trust:
    """How unsure the arm is of its place, direction by direction: covariance of place, speed and the motion sensor's error along x and y of the map. Grows while nothing is seen, more when shaken; the laser ring takes it away only
    across the groove, a picture in both directions. Numbers measured on practice panels: the cart's speed varies by 3.7 mm/s about its usual value and keeps half of a deviation for 1 s; without the camera the place
    drifts by 1.2 mm in 0.5 s, 2.4 mm in 1 s."""
    USUAL = .0037 ** 2 * 3.0                                             # m2/s: what the usual speed tells about the speed now

    def __init__(self):
        self.P = np.diag([.0003, .0003, .0015, .0015, .004, .004]) ** 2

    def grow(self, dt, shake, imu):
        F = np.eye(6)
        F[0, 2] = F[1, 3] = F[2, 4] = F[3, 5] = dt
        q = (.003 + .0075 * min(shake, 6.0)) ** 2 + (0 if imu else .012 ** 2)       # measured: the speed from the motion sensor goes wrong by 1.5 mm/s in 0.25 s when all is quiet, by 7 at a shake of 1.3 m/s2, by 15 at 5
        self.P = F @ self.P @ F.T + np.diag([0, 0, q, q, .004 ** 2, .004 ** 2]) * dt

    def learn(self, H, r):
        """Something was measured: H of the state, with variance r. Returns the gains."""
        K = self.P @ H / (H @ self.P @ H + r)
        P = self.P - np.outer(K, H @ self.P)
        self.P = (P + P.T) / 2
        return K

    def along(self, n):
        return float(np.sqrt(n @ self.P[:2, :2] @ n))

    def worst(self):
        return float(np.sqrt(np.linalg.eigvalsh(self.P[:2, :2])[-1]))


class ArmController3(ArmController2):
    EYE = Eye3
    JOLT, OFF, BLIND = 1.6, .0010, (.0011, .0030)                                # when to pause: m/s2 of the foot, m off the line, m unsure of the place across and along the seam
    CALM, QUIET, SURE, REST = .5, .0005, .0006, .20                               # when to go on: m/s2, m, m, s
    BACK, HOVER = .006, .012                                          # m: how far before the spot to start again, how high the iron waits (over the height at which it works; 4 mm of that is the travel of its spring)
    MID, SPAN, SLOW, FAST = .13, .35, .55, 1.30                       # m: where the arm likes to work; behind it faster, ahead of it slower: so it makes up for its pauses without a word to the cart
    LATE = -.25                                                       # m: this far behind, there is no time for pauses any more
    PAUSE = True
    RECKON, BEND, LEVEL, WARY, SQUARE, FOOT, LEASH, HURRY, FOLLOW = True, True, True, True, True, True, .040, .08, .03                 # drift in the air (2026-12-29): see reckon.py, _bend, _laser, _extra, _ease; m; m/s

    def __init__(self, v_tip=0.020):
        super().__init__(v_tip)
        self.v0 = v_tip
        self.turn, self.q_ring = None, None
        self.Kh, self.Ks, self.Kp = gains(3, .008, [.80, .88, .95]), gains(2, .008, [.90, .97]), gains(3, .008, [.90, .94, .97])
        self.know = Trust()
        self.t_laser, self.t_cross, self.share = -9.0, -9.0, 0.0       # last good turn of the ring; last time it crossed the known seam; share of readings that came back
        self.off, self.tipB, self.shake, self.rest = 0.0, np.zeros(3), 0.0, 0.0
        self.way, self.wayB = deque(maxlen=60), 0.0
        self.why, self.pauses, self.h_work, self.big = '', [], None, 0
        self.n_vec, self.k, self.careful = None, 0, -1.0
        self.eye.check = self._agrees
        self.imu_ok = False
        self.load, self.bridged, self.usualv, self.met = 0.0, 0, None, False
        self.taut = False                                              # the leash holds the iron back: no touch-down
        self.vj, self.vjo, self.tie = np.zeros(3), np.zeros(2), None   # how fast corrections are being made up; where the cart's usual speed would have taken the foot since the last picture
        self.backs = 0                                                 # how often the start of this run was moved back
        self.usualpl = None                                            # height and tilt as they usually are
        self.reck, self.seen = None, None                              # dead reckoning for blind stretches; what the last picture alone said
        self.last = None                                               # usual speed and turning error of the last time
        self.trail, self.gyro, self.usualw = deque(maxlen=60), 0.0, None   # where good pictures were taken: time, place, turn, turning measured so far
        self.trim = np.zeros(2)                                        # tip beside its commanded place, in B: the arm gives a little when it presses

    def rings(self, turn, q):
        """One turn of the laser ring (distances, nan: none) and the joint angles of that moment."""
        self.turn, self.q_ring = turn, q

    def _aim(self, y, P):
        x = super()._aim(y, P)
        self.load += (np.clip(self.push / PUSH, 0, 1) - self.load) / 12       # an iron in the air bends nothing
        x[:2] += self.trim * self.load
        return x

    def _see(self):
        n, t, vb, oa, ow, new, p0 = self.eye.found, self.eye.t_ok, self.vb.copy(), self.oa.copy(), self.ow.copy(), self.eye.new, self.pose.copy()
        td = self.eye.t_depth
        super()._see()
        if self.eye.new > new and self.reck is not None:
            self.reck.here(self.pose[:2])                              # a new map begins where the arm believes to be: the place is exact by definition, speed, tilt and offsets are what they were
        if self.reck is not None:
            t0, place, plane = self.seen
            self.reck.picture(t0, place[:2] if self.eye.t_ok > t and self.eye.fit > 0 else None, plane[1:] if self.eye.t_depth > td and plane is not None else None, self.eye.clean, self.eye.fit / self.eye.usual() if self.eye.t_ok > t else 1.0)
        if self.eye.new > new:                                         # a new map: the old plan and the places soldered so far mean nothing in it. Up, and look for an open seam again; what is soldered is bright, not dark
            self.done = [Q[:1] for Q in self.done]
            if self.state in ('approach', 'touch', 'solder', 'hold', 'back'):
                if self.state in ('solder', 'hold', 'back'):
                    self.done.append(np.array(self.path[:1]))
                if self.pauses and self.pauses[-1][4] is None:
                    self.pauses[-1][4] = self.t
                self.pv = np.zeros(2)
                self._to('lift')
        if self.eye.t_ok > t:
            P, r = self.know.P.copy(), .0002 ** 2 if self.eye.clean else .0006 ** 2
            for i in (0, 1):
                self.know.learn(np.eye(6)[i], r)
            K = P[2:4, :2] @ np.linalg.inv(P[:2, :2] + r * np.eye(2))      # after a blackout or a knock the speed is less sure than usual and a picture tells more about it
            late = self.reck is not None and self.t - t > .15
            if self.eye.found == n and not late and self.eye.clean and np.trace(K) / 2 > self.L3[1]:
                self.vb = self.vb + (K - self.L3[1] * np.eye(2)) @ (self.pose - p0)[:2] / self.L3[0]
            if self.eye.clean:
                self.trail.append((self.t, *self.pose, self.gyro))
            else:                                                      # a doubtful picture tells the place, not the speed
                self.vb, self.oa, self.ow = (vb + self.vb) / 2, oa, ow
        if self.eye.found > n or self.eye.t_ok > t and late:            # found again after it was lost, or the first picture after a blind stretch: go there at once, and do not take the jump for a speed. (The usual gains are made for ten pictures a second: after one blind second they changed the speed four times too much, by 17 mm/s.)
            d = self.eye.moved
            self._shift(d - np.array([self.L3[0], self.L3[0], self.L2[0]]) * np.clip(d, -LIMIT[1], LIMIT[1]))
            self.vb, self.oa, self.ow = vb, oa, ow                      # the speed stays as the motion sensor has it: after a knock the foot swings at up to 70 mm/s, and setting it to the usual driving speed here made the belief run away (measured)
            u = P[2:, :2] @ np.linalg.solve(P[:2, :2] + r * np.eye(2), d[:2])       # but the way it has drifted meanwhile tells how wrong the speed was
            if self.reck is None:
                self._mend(np.r_[0, 0, np.clip(u[:2], -.05, .05), np.clip(u[2:], -.01, .01)])
            else:
                self._take()

    def _trace(self):
        """The plan along the seam. The far part is made anew all the time, since the map gets better; whether the seam ends is decided only right before the end, where the laser sees it too."""
        n = len(self.path)
        if n > 8 and self.state == 'solder' and not self.met:
            c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.array(self.path), axis=0), axis=1))]
            k = int(np.searchsorted(c, self.s + .018)) + 1
            if k < n:
                self.path, self.end = self.path[:max(k, 4)], False
        super()._trace()
        self._meets()
        if self.met or self.state != 'solder' or len(self.path) < 4:
            return
        P = np.array(self.path)
        if np.linalg.norm(np.diff(P, axis=0), axis=1).sum() - self.s > .010:
            self.end = False
            return
        # the plan ends right ahead of the tip: does the seam come out again on the far side of a spot that is hidden, dazzled or was read wrong? Then bridge
        d0 = np.arctan2(*(P[-1] - P[-4])[::-1])
        a = d0 + np.radians(np.arange(-70, 71, 4))
        for r in np.arange(.006, .0261, .002):
            X = P[-1] + r * np.c_[np.cos(a), np.sin(a)]
            e, n = self.eye.at(X)
            e = np.where((n >= 2) & (self._laid(X) > .004), e, 0) - .10 * np.abs(a - d0)
            k = int(np.argmax(e))
            if e[k] > .45:
                self.path += [P[-1] + x * np.array([np.cos(a[k]), np.sin(a[k])]) for x in np.arange(.003, r + .001, .003)]
                self.bridged += 1
                self.end = False
                super()._trace()
                self._meets()
                return

    def _behind(self):
        """Touched down: does the open groove also go on behind the tip? Then the seam begins farther back than it looked from above. Returns the points up to there, the farthest first."""
        P, d0, out = np.array(self.path), None, []
        p, d0 = P[0], np.arctan2(*(P[0] - P[min(4, len(P) - 1)])[::-1])
        for _ in range(12):
            a = d0 + np.radians(np.arange(-60, 61, 5))
            X = p + .003 * np.c_[np.cos(a), np.sin(a)]
            e, n = self.eye.at(X)
            e = np.where((n >= 2) & (self._laid(X) > .004), e, 0) - .10 * np.abs(a - d0)
            k = int(np.argmax(e))
            if e[k] < .35:
                break
            p, d0 = X[k], a[k]
            out.append(p)
        return out[::-1]

    def _laid(self, X):
        """How far points are from solder this arm has laid in earlier runs (m)."""
        X, d = np.atleast_2d(X), np.full(len(np.atleast_2d(X)), 9.0)
        for Q in self.done:
            if len(Q) > 3:                                                 # shorter: a place where there was no seam
                d = np.minimum(d, np.linalg.norm(X[:, None] - np.asarray(Q)[None], axis=2).min(1))
        return d

    def _meets(self):
        """The plan runs into solder of an earlier run: 5 mm overlap, then this run is done."""
        if self.met or len(self.path) < 6 or not self.done:
            return
        P = np.array(self.path)
        c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        i = np.nonzero((self._laid(P) < .0025) & (c > .012) & (c > self.s - .001))[0]
        if len(i):
            self.path, self.met, self.end = self.path[:i[0] + 2], True, True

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

    def _mend(self, u):
        """Correct place, speed and the motion sensor's error, as the state of Trust has them."""
        if u[0] or u[1]:
            self._shift(np.r_[u[:2], 0])
        self.vb = self.vb + u[2:4]
        if self.imu_ok:
            self.oa[:2] -= rot(self.pose[2]).T @ u[4:]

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
        j = self.jump.copy()
        if not self.imu_ok or not self.RECKON:
            self.reck = None
        elif self.reck is None and self.pl is not None and self.eye.n_ok > 25 and self.t - self.eye.t_ok < .15:
            self.reck = Reckoner(self.pose[:2], self.vb, self.oa[:2], self.pl[1:], self.ow[:2])
        if self.reck is not None:
            self.reck.step(self.t, dt, self.reading, self.pose[2], self.pl[0], self.shake)
        super()._predict(dt)
        self.eye.t = self.t
        blind = self.t - self.eye.t_ok
        self._ease(j, dt, blind)
        self.know.grow(dt, self.shake, self.imu_ok)
        if self.reading is not None:
            self.gyro += self.reading[5] * dt
        if blind < .15:
            self.usualv = None
        elif self.eye.n_ok > 25:                                       # without the camera the motion sensor would drift away along the seam: its slow part gives way to the cart's usual speed, and to the sensor's usual error in turning
            if self.usualv is None:
                self._usual()
            e = np.clip(self.usualv - self.vb, -.02, .02)
            for i in (0, 1) if self.reck is None else ():
                self._mend(self.know.learn(np.eye(6)[2 + i], self.know.USUAL / dt) * e[i])
            self.ow[2] += (self.usualw - self.ow[2]) * dt / .30
        if self.pl is not None:                                        # height and tilt: known from the laser or the depth picture; without both the arm stands as it usually does, since the cart has its wheels on the floor
            self.usualpl = self.pl.copy() if self.usualpl is None else self.usualpl
            if self.t - self.eye.t_depth < .12:
                self.usualpl = self.usualpl + (self.pl - self.usualpl) * dt / 3.0
            elif self.t - self.t_laser < .12:                          # the laser alone holds the height well, the tilt less: that goes back slowly to the usual one, turning about the tip
                u = (self.usualpl[1:] - self.pl[1:]) * dt / .80
                self.pl = self.pl + np.r_[-u @ self.tipB[:2], u]
            else:
                self.pl = self.pl + (self.usualpl - self.pl) * dt / .40
                self.vz -= self.vz * dt / .15
        if not self.imu_ok:
            self.reading = None
        self.k += 1
        if self.pl is not None and self.turn is not None:
            self._laser(self.turn, self.q_ring)
        self.turn = None
        if self.reck is not None and blind > .15:
            self._take()
        if self.pl is not None and hasattr(self, 'ah'):
            a = float(np.linalg.norm(self.ah)) if self.imu_ok else 0.0
            self.shake = max(a, self.shake * np.exp(-dt / .08))
        if self.k % 12 == 0 and self.path and self.state in ('solder', 'touch', 'hold', 'back'):
            self._trace()

    def _take(self):
        """Blind, or just seeing again: place, speed, tilt and offsets as dead reckoning has them. The turn stays, and the height at the tip."""
        x, u = self.reck.x, self.reck.x[6:8] - self.pl[1:]
        self._shift(np.r_[x[:2] - self.pose[:2], 0])
        self.vb, self.oa[:2], self.ow[:2] = x[2:4].copy(), x[4:6], x[8:10]
        u = np.r_[-u @ self.tipB[:2], u]
        self.pl, self.jpl = self.pl + u, self.jpl - u
        self.old = deque(((t, o, l + u) for t, o, l in self.old), maxlen=40)
        T = np.eye(6)
        T[4:, 4:] = -rot(self.pose[2])                                 # Trust has the offset in the map, the other way round
        self.know.P = T @ self.reck.P[:6, :6] @ T.T

    def _ease(self, j, dt, blind):
        """The iron is in the air and the arm is wrong about its place: there is no hurry. j: corrections not yet passed on to the joints, before this step.
        Found again after a long flash, the arm used to make up for 8 cm within 40 ms and kicked the cart (0.8 m/s at the iron, 16 m/s2 at the foot). Now it goes back at HURRY at most.
        And it follows its belief only LEASH far from where the cart's usual speed would have taken it, whatever makes the belief run away. That usual place follows the belief at FOLLOW at most, and only while the camera sees."""
        self.vj = self.jump / .04
        if self.state in ('start', 'search', 'finished') and self.FOOT:  # nothing on the metal to stay over: the iron goes along with the foot, and a correction of the place does not move it
            if self.p is not None and self.pf is not None:
                for x in (self.p, self.pf, self.P0):
                    x[:2] -= self.jump[:2]
                self.jump, self.vj = np.r_[0, 0, self.jump[2]], np.r_[0, 0, self.vj[2]]
            self.tie, self.taut, self.vjo = None, False, np.zeros(2)
            return
        if not (self.state in ('hold', 'search', 'lift') or self.state == 'approach' and self.h > .010):
            self.tie, self.taut = None, False
            return
        j = j[:2]
        if self.HURRY:
            n = float(np.linalg.norm(j))
            want = j / max(n, 1e-9) * min(n / .04, self.HURRY, np.sqrt(2 * 1.0 * n))
            v = self.vjo + np.clip(want - self.vjo, -1.5 * dt, 1.5 * dt) if n > .001 else j / .04
            self.jump = np.r_[j - v * dt, self.jump[2]]
        if self.LEASH:
            x = self.pose[:2] + self.jump[:2]                          # where the arm acts as if the foot were
            self.tie = x.copy() if self.tie is None else self.tie + self._usually() * dt
            d = x - self.tie
            n = float(np.linalg.norm(d))
            self.taut = n > self.LEASH
            if self.taut:
                self.jump[:2] -= d * (1 - self.LEASH / n)
            if blind < .15 and n > 1e-6:                               # the camera sees: then the cart does go another way than usual, but slowly. A belief that runs is wrong, whatever the pictures say
                self.tie = self.tie + d * min(1.0, self.FOLLOW * dt / n)
        self.vj = np.r_[(j - self.jump[:2]) / dt, self.vj[2]]
        self.vjo = self.vj[:2] if self.HURRY else self.vjo

    def _usually(self):
        """The cart's usual speed, as far as known."""
        v = self.usualv if self.usualv is not None else self.last[0] if self.last is not None else self.vb
        return np.clip(v, -.02, .02)

    def _catch(self):
        return np.r_[self.vj, self.jpl / .04]

    def _usual(self):
        """Speed over the metal and error of the motion sensor in turning, from the last 50 good pictures (5 s, unless there were blackouts): the middle one of all slopes between two of them, so that a knock or a wrong picture does not count."""
        A = np.array([x for x in self.trail if x[0] > self.t - 20.0][-50:]).reshape(-1, 5)
        i, j = np.triu_indices(len(A), 1)
        k = A[j, 0] - A[i, 0] > 1.0 if len(A) else []
        if np.sum(k) < 20:
            self.usualv, self.usualw = (np.clip(self.vb, -.02, .02), self.ow[2]) if self.last is None else self.last
            return
        D = (A[j] - A[i])[k]
        S = D[:, 1:] / D[:, :1]
        self.usualv, self.usualw = np.median(S[:, :2], axis=0), float(np.median(S[:, 3] - S[:, 2]))
        self.last = self.usualv.copy(), self.usualw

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
        # Flat metal only. Solder already laid stands out by 0.4 mm over a good part of the ring; once the belief leans a little towards it, it passes for metal and pulls the plane further over, up to 9 mrad (measured),
        # which the motion sensor then takes for 9 cm/s2. The arm knows where it has soldered: readings along the seam do not count here.
        seam = self._seam_near(self.pose[:2] + P[:, :2] @ rot(self.pose[2]).T)
        plain = near & ~seam if (near & ~seam).sum() >= 15 else near
        if self.LEVEL:                                                  # the metal is the height at which most readings lie: solder, 0.4 mm higher, never covers more than a quarter of the ring. That holds wherever the arm believes the seam to be
            h = np.sort(z[plain])
            k = np.searchsorted(h, h + .0003, side='right') - np.arange(len(h))
            j = int(np.argmax(k))
            flat = plain & (np.abs(z - np.median(h[j:j + k[j]])) < .00022)
        else:
            flat = plain & (np.abs(z - np.median(z[plain])) < .0003)
        if flat.sum() < 15:
            return
        A = np.c_[np.ones(flat.sum()), P[flat, :2] - p[:2]]
        e = np.linalg.lstsq(A, z[flat], rcond=None)[0]                  # height and two slopes against the belief, at the tip
        e = np.clip(e, [-.003, -.02, -.02], [.003, .02, .02])
        if self.reck is not None:
            self.reck.ring(self.pl[1:] + e[1:], flat.sum())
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
            i0 = max(0, self._at(self.s) - 8)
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
                        if self.SQUARE:
                            n = self._square(L, f[k], n)
                        fix.append((n, float((f[k] - x) @ n), self._bend(L, f[k], n) if self.BEND else 0.0))
                if fix:
                    self.big = self.big + 1 if max(abs(e) for _, e, _ in fix) > .0012 else 0
                    if self.big == 0 or self.big > 4:                  # a large step must be seen several times
                        x0 = self.pose[:2].copy()
                        for n, e, b in fix:
                            if self.reck is not None:
                                self.reck.crossing(n, n @ x0 + e, self.reck.LASER ** 2 + b ** 2)
                                if self.t - self.eye.t_ok > .15:
                                    continue
                            u = self.know.learn(np.r_[n, 0, 0, 0, 0], .0008 ** 2 + b ** 2) * e       # 0.8 mm for one of 125 turns a second: their errors go together
                            if self.t - self.eye.t_ok > .15:
                                self._mend(u)
                                continue
                            K = self.Kp / len(fix)
                            self._shift(np.r_[K[0] * e * n, 0])
                            self.vb = self.vb + K[1] * e * n
                            if self.imu_ok:
                                self.oa[:2] -= K[2] * e * (rot(self.pose[2]).T @ n)
                        self.t_cross, self.n_vec = self.t, fix[0][0]
        sure = self.know.worst() < .0010
        if use.any() and sure and self.shake < self.JOLT:                  # drawn only while the arm is sure of its place
            self.eye.ring(X[use], deep[use].astype(np.float32))

    def _bend(self, L, f, n):
        """How wrong (m) it may be to take the plan for a straight line at f, square to n: the ring says how far the arm is ACROSS the seam, and which piece of the seam it sees is known only as well as the place along it. The more unsure
        the arm is along the seam, the more of the plan has to be looked at; where that turns, the crossing says little. Without this a crossing was read as if its direction were exact, and with 5 mm of doubt along the seam every tenth
        of a millimetre across it pushed the belief along it (measured: 34 mm/s in 2 s, the arm followed for 8 cm)."""
        a = self.know.along(np.array([n[1], -n[0]]))
        g = L[np.linalg.norm(L - f, axis=1) < 2 * a + .0015] - f
        return max(float(np.abs(g @ n).max()) if len(g) else 0.0, .02 * a)

    def _square(self, L, f, n):
        """Square to the line the seam follows over a centimetre around f, not to one piece of the plan. The pieces are 3 mm long and point up to 9 degrees off after a corner. A straight seam says nothing about the place along it,
        but 80 crossings a second, each with the same wrong direction, looked like knowledge: they pushed the belief along the seam at 8 mm/s and kept it sure to 1.7 mm (measured: 50 mm wrong after 3.3 s)."""
        g = L - f
        d = np.linalg.norm(g, axis=1)
        g, d = g[(d < .012) & (d > .0015)], d[(d < .012) & (d > .0015)]
        if len(g) < 3:
            return n
        u = g / d[:, None]
        on = np.abs(u[:, :1] * g[None, :, 1] - u[:, 1:] * g[None, :, 0]) < .0006                     # [line from f through point i, point j]: which points lie on it
        h = g[on[int(np.argmax(on.sum(1)))]]
        if len(h) < 3:
            return n
        w, V = np.linalg.eigh(h.T @ h)
        m = V[:, 0]
        return m if m @ n >= 0 else -m

    def _seam_near(self, X, r=.0045):
        """Which points lie on the seam being worked on, soldered or not."""
        if len(self.path) < 3:
            return np.zeros(len(X), bool)
        i = self._at(self.s)
        L = np.array(self.path[max(0, i - 16):i + 14])
        return (np.linalg.norm(X[:, None] - L[None], axis=2).min(1) < r)

    # ---- how well it goes
    def _at(self, s):
        """Number of the plan's point at the length s."""
        P = np.array(self.path)
        return int(np.searchsorted(np.cumsum(np.hypot(*np.diff(P, axis=0).T)), s)) if len(P) > 1 else 0

    def _beside(self, x):
        """How far a point is beside the planned line (m)."""
        if len(self.path) < 2:
            return float(np.linalg.norm(x - self.pf[:2]))
        i = max(0, self._at(self.wayB if self.state in ('hold', 'back') else self.s) - 6)
        L = np.array(self.path[i:i + 13])
        if len(L) < 2:
            L = np.array(self.path[-2:])
        D = np.diff(L, axis=0)
        top = np.ones(len(D))
        if i + 13 >= len(self.path):
            top[-1] = 2.0                                                  # a little past the end of the plan is not beside it
        w = np.clip(((x - L[:-1]) * D).sum(1) / (D ** 2).sum(1), 0, top)
        return float(np.linalg.norm(L[:-1] + w[:, None] * D - x, axis=1).min())

    def _corner(self):
        """Slower where the seam turns sharply within the next few millimetres, as one would by hand: 1 straight on, .35 at a square corner."""
        i = self._at(self.s)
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

    def unsure(self, s):
        """How far the iron may be beside the line at the length s, and along it (one sigma, m): the laser holds the place only across the groove where the ring crosses it, and that says little where the seam turns."""
        i = self._at(s)
        L = np.array(self.path[max(0, i - 1):i + 4])
        if len(L) < 2:
            return self.know.worst(), 0.0
        D = np.diff(L, axis=0)
        D = D / np.linalg.norm(D, axis=1)[:, None]
        return max(self.know.along(np.array([-d[1], d[0]])) for d in D), self.know.along(D[min(1, len(D) - 1)])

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
        self.eye.patience = st == 'search' and age > 4.0
        if st == 'search' and age > .25 and self.eye.hidden is not None and not self.eye.patience:
            k, R = 1.6 * age, rot(self.pose[2])
            b = R.T @ (self.eye.hidden - self.pose[:2]) + np.array([-.10, 0]) + .08 * np.array([np.cos(k), np.sin(k)])      # the camera looks some 10 cm ahead of the tip
            self._go(self.pose[:2] + R @ np.clip(b, self.home - [.22, .12], self.home + [.16, .12]), self.vel[:2])
            self._height(UP + .05)
            S = [p for p in self.eye.starts(self.done, self.pose[0] - .45) if (R.T @ (p - self.pose[:2]))[0] < .33]
            if S:
                self.path, self.s, self.end = [S[0]], 0.0, False
                self._to('approach')
            return True
        if st == 'touch' and age > .6 and self.backs < 3 and len(self.path) > 4:
            B = self._behind()
            self.backs = 3 if len(B) < 2 else self.backs + 1
            if len(B) >= 2:                                              # slide back along it and heat there
                self.path, self.since = B + self.path, self.t
        if st == 'approach':
            self.backs = 0
            self.careful, self.met = -1.0, False
            self.way.clear()
        if self.WARY and st in ('approach', 'touch') and self.eye.n_ok > 25 and self.know.worst() > (.0012 if st == 'approach' else self.BLIND[1]):       # nor does it touch down for a new seam without knowing where it is: wait above it
            if st == 'touch':
                self._to('approach')
            self.since += dt
            self._go(self.path[0], np.zeros(2))
            self._height(self.HOVER, .12)
            return True
        if st == 'solder':
            self.v = self.v0 * float(np.clip(1 + (self.MID - self.tipB[0]) / self.SPAN, self.SLOW, self.FAST)) * self._corner() * (.6 if self.s < self.careful else 1.0)
            if self.off < .0006:
                self.way.append((t, self.s))
            if abs(self.push - PUSH) < .001:
                self.h_work = self.h if self.h_work is None else self.h_work + .02 * (self.h - self.h_work)
            if self.PAUSE and age > .25:
                why = 'knock' if self.shake > self.JOLT else 'off the line' if self.off > self.OFF else 'cannot see' if self._lost(self.s) else ''
                if why and (self.tipB[0] > self.LATE or why == 'cannot see'):
                    self._pause(why)
                    st, age = 'hold', 0.0
        if st == 'hold':
            goal, _ = self._along(self.wayB)
            far = self._go(goal, np.zeros(2), .10)
            self._height((self.h_work or 0.0) + self.HOVER, .25)
            side, _ = self.unsure(self.wayB)
            calm = self.off < self.QUIET and self.shake < self.CALM and side < self.SURE and far < .0008
            calm |= age > 4.0 and self.shake < self.CALM and side < 1.5 * self.SURE and far < .002      # quiet, in sight and at its place, only not as exact as wished: no pause goes on for ever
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
            if self.shake > self.JOLT or self._lost(self.wayB):
                self.rest = 0.0
                self._to('hold')
            elif age > .30 and abs(self.push - PUSH) < .0012:
                self.s, self.t_wait = self.wayB, t
                self.pauses[-1][4] = t
                self.way.clear()
                self._to('solder')
            return True
        return False

    def _lost(self, s):
        side, on = self.unsure(s)
        return side > self.BLIND[0] or on > self.BLIND[1] or self.taut
