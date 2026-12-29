"""The arm's controller for the rough cart. As arm.py, plus one more sensor OF ITS OWN: accelerometer and gyro in the arm's foot (125 readings a second). Still nothing from the cart.
The camera says where the metal is, exactly but late and only ten times a second. In between the motion sensor says how the foot has moved since. Both are joined by a small observer:
  between pictures  add up acceleration and turning rate -> place, turn, tilt and height of the foot over the metal
  with a picture    compare with what was believed when the picture was TAKEN, and correct place, speed and the sensor's own offsets
The arm then aims at where the metal will be when the command takes effect, not where it is now."""
from collections import deque

import numpy as np
from scipy.signal import place_poles

from arm import HZ, OX, OY, ArmController, rot

G0 = 9.81
LIMIT = np.array([.004, .02, .02]), np.array([.004, .004, .02])     # no single picture may move the belief further (m, slopes, rad)


def gains(n, T, poles):
    """Observer for a chain of n integrators (place, speed, offset), corrected every T seconds."""
    A = np.eye(n)
    for i in range(n - 1):
        A[i, i + 1] = T
    if n == 3:
        A[0, 2] = T * T / 2
    C = np.eye(n)[:1]
    return place_poles(A.T, (C @ A).T, poles).gain_matrix[0]


class ArmController2(ArmController):
    KH = 7.0
    LEAD, TA, FC, ZC, FS = .034, .030, 10.0, .45, .5                 # s: from command to motion; s, Hz, -: forecast from the acceleration and where it is cut off; Hz: what counts as steady driving

    def __init__(self, v_tip=0.020):
        super().__init__(v_tip)
        self.eye.gain, self.eye.known = .6, True
        self.vb, self.vz = np.zeros(2), 0.0                          # speed of the foot over the metal, and upwards
        self.oa, self.ow = np.zeros(3), np.zeros(3)                  # offsets of accelerometer and gyro, learnt
        self.w, self.a = np.zeros(3), np.zeros(3)                    # latest turning rate and acceleration of the foot, corrected
        self.pl = None                                               # the metal seen from the foot now: z = c + a x + b y
        self.old = deque(maxlen=40)
        self.L3, self.L2 = gains(3, .1, [.35, .55, .75]), gains(2, .1, [.4, .8])
        self.steady, self.steadyd = np.zeros((2, 6))                 # driving speed
        self.jump, self.jpl = np.zeros(3), np.zeros(3)               # corrections not yet passed on to the joints (spread over some 40 ms)
        self.pf = None
        self.reading = None
        self.rate, self.f, self.fd, self.fdd = np.zeros((4, 6))      # speed of the foot over the metal (x, y, turn; height, slopes), its slow part, and that one's changes

    def motion(self, reading):
        self.reading = reading

    def _predict(self, dt):
        if self.reading is not None and self.pl is not None:
            self.a, self.w = self.reading[:3] - self.oa, self.reading[3:] - self.ow
            c, a, b = self.pl
            Rm, w = rot(self.pose[2]), self.w
            self.ah = Rm @ (self.a[:2] + G0 * np.array([a, b]))      # leaning foot: part of gravity shows up as acceleration
            self.vb = self.vb + self.ah * dt
            self.vz += (self.a[2] - G0) * dt
            v = self.vb + Rm @ (c * np.array([w[1], -w[0]]))
            self.vel = np.array([v[0], v[1], w[2]])
            self.pose = self.pose + self.vel * dt
            self.pl = self.pl + np.array([-self.vz, w[1], -w[0]]) * dt
            # Speed and acceleration for the forecast, without the fast part. The arm is heavy for this cart: its own corrections push the cart, the sensor feels that, and a forecast of the fast part
            # feeds it back until everything trembles (measured, see README). So slow shaking is cancelled, shaking above some 5 Hz is let through.
            self.rate = np.r_[self.vel, -self.vz, w[1], -w[0]]
            k = 1 - np.exp(-dt * 2 * np.pi * self.FS)
            self.steadyd = k / dt * (self.rate - self.steady)
            self.steady = self.steady + k * (self.rate - self.steady)
            for _ in range(4):
                h, wn = dt / 4, 2 * np.pi * self.FC
                self.fdd = wn ** 2 * (self.rate - self.f) - 2 * self.ZC * wn * self.fd
                self.fd = self.fd + self.fdd * h
                self.f = self.f + self.fd * h
        k = np.exp(-dt / .04)
        self.jump, self.jpl = self.jump * k, self.jpl * k
        self.old.append((self.t, self.pose, self.pl))

    def _see(self):
        t0, rgb, depth, q = self.shots.pop(0)
        then = min(self.old, key=lambda r: abs(r[0] - t0))
        first = self.pl is None
        if not first:
            self.eye.plane = then[2].copy()
        pose, fit = self.eye.look(rgb, depth, q, then[1])
        self.seen = t0, pose, None if first else then[2] + (self.eye.plane - then[2]) / self.eye.gain       # what this picture alone says
        if first:
            self.pl = self.eye.plane.copy()
        else:
            e = np.clip((self.eye.plane - then[2]) / self.eye.gain, -LIMIT[0], LIMIT[0])      # against the plane as this picture alone shows it
            u = np.array([self.L3[0] * e[0], self.L2[0] * e[1], self.L2[0] * e[2]])
            self.pl, self.jpl = self.pl + u, self.jpl - u
            self.vz -= self.L3[1] * e[0]
            self.oa[2] += self.L3[2] * e[0]
            self.ow -= self.L2[1] * np.array([-e[2], e[1], 0])
        d = np.clip(pose - then[1], -LIMIT[1], LIMIT[1])
        if fit is not None:
            u = np.array([self.L3[0] * d[0], self.L3[0] * d[1], self.L2[0] * d[2]])
            self.pose, self.jump = self.pose + u, self.jump - u
            self.vb = self.vb + self.L3[1] * d[:2]
            self.oa[:2] -= self.L3[2] * (rot(self.pose[2]).T @ d[:2])
            self.ow[2] -= self.L2[1] * d[2]
        self.t_seen = t0
        _, _, cp, cR = self.own.fk(q)                                 # for the film only
        self.film.append((t0, self.eye._to_pixel(pose, cp, cR, 1.0, 0, 0) @ np.array([[1, 0, -OX], [0, 1, -OY], [0, 0, 1.]]), np.array(self.path[max(0, int(self.s / .003) - 3):]).reshape(-1, 2), self.state))
        if self.state in ('solder', 'touch'):
            self._trace()

    def _command(self, q, dt, st):
        # smooth the plan on the metal (corners), not the foot's motion
        P = np.array([*self.p, self.h])
        if self.pf is None:
            self.pf, self.pfv, self.P0, self.Pv = P.copy(), np.zeros(3), P, np.zeros(3)
        self.Pv = .8 * self.Pv + .2 * np.clip((P - self.P0) / dt, -.5, .5)
        self.P0 = P
        wn = 35.0 if st == 'solder' else 25.0
        self.pfv = self.pfv + (wn ** 2 * (P - self.pf) + 2 * wn * (self.Pv - self.pfv)) * dt
        self.pf = self.pf + self.pfv * dt
        # where foot and metal will be when this command acts, and how fast they pass there: the servos lag by kd/kp = 0.2 s and need the speed to make up for it
        y = np.r_[self.pose + self.jump, self.pl + self.jpl] + self.LEAD * self.steady + .5 * self.TA ** 2 * self.fd
        yd = self.rate - self._catch() + self.LEAD * self.steadyd + .5 * self.TA ** 2 * self.fdd
        T = self.LEAD
        q1, self.miss = self.own.ik(self._aim(y, self.pf + self.pfv * T), self.q, 2)
        q2, _ = self.own.ik(self._aim(y + yd * dt, self.pf + self.pfv * (T + dt)), q1, 1)
        self.q = q1
        return q1 + .2 * (q2 - q1) / dt

    def _catch(self):
        """How fast the corrections not yet passed on are being made up."""
        return np.r_[self.jump, self.jpl] / .04

    def _aim(self, y, P):
        """The planned tip P (on the metal, and height) in the foot's frame, for a foot at y = (place, turn; metal's height and slopes)."""
        b = rot(y[2]).T @ (P[:2] - y[:2])
        return np.array([b[0], b[1], y[3] + y[4] * b[0] + y[5] * b[1] + P[2]])
