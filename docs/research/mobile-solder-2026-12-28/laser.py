"""The second sensor that sees the seam: a laser ring around the iron, simulated. A turning laser spot draws a circle of 12 mm radius around the tip, 125 turns a second, 120 distances per turn, by triangulation.
Unlike a line it crosses a seam in whatever direction the seam runs, also at a square corner. An open seam shows as a groove about 1.2 mm deep, solder as a slight bump. It sees nothing farther than 12 mm from the tip,
so it cannot look for seams: that is the camera's job. A colour filter keeps out nearly all light but its own; sparks and smoke still cost readings (light.py).
This file plays the part of the real world (it knows where the seams are); the arm only gets angles and distances, one turn (8 ms) late. The sensor's sizes and noise are assumptions."""
import cv2
import numpy as np

import scene

RING, RISE, N = .012, .060, 120                            # m: radius on the metal, height of the sensor's centre over the tip; readings per turn
GROOVE, BEAD, NOISE = .0012, -.0004, 6e-5                  # m
STEP = 2 * np.pi / N
SEEN = 1 - 54 / 360                                        # behind the tip the iron itself is in the way


def aim(phase):
    """Directions of the N readings of one turn in the tool's frame (z towards the metal). The turn starts at any angle; the sensor's own angle reading says at which."""
    a = phase + STEP * np.arange(N)
    return np.c_[RING * np.cos(a), RING * np.sin(a), np.full(N, RISE)] / np.hypot(RING, RISE), np.abs((a + np.pi) % (2 * np.pi) - np.pi) < np.radians(153)


class LaserRing:
    def __init__(self, S, seed, off=False):
        self.g, self.off, self.last = np.random.default_rng(300 + seed), off, None
        W, H = round((scene.X1 - scene.X0) / scene.PX), round((scene.Y1 - scene.Y0) / scene.PX)
        self.deep = np.zeros((H, W), np.uint8)
        for P in S:
            cv2.polylines(self.deep, [np.round(self._px(P) * 16).astype(np.int32)], False, 1, round(scene.WIDTH / scene.PX), cv2.LINE_8, 4)

    @staticmethod
    def _px(P):
        return np.c_[(P[:, 0] - scene.X0) / scene.PX, (scene.Y1 - P[:, 1]) / scene.PX]

    def solder(self, p):
        """Solder has been laid here: the groove is filled."""
        cv2.circle(self.deep, tuple(int(round(v)) for v in self._px(np.atleast_2d(p))[0]), 3, 2, -1)

    def read(self, top, R, lost=.03, wild=.004, noisy=1.0):
        """top: true place of the sensor's centre, R: true direction of the tool. Returns the angle at which the turn began and N distances (nan: no reading), those of the turn before."""
        if self.off:
            return None
        phase = float(self.g.uniform(0, STEP))
        A, free = aim(phase)
        D = A @ R.T
        s = (scene.TOP - top[2]) / D[:, 2]
        P = top + s[:, None] * D
        ij = np.round(self._px(P)).astype(int)
        inside = (ij[:, 0] >= 0) & (ij[:, 0] < self.deep.shape[1]) & (ij[:, 1] >= 0) & (ij[:, 1] < self.deep.shape[0]) & (s > 0) & (s < .16)
        k = np.where(inside, self.deep[ij[:, 1].clip(0, self.deep.shape[0] - 1), ij[:, 0].clip(0, self.deep.shape[1] - 1)], 0)
        s = s + np.array([0, GROOVE, BEAD])[k] / np.abs(D[:, 2]) + self.g.normal(0, NOISE * noisy, N)
        u = self.g.random(N)
        s = np.where(u < wild, s * self.g.uniform(.3, .97, N), s)                    # a spark in between
        s = np.where(inside & (u < 1 - lost) & free, s, np.nan)
        out, self.last = self.last, (phase, s)
        return out
