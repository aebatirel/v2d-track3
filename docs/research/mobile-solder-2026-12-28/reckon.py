"""Dead reckoning: where the arm is while its camera sees nothing.
The observer in arm2.py serves soldering: it follows every picture within 0.3 s, and so its speed, tilt and sensor offsets carry each picture's noise. That does no harm while the next picture comes a tenth of a second later. As the
start of a blind stretch it is bad: from there the motion sensor alone was 28 mm off after 2 s (measured on recorded readings). This one gets the same readings, runs beside it all the time and forgets slowly: a Kalman filter with the
sensors' real noise. From its own start: 5 mm after 2 s, 3 mm with the laser ring. The arm takes its word only while the camera is blind.
State: place (2), speed (2) in the map; offset of the accelerometer (2) in the foot; slopes of the metal (2); offset of the gyro (2)."""
import numpy as np

G0 = 9.81
J = np.array([[0, 1.], [-1, 0]])
HP, HS = np.eye(10)[:2], np.eye(10)[6:8]


class Reckoner:
    ACC, GYR = .010, 8e-4                                                # noise of one reading of the motion sensor (m/s2, rad/s)
    OFF, GOFF = 2e-4, 1e-5                                               # how fast its offsets may wander (m/s2, rad/s, per root second). In the simulation they stay the same during a run
    SHOOK = .010                                                         # what else goes wrong when the foot is shaken, per m/s2
    PIC, DOUBT = .00025, .0006                                           # m: place from one good picture, from a doubtful one. These and the next four measured against the truth on practice panels
    TILT, RING, FEW = .0007, .0018, .0036                                # rad: slopes from one picture, from one turn of the ring, from one with few readings on plain metal
    LASER = .0025                                                        # m: what one crossing of the known seam counts for. A single one is 0.5 mm off, but a hundred in a second go wrong together (the plan's own error, the same edge
                                                                         # of the groove): their mean is 0.27 mm off, not 0.05. Counted as independent they made the arm sure of a place 9 mm away from the true one (measured)

    def __init__(self, place, speed, off, slopes, goff):
        self.x = np.r_[place, speed, off, slopes, goff].astype(float)
        self.P = np.diag(np.r_[[.0005] * 2, [.004] * 2, [.006] * 2, [.002] * 2, [.001] * 2]) ** 2
        self.old = []                                                    # for pictures, which come late

    def step(self, t, dt, reading, turn, c, shake):
        """One reading of the motion sensor; c: height of the metal at the foot."""
        co, si = np.cos(turn), np.sin(turn)
        R, x = np.array([[co, -si], [si, co]]), self.x
        w = reading[3:5] - x[8:10]
        x[:2] += (x[2:4] + R @ (c * (J @ w))) * dt
        x[2:4] += R @ (reading[:2] - x[4:6] + G0 * x[6:8]) * dt
        x[6:8] += J @ w * dt
        F = np.eye(10)
        F[:2, 2:4] = np.eye(2) * dt
        F[:2, 8:] = -c * dt * R @ J
        F[2:4, 4:6] = -R * dt
        F[2:4, 6:8] = G0 * dt * R
        F[6:8, 8:] = -J * dt
        q = [1e-12, (self.ACC * dt) ** 2 + (self.SHOOK * shake) ** 2 * dt * .008, self.OFF ** 2 * dt, (self.GYR * dt) ** 2, self.GOFF ** 2 * dt]
        self.P = F @ self.P @ F.T + np.diag(np.repeat(q, 2))
        self.old = self.old[-39:] + [(t, x[:2].copy(), x[6:8].copy())]

    def _learn(self, H, r, e):
        K = np.linalg.solve(H @ self.P @ H.T + r * np.eye(len(H)), H @ self.P).T
        u = K @ e
        self.x += u
        P = self.P - K @ H @ self.P
        self.P = (P + P.T) / 2
        self.old = [(t, p + u[:2], s + u[6:8]) for t, p, s in self.old]

    def picture(self, t0, place, slopes, clean, rough):
        """What a picture taken at t0 said; None: nothing. rough: how badly it fits the map, 1 = as usual. Measured: up to 1.6 the place is right to 0.4 mm, at 2-3 up to 1.6 mm off, above 3 up to 3.4."""
        for H, z, r, i in ((HP, place, (self.PIC if clean else self.DOUBT) * max(1.0, rough / 1.6) ** 2, 1), (HS, slopes, self.TILT, 2)):
            if z is not None and self.old:
                e = z - min(self.old, key=lambda o: abs(o[0] - t0))[i]
                S = H @ self.P @ H.T + r ** 2 * np.eye(2)
                if i == 1 and e @ np.linalg.solve(S, e) > 25:             # far more off than it thought possible: then it was wrong about how sure it was
                    self.P[:2, :2] += np.outer(e, e)
                self._learn(H, r ** 2, e)

    def here(self, place):
        """The place is this by definition, half a millimetre sure: a new map begins."""
        self.x[:2] = place
        self.P[:2], self.P[:, :2] = 0, 0
        self.P[[0, 1], [0, 1]] = .0005 ** 2
        self.old.clear()

    def ring(self, slopes, n):
        self._learn(HS, (self.RING if n > 45 else self.FEW) ** 2, slopes - self.x[6:8])

    def crossing(self, n, along, r):
        """The ring crossed the known seam: the place, measured square to it."""
        self._learn(n @ HP[None], r, np.array([along - n @ self.x[:2]]))
