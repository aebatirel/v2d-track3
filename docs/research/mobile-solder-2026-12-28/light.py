"""Harsh light, and what it does to the sensors. Acts on the simulated readings only; neither controller is told. Drawn from the panel's number.
  arc     somebody welds near by: bursts of 0.3-6 s in which the picture flickers between very bright and white; afterwards the camera's exposure needs three pictures to recover
  sparks  bright streaks: a few all the time (spatter from the iron), many during a burst
  glare   ceiling lamps mirrored in the metal: white blots that wander through the picture as the cart drives
  smoke   drifting haze around the iron: less contrast
  depth   gives nothing (reported as 9 m, which both arms ignore) where the picture is white or a spark flies
The laser ring (laser.py) has a colour filter for its own wavelength, so arc light and glare hardly reach it; sparks and smoke still cost it readings. All sizes are my assumptions, not measured in a real workshop."""
import cv2
import numpy as np

import scene


NONE = 9.0


class Light:
    def __init__(self, seed, seconds=300, size=1.0, blind=()):
        g = self.g = np.random.default_rng(9500 + seed)
        self.size, self.blind = size, list(blind)
        self.arcs, t = [], 6.0
        while t < seconds:
            t += g.exponential(9.0) + 3.0
            T = float(np.clip(g.lognormal(np.log(.9), .8), .3, 6.0))
            self.arcs.append((round(t, 2), round(T, 2)))
            t += T
        x = np.arange(-.2, 3.9, 1.35)
        self.lamps = np.c_[x + g.uniform(-.2, .2, len(x)), g.uniform(-.1, .9, len(x)), g.uniform(1.7, 2.4, len(x))]
        n = int(seconds * 10) + 20
        s = np.zeros(n)
        for k in range(1, n):
            s[k] = .985 * s[k - 1] + .17 * g.normal()
        self.dens = np.clip(.18 + .22 * s, 0, .6) * min(size, 1.5)
        self.puff = cv2.GaussianBlur(g.standard_normal((740, 1400)).astype(np.float32), (0, 0), 38)
        self.puff = np.clip(.5 + self.puff / self.puff.std() * .35, 0, 1)
        self.after = 0
        yy, xx = np.mgrid[0:480, 0:640]
        self.xx, self.yy = xx.astype(np.float32), yy.astype(np.float32)

    def arc(self, t):
        return any(a <= t < a + T for a, T in self.arcs) and self.size > 0

    def blinded(self, t):
        """For the tests in which the camera sees nothing but white for a while."""
        return any(a <= t < a + T for a, T in self.blind)

    def picture(self, t, rgb, depth, cp, cR, f, tip_px, hot):
        """What the camera really delivers. cp, cR: true place of the camera; tip_px: where the iron's tip is in the picture; hot: is it soldering."""
        g, H, W = self.g, *rgb.shape[:2]
        if self.blinded(t):
            return np.full_like(rgb, 255), np.full_like(depth, NONE)
        if self.size <= 0:
            return rgb, depth
        im = rgb.astype(np.float32)
        arc = self.arc(t)
        # smoke
        k = int(t * 10)
        o = int(t * 60) % 750
        a = self.dens[min(k, len(self.dens) - 1)] * self.puff[o // 3:o // 3 + H, o:o + W] * np.exp(-((self.xx - tip_px[0]) ** 2 + (self.yy - tip_px[1]) ** 2) / (2 * 230.0 ** 2)) * 1.6
        a = np.clip(a, 0, .75)[..., None]
        im = im * (1 - a) + 205 * a
        # lamps mirrored in the metal: seen at the mirror image of the lamp below the panel
        for L in self.lamps:
            v = cR.T @ (np.array([L[0], L[1], 2 * scene.TOP - L[2]]) - cp)
            if v[2] > -.05:
                continue
            u0, v0 = f * v[0] / -v[2] + (W - 1) / 2, -f * v[1] / -v[2] + (H - 1) / 2
            if -150 < u0 < W + 150 and -150 < v0 < H + 150:
                r2 = ((self.xx - u0) / 1.5) ** 2 + (self.yy - v0) ** 2
                im += (420 * np.exp(-r2 / (2 * 26.0 ** 2)) + 45 * np.exp(-r2 / (2 * 70.0 ** 2)))[..., None] * min(self.size, 1.5)
        # the arc: everything brighter, flickering; then too dark until the exposure has recovered
        if arc:
            gain = 1.2 + 9.0 * g.random() ** 1.3 * self.size
            im = im * gain + 12 * (gain - 1)
            self.after = 3
        elif self.after:
            im *= (.75, .5, .28)[self.after - 1]
            self.after -= 1
        # sparks
        sp = np.zeros((H, W), np.uint8)
        for _ in range(g.poisson((28 if arc else 0) * self.size + (2.5 if hot else .3) * self.size)):
            p = tip_px + g.normal(0, 60, 2) if not arc or g.random() < .3 else g.uniform([0, 0], [W, H])
            q = g.uniform(0, 2 * np.pi)
            l = g.exponential(16) + 3
            cv2.line(sp, tuple(int(v) for v in p), tuple(int(v) for v in p + l * np.array([np.cos(q), np.sin(q)])), 255, int(g.integers(1, 5)), cv2.LINE_AA)
        if sp.any():
            s = np.maximum(sp.astype(np.float32), 3.0 * cv2.GaussianBlur(sp.astype(np.float32), (0, 0), 4))
            im += s[..., None] * np.array([1.6, 1.35, .9], np.float32)
        im = np.clip(im, 0, 255)
        white = cv2.dilate(((im.min(-1) > 250) | (sp > 100)).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        if arc:                                                                                  # its infrared pattern drowns in patches as well
            m = cv2.resize(g.random((12, 16)).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)
            white |= m < .5
        return im.astype(np.uint8), np.where(white, NONE, depth)

    def laser(self, t):
        """Share of ring readings lost, share that hit a spark, factor on the noise."""
        s, d = self.size, self.dens[min(int(t * 10), len(self.dens) - 1)] if self.size > 0 else 0.0
        a = self.arc(t)
        return min(.9, .03 + .45 * d + (.35 * s if a else 0)), .004 + (.02 * s if s > 0 else 0) + (.08 * s if a else 0), 2.0 if a else 1.0
