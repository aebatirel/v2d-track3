"""The calm observer: runs beside the fast one that serves soldering, forgets slowly, and takes over while the camera is blind.
State: place (2), speed (2), offset of the accelerometer (2), slopes of the metal (2), offset of the gyro (2). A Kalman filter with the sensors' real noise."""
import numpy as np
G0 = 9.81
class Calm:
    ACC, GYR, OFF, GOFF = .010, 8e-4, 2e-4, 1e-5                          # noise of one reading (m/s2, rad/s); how fast the offsets may wander (per root second)
    SHOOK = .010                                                         # m/s2 per m/s2 of shaking: what else goes wrong when the foot is knocked
    PIC, DOUBT, TILT, RING, LASER = .0004, .0012, .0012, .0040, .0008    # m, m, rad, rad, m: one picture, a doubtful one; slopes from one picture, from one turn of the ring; one crossing
    def __init__(self, p, v, o, s, g):
        self.x = np.r_[p, v, o, s, g].astype(float)
        self.P = np.diag(np.r_[[.0005] * 2, [.004] * 2, [.03] * 2, [.002] * 2, [.002] * 2]) ** 2
        self.old = []
    def copy(self):
        c = object.__new__(type(self)); c.x, c.P, c.old = self.x.copy(), self.P.copy(), list(self.old); return c
    def step(self, t, dt, reading, turn, c, shake=0.0):
        co, si = np.cos(turn), np.sin(turn); R = np.array([[co, -si], [si, co]]); J = np.array([[0, 1.], [-1, 0]]); x = self.x
        w = reading[3:5] - x[8:10]
        x[:2] += (x[2:4] + R @ (c * (J @ w))) * dt
        x[2:4] += R @ (reading[:2] - x[4:6] + G0 * x[6:8]) * dt
        x[6:8] += J @ w * dt
        F = np.eye(10); F[:2, 2:4] = np.eye(2) * dt; F[:2, 8:] = -c * dt * R @ J; F[2:4, 4:6] = -R * dt; F[2:4, 6:8] = G0 * dt * R; F[6:8, 8:] = -J * dt
        a = (self.ACC * dt) ** 2 + (self.SHOOK * shake) ** 2 * dt * .008
        self.P = F @ self.P @ F.T + np.diag(np.r_[[1e-12] * 2, [a] * 2, [self.OFF ** 2 * dt] * 2, [(self.GYR * dt) ** 2] * 2, [self.GOFF ** 2 * dt] * 2])
        self.old.append((t, x[:2].copy(), x[6:8].copy())); self.old = self.old[-40:]
    def learn(self, H, r, e):
        S = H @ self.P @ H.T + r; K = np.linalg.solve(S, H @ self.P).T; u = K @ e; self.x += u; P = self.P - K @ H @ self.P; self.P = (P + P.T) / 2
        self.old = [(t, p + u[:2], s + u[6:8]) for t, p, s in self.old]
    def _then(self, t0): return min(self.old, key=lambda r: abs(r[0] - t0))
    def picture(self, t0, place, slopes, clean):
        if not self.old: return
        _, p, s = self._then(t0); H = np.zeros((2, 10)); r = self.PIC if clean else self.DOUBT
        if place is not None: H[:, :2] = np.eye(2); self.learn(H, r ** 2 * np.eye(2), place - p)
        if slopes is not None: H = np.zeros((2, 10)); H[:, 6:8] = np.eye(2); self.learn(H, self.TILT ** 2 * np.eye(2), slopes - self._then(t0)[2])
    def ring(self, slopes, n):
        H = np.zeros((2, 10)); H[:, 6:8] = np.eye(2); self.learn(H, (self.RING * (1 if n > 45 else 2)) ** 2 * np.eye(2), slopes - self.x[6:8])
    def crossing(self, n, along, r):
        H = np.zeros((1, 10)); H[0, :2] = n; self.learn(H, np.array([[max(r, self.LASER ** 2)]]), np.array([along - n @ self.x[:2]]))
