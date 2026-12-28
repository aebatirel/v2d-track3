"""The cart's controller. It knows: a speed programme, its wheel encoders and its gyro. It does not know the arm, the camera or the seams, and it sends nothing to the arm.
The programme (start mark, speed, distance) is worked out once, beforehand, from the DRAWING of the panel: ideal_speed()."""
import numpy as np
from scipy.optimize import linprog

R, TRACK = 0.09, 0.54                                     # wheel radius and track as in the data sheet (the real wheels are worn: scene.py)


def ideal_speed(drawing, v_tip, first=5.0, between=5.0, dwell=1.5):
    """The arm solders at a constant speed ALONG the seams, so its progress in x is uneven. Wanted: the constant cart speed V and start a that keep the seam as close as possible to the
    arm's best place, i.e. min max |x_seam(t) - (a + V t)|: a small linear programme. Returns a, V, the largest offset, total time."""
    t, T, X = first, [], []
    for P in drawing:
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        u = np.linspace(0, s[-1], 200)
        T.append(t + dwell / 2 + u / v_tip)
        X.append(np.interp(u, s, P[:, 0]))
        t = T[-1][-1] + dwell / 2 + between
    T, X = np.concatenate(T), np.concatenate(X)
    o = np.ones_like(T)
    r = linprog([0, 0, 1], A_ub=np.r_[np.c_[-o, -T, -o], np.c_[o, T, -o]], b_ub=np.r_[-X, X], bounds=[(None, None), (0, None), (0, None)])
    a, V, e = r.x
    return dict(start=float(a), speed=float(V), offset=float(e), time=float(T[-1]), distance=float(V * T[-1] + 0.05))


class CartController:
    HZ = 50

    def __init__(self, speed, distance, wait=1.0, ramp=1.0):
        self.V, self.D, self.wait, self.ramp = speed, distance, wait, ramp
        self.x = self.y = self.th = 0.0                   # own dead reckoning
        self.w0 = None

    def step(self, t, wheels, gyro_z):
        """wheels: 4 encoder angles (left, right, left, right). Returns 4 wheel speeds, rad/s."""
        w = np.asarray(wheels, float)
        if self.w0 is None:
            self.w0 = w
        dl, dr = ((w - self.w0)[[0, 2]].mean() * R, (w - self.w0)[[1, 3]].mean() * R)
        self.w0 = w
        self.th += gyro_z / self.HZ
        self.x += (dl + dr) / 2 * np.cos(self.th)
        self.y += (dl + dr) / 2 * np.sin(self.th)
        v = self.V * np.clip((t - self.wait) / self.ramp, 0, 1)
        v = min(v, max(0.0, 1.0 * (self.D - self.x)))     # slow down at the end of the programme
        turn = np.clip(-1.2 * self.th - 1.5 * self.y, -.05, .05) if v > 0 else 0.0
        l, r = (v - turn * TRACK / 2) / R, (v + turn * TRACK / 2) / R
        return np.array([l, r, l, r])
