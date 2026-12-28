"""What a real cart does and the first film left out. Acts on the simulated machine only; neither controller is told.
  floor   a rough floor under each wheel (height profile, pressed in through the tyre spring, as in vehicle dynamics); strips and cables are real bodies in scene.py
  drive   the wheels do not turn as commanded: slow wander, a ripple per motor pole, and now and then a wheel pair sticks and then jumps
  knocks  somebody or something bumps into the cart, every ten seconds or so
All drawn from the panel's number, so a run can be repeated."""
import mujoco
import numpy as np

import scene

DT = 0.002


class Shake:
    def __init__(self, m, seed, seconds=260, size=1.0):
        g = np.random.default_rng(9000 + seed)
        self.m, self.size = m, size
        self.cart = m.body('cart').id
        self.tyre = [m.joint(f'tyre{i}') for i in range(4)]
        self.tq, self.tv = [j.qposadr[0] for j in self.tyre], [j.dofadr[0] for j in self.tyre]
        self.wq = [m.joint(f'wheel{i}').qposadr[0] for i in range(4)]
        # floor: height over distance rolled, for the left and the right track; 0.6 mm rms, waves from 2 cm to 40 cm
        self.dx = .002
        x = np.arange(0, 6, self.dx)
        self.floor = []
        for side in range(2):
            h = np.zeros(len(x))
            for L in np.geomspace(.02, .40, 26):
                h += L ** .5 * np.sin(2 * np.pi * x / L * g.uniform(.9, 1.1) + g.uniform(0, 2 * np.pi))
            h *= .0006 / h.std()
            for c in g.uniform(.1, 5.5, 14):                                                  # grit and chips: 1-2.5 mm high, a few mm long; the tyre swallows part of it
                h += g.uniform(.0010, .0025) * np.exp(-((x - c) / g.uniform(.004, .009)) ** 2)
            self.floor.append(h * size)
        # drive
        n = int(seconds / .02)
        a = np.exp(-.02 / .35)
        w = np.zeros((n, 2))
        e = g.normal(size=(n, 2)) * np.sqrt(1 - a * a)
        for k in range(1, n):
            w[k] = a * w[k - 1] + e[k]
        self.wander = 1 + .16 * size * w
        self.hitch = np.ones((n, 2))
        self.hitches = []
        t = 5.0
        while t < seconds - 3:
            t += g.exponential(7.0) + 2.0
            T = g.uniform(.20, .45)
            side = [[0], [1], [0, 1]][g.integers(3)]
            i, j = int(t / .02), int(T / .02)
            f = max(3, int(.08 / .02))
            self.hitch[i:i + j, side] = 0.0                                                   # sticks ...
            self.hitch[i + j:i + j + f, side] = 1 + size * j / f                              # ... and makes up for it in 80 ms
            self.hitches.append((round(t, 2), side))
        self.phase = g.uniform(0, 6.28, 2)
        # knocks: half a sine of 50-110 ms, 10-24 N s (a person walking into it), on the body of the cart at hip height
        self.knocks = []
        t = 6.0
        while t < seconds - 3:
            t += g.exponential(9.0) + 3.0
            T, J, a = g.uniform(.05, .11), size * g.uniform(10, 24), g.uniform(0, 2 * np.pi)
            self.knocks.append((t, T, J * np.pi / 2 / T * np.array([np.cos(a), np.sin(a), g.uniform(-.5, .2)]), np.array([g.uniform(-.4, .4), g.uniform(-.2, .2), .55])))

    def drive(self, t, cmd, wheels):
        """What the wheels really do with the commanded speeds (left, right, left, right)."""
        k = min(int(t / .02), len(self.wander) - 1)
        rip = 1 + .12 * self.size * np.sin(48 * np.asarray(wheels)[:2] + self.phase)
        f = self.wander[k] * self.hitch[k] * rip
        return np.asarray(cmd) * np.array([f[0], f[1], f[0], f[1]])

    def push(self, t, d):
        """Every step: floor through the tyres, and knocks."""
        for i in range(4):
            r = scene.R0 * float(d.qpos[self.wq[i]]) + (scene.CART['wx'] if i < 2 else -scene.CART['wx']) + .7      # where on its track this wheel stands
            h = self.floor[i % 2]
            u = np.clip(r / self.dx, 0, len(h) - 2)
            k = int(u)
            z = h[k] + (u - k) * (h[k + 1] - h[k])
            d.qfrc_applied[self.tv[i]] = -scene.TYRE['k'] * z                                 # like raising the ground by z: the spring is shortened by it
        d.xfrc_applied[self.cart] = 0
        for t0, T, F, at in self.knocks:
            if t0 <= t < t0 + T:
                f = F * np.sin(np.pi * (t - t0) / T)
                R = d.xmat[self.cart].reshape(3, 3)
                arm = d.xpos[self.cart] + R @ at - d.xipos[self.cart]
                d.xfrc_applied[self.cart] = np.r_[f, np.cross(arm, f)]


class Imu:
    """Motion sensor in the arm's foot. MuJoCo's own accelerometer reports M^-1 f, the acceleration BEFORE the implicit integrator has damped it; with the stiff joint servos of this arm that is not how the foot really
    moves (measured: see README). Here the reading is the change of the real speed over one step, plus gravity, in the sensor's frame: what a real one measures."""

    def __init__(self, m, seed):
        self.v, self.w, self.s = m.sensor('foot_vel').adr[0], m.sensor('foot_gyro').adr[0], m.site('foot').id
        self.g = np.random.default_rng(700 + seed)
        self.off = np.r_[self.g.normal(0, .03, 3), self.g.normal(0, 2e-3, 3)]                 # a small industrial sensor: some 0.03 m/s2 and 0.1 deg/s off, plus noise on every reading
        self.last, self.sum, self.n = None, np.zeros(6), 0

    def step(self, d):
        """After every mj_step."""
        v = d.sensordata[self.v:self.v + 3].copy()
        if self.last is not None:
            R = d.site_xmat[self.s].reshape(3, 3)
            self.sum += np.r_[R.T @ ((v - self.last) / DT + [0, 0, 9.81]), d.sensordata[self.w:self.w + 3]]
            self.n += 1
        self.last = v

    def read(self):
        """Mean since the last reading, with noise; None if there is nothing yet."""
        if not self.n:
            return None
        r = self.sum / self.n + self.off + np.r_[self.g.normal(0, .010, 3), self.g.normal(0, 8e-4, 3)]
        self.sum, self.n = np.zeros(6), 0
        return r
